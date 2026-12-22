FROM python:3.11-slim

ENV PDM_CHECK_UPDATE=false \
    PDM_VENV_IN_PROJECT=true \
    PATH="/app/.venv/bin:${PATH}" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN pip install --no-cache-dir pdm

COPY pyproject.toml pdm.lock README.md alembic.ini ./
COPY app ./app
COPY alembic ./alembic
COPY fastapi_user_auth ./fastapi_user_auth
COPY scripts ./scripts

RUN pdm sync --prod --no-editable

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
