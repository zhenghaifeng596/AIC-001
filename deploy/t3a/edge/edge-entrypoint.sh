#!/bin/sh
# Fail-closed Edge ingress firewall, then run Nginx as the unprivileged nginx user.
#
# The root process exists only for firewall setup. The long-lived Nginx process
# has no effective capabilities, and the container has no-new-privileges set.
set -eu

BACKEND_SUBNET="${T3A_BACKEND_SUBNET:-172.31.250.0/24}"

iptables -w 5 -F OUTPUT
iptables -w 5 -P OUTPUT DROP
iptables -w 5 -A OUTPUT -o lo -j ACCEPT
iptables -w 5 -A OUTPUT -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT
iptables -w 5 -A OUTPUT -p udp -d 127.0.0.11 --dport 53 -j ACCEPT
iptables -w 5 -A OUTPUT -p tcp -d 127.0.0.11 --dport 53 -j ACCEPT
iptables -w 5 -A OUTPUT -p tcp -d "$BACKEND_SUBNET" --dport 8000 -j ACCEPT

if [ "${T3A_EDGE_TEST_MODE:-}" = "egress-check" ]; then
  rc=0
  if wget -T 3 -q -O /dev/null https://pypi.org >/dev/null 2>&1; then
    echo "INTERNET_EGRESS=FAIL"
    rc=1
  else
    echo "INTERNET_EGRESS=BLOCKED"
  fi
  if wget -T 3 -q -O /dev/null http://host.docker.internal:8000/api/v1/health >/dev/null 2>&1; then
    echo "HOST_ACCESS=FAIL"
    rc=1
  else
    echo "HOST_ACCESS=BLOCKED"
  fi
  if nslookup api >/dev/null 2>&1; then
    echo "API_DNS=OK"
  else
    echo "API_DNS=UNAVAILABLE"
  fi
  echo "EDGE_EGRESS_CHECK=$([ "$rc" -eq 0 ] && echo PASS || echo FAIL)"
  exit "$rc"
fi

su -s /bin/sh -c \
  'mkfifo /tmp/t3a-logs/access.pipe /tmp/t3a-logs/error.pipe' nginx
su -s /bin/sh -c \
  'while :; do cat /tmp/t3a-logs/access.pipe >&1; done' nginx &
su -s /bin/sh -c \
  'while :; do cat /tmp/t3a-logs/error.pipe >&2; done' nginx &
exec su -s /bin/sh -c \
  'exec nginx -e /tmp/t3a-logs/error.pipe -g "daemon off;"' nginx
