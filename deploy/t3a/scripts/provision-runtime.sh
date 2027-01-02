#!/bin/sh
# Provision independent T3-A runtime secrets and a local staging CA.
#
# This script never reads the existing .env files, never reuses existing keys,
# refuses to overwrite an existing runtime, and never prints secret values.
set -eu

umask 077

RUNTIME_DIR="${T3A_RUNTIME_DIR:-$HOME/AIC001-T3A-Runtime-20270102}"
PARENT_DIR="$(dirname "$RUNTIME_DIR")"
BASE_NAME="$(basename "$RUNTIME_DIR")"

if [ -e "$RUNTIME_DIR" ]; then
  if [ -f "$RUNTIME_DIR/.provisioned" ]; then
    for required in \
      "$RUNTIME_DIR/secrets/postgres_admin_password" \
      "$RUNTIME_DIR/secrets/database_url_app" \
      "$RUNTIME_DIR/secrets/database_url_migrator" \
      "$RUNTIME_DIR/secrets/database_url_backup" \
      "$RUNTIME_DIR/secrets/jwt_secret" \
      "$RUNTIME_DIR/secrets/backup_enc_key" \
      "$RUNTIME_DIR/secrets/backup_mac_key" \
      "$RUNTIME_DIR/secrets/tls_ca_cert" \
      "$RUNTIME_DIR/secrets/tls_ca_key" \
      "$RUNTIME_DIR/secrets/tls_edge_fullchain" \
      "$RUNTIME_DIR/secrets/tls_edge_key" \
      "$RUNTIME_DIR/secrets/restore_database_url" \
      "$RUNTIME_DIR/secrets/synthetic_founder_password"
    do
      if [ ! -f "$required" ]; then
        echo "T3A runtime is marked provisioned but a required file is missing: $(basename "$required")" >&2
        exit 1
      fi
    done
    echo "T3A_RUNTIME_ALREADY_PROVISIONED (no values changed)"
    echo "runtime=$RUNTIME_DIR"
    exit 0
  fi
  echo "Refusing to overwrite an existing unmarked T3A runtime directory." >&2
  exit 1
fi

mkdir -p "$PARENT_DIR"
TMP_DIR="$(mktemp -d "$PARENT_DIR/.$BASE_NAME.provisioning.XXXXXX")"
chmod 700 "$TMP_DIR"
SECRETS="$TMP_DIR/secrets"
mkdir -p "$SECRETS" "$TMP_DIR/backups"
chmod 700 "$SECRETS"
chmod 755 "$TMP_DIR/backups"

write_secret() {
  target="$SECRETS/$1"
  value="$2"
  if [ -e "$target" ]; then
    echo "Refusing to overwrite an existing secret file." >&2
    exit 1
  fi
  printf '%s' "$value" >"$target"
  chmod 600 "$target"
}

POSTGRES_ADMIN_PASSWORD="$(openssl rand -hex 32)"
MIGRATOR_PASSWORD="$(openssl rand -hex 32)"
APP_PASSWORD="$(openssl rand -hex 32)"
BACKUP_PASSWORD="$(openssl rand -hex 32)"
RESTORE_ADMIN_PASSWORD="$(openssl rand -hex 32)"
JWT_SECRET="$(openssl rand -hex 32)"
BACKUP_ENC_KEY="$(openssl rand -hex 32)"
BACKUP_MAC_KEY="$(openssl rand -hex 32)"
SYNTHETIC_FOUNDER_PASSWORD="T3a$(openssl rand -hex 24)"

write_secret postgres_admin_password "$POSTGRES_ADMIN_PASSWORD"
write_secret t3a_migrator_password "$MIGRATOR_PASSWORD"
write_secret t3a_app_password "$APP_PASSWORD"
write_secret t3a_backup_password "$BACKUP_PASSWORD"
write_secret jwt_secret "$JWT_SECRET"
write_secret backup_enc_key "$BACKUP_ENC_KEY"
write_secret backup_mac_key "$BACKUP_MAC_KEY"
write_secret synthetic_founder_password "$SYNTHETIC_FOUNDER_PASSWORD"
write_secret restore_admin_password "$RESTORE_ADMIN_PASSWORD"

write_secret database_url_app \
  "postgresql+psycopg://t3a_app:${APP_PASSWORD}@db:5432/t3a"
write_secret database_url_migrator \
  "postgresql+psycopg://t3a_migrator:${MIGRATOR_PASSWORD}@db:5432/t3a"
write_secret database_url_backup \
  "postgresql://t3a_backup:${BACKUP_PASSWORD}@db:5432/t3a"
write_secret restore_database_url \
  "postgresql://t3a_restore_admin:${RESTORE_ADMIN_PASSWORD}@restore-db:5432/t3a_restore"

OPENSSL="openssl"
"$OPENSSL" genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:3072 \
  -out "$SECRETS/tls_ca_key" 2>/dev/null
"$OPENSSL" req -x509 -new -key "$SECRETS/tls_ca_key" -sha256 -days 3650 \
  -subj "/CN=AIC-001 T3-A Local Staging CA 20270102" \
  -addext "basicConstraints=critical,CA:TRUE,pathlen:0" \
  -addext "keyUsage=critical,keyCertSign,cRLSign" \
  -addext "subjectKeyIdentifier=hash" \
  -out "$SECRETS/tls_ca_cert" 2>/dev/null
"$OPENSSL" genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 \
  -out "$SECRETS/tls_edge_key" 2>/dev/null
"$OPENSSL" req -new -key "$SECRETS/tls_edge_key" \
  -subj "/CN=localhost" -out "$TMP_DIR/edge.csr" 2>/dev/null

cat >"$TMP_DIR/edge-ext.cnf" <<'EOF'
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectKeyIdentifier=hash
authorityKeyIdentifier=keyid,issuer
subjectAltName=DNS:localhost,DNS:edge,DNS:t3a.localhost,IP:127.0.0.1
EOF

"$OPENSSL" x509 -req -in "$TMP_DIR/edge.csr" \
  -CA "$SECRETS/tls_ca_cert" -CAkey "$SECRETS/tls_ca_key" \
  -CAcreateserial -days 90 -sha256 -extfile "$TMP_DIR/edge-ext.cnf" \
  -out "$SECRETS/tls_edge_cert" 2>/dev/null
cat "$SECRETS/tls_edge_cert" "$SECRETS/tls_ca_cert" >"$SECRETS/tls_edge_fullchain"
chmod 600 "$SECRETS/tls_ca_key" "$SECRETS/tls_edge_key"
chmod 600 "$SECRETS/tls_ca_cert" "$SECRETS/tls_edge_cert" "$SECRETS/tls_edge_fullchain"

"$OPENSSL" verify -CAfile "$SECRETS/tls_ca_cert" "$SECRETS/tls_edge_cert" \
  >"$TMP_DIR/verify.out" 2>&1
if ! grep -q "OK" "$TMP_DIR/verify.out"; then
  echo "TLS certificate verification failed while provisioning." >&2
  exit 1
fi

TLS_CA_SHA256="$(shasum -a 256 "$SECRETS/tls_ca_cert" | awk '{print $1}')"
TLS_CERT_SHA256="$(shasum -a 256 "$SECRETS/tls_edge_cert" | awk '{print $1}')"
TLS_NOT_AFTER="$("$OPENSSL" x509 -in "$SECRETS/tls_edge_cert" -noout -enddate | sed 's/^notAfter=//')"

{
  echo "provisioned_at_utc=$(date -u '+%Y-%m-%dT%H:%M:%SZ')"
  echo "runtime_dir=$RUNTIME_DIR"
  echo "tls_ca_sha256=$TLS_CA_SHA256"
  echo "tls_edge_cert_sha256=$TLS_CERT_SHA256"
  echo "tls_edge_not_after=$TLS_NOT_AFTER"
  echo "t3a_runtime=independent"
} >"$TMP_DIR/.provisioned"
chmod 600 "$TMP_DIR/.provisioned"

# Remove the CSR / temporary certificate extension and verification output.
rm -f "$TMP_DIR/edge.csr" "$TMP_DIR/edge-ext.cnf" "$TMP_DIR/verify.out"
unset POSTGRES_ADMIN_PASSWORD MIGRATOR_PASSWORD APP_PASSWORD BACKUP_PASSWORD
unset RESTORE_ADMIN_PASSWORD JWT_SECRET BACKUP_ENC_KEY BACKUP_MAC_KEY
unset SYNTHETIC_FOUNDER_PASSWORD

mv "$TMP_DIR" "$RUNTIME_DIR"
echo "T3A_RUNTIME_PROVISIONED"
echo "runtime=$RUNTIME_DIR"
echo "tls_ca_sha256=$TLS_CA_SHA256"
echo "tls_edge_cert_sha256=$TLS_CERT_SHA256"
echo "tls_edge_not_after=$TLS_NOT_AFTER"
