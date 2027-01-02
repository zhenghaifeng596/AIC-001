FROM public.ecr.aws/docker/library/python@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN useradd --system --uid 10002 --create-home --shell /usr/sbin/nologin t3aops

COPY deploy/t3a/ops/ops_exporter.py /opt/t3a/ops_exporter.py

RUN chmod 0755 /opt/t3a/ops_exporter.py

USER 10002:10002

EXPOSE 9100

ENTRYPOINT ["python3", "/opt/t3a/ops_exporter.py"]
