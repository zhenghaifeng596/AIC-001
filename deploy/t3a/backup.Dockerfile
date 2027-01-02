FROM public.ecr.aws/docker/library/postgres@sha256:8b91ad9fee480dd9c050dd82285299bd6922db2a7cf19afb00fdb936ec561ce5 AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apk add --no-cache python3 openssl

COPY deploy/t3a/backup/backup_restore.py /opt/t3a/backup_restore.py

RUN chmod 0755 /opt/t3a/backup_restore.py

ENTRYPOINT ["python3", "/opt/t3a/backup_restore.py"]
CMD ["backup-loop"]
