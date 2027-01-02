FROM public.ecr.aws/docker/library/python@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY pyproject.toml README.md ./
COPY deploy/t3a/requirements.lock /tmp/t3a-requirements.lock
COPY backend/src ./backend/src
COPY database ./database

RUN python -m pip install --no-cache-dir -r /tmp/t3a-requirements.lock \
    && python -m pip install --no-cache-dir --no-deps . \
    && rm -f /tmp/t3a-requirements.lock \
    && useradd --system --uid 10001 --create-home --shell /usr/sbin/nologin aic \
    && chown -R aic:aic /app

COPY deploy/t3a/api-entrypoint.sh /usr/local/bin/t3a-api-entrypoint
COPY deploy/t3a/api-logging.json /etc/t3a/uvicorn-logging.json

RUN chmod 0755 /usr/local/bin/t3a-api-entrypoint \
    && chmod 0644 /etc/t3a/uvicorn-logging.json

USER aic

EXPOSE 8000

ENTRYPOINT ["/usr/local/bin/t3a-api-entrypoint"]
CMD ["api"]
