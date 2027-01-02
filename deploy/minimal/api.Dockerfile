FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY pyproject.toml README.md ./
COPY backend/src ./backend/src
COPY database ./database

RUN python -m pip install --no-cache-dir --upgrade pip \
    && python -m pip install --no-cache-dir . \
    && useradd --system --uid 10001 --create-home --shell /usr/sbin/nologin aic \
    && chown -R aic:aic /app

USER aic

EXPOSE 8000

CMD ["uvicorn", "ai_company.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
