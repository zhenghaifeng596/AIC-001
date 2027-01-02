# AIC-001 T2 code-execution sandbox.
# Build only for the approved local/isolated T2 test environment.
FROM public.ecr.aws/docker/library/python@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONNOUSERSITE=1 \
    PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 \
    HOME=/tmp \
    TMPDIR=/tmp

RUN pip install --no-cache-dir --disable-pip-version-check pytest==9.2.0

# Numeric non-root user (nobody). The runtime also sets --user explicitly.
USER 65534:65534
WORKDIR /workspace
ENTRYPOINT []
CMD ["python", "--version"]
