ARG PYTHON_IMAGE=python:3.11-slim
FROM ${PYTHON_IMAGE} AS runtime

ARG PIP_INDEX_URL
ARG UV_DEFAULT_INDEX
ARG UV_HTTP_TIMEOUT=120
ARG UV_CONCURRENT_DOWNLOADS=2
ARG UV_CONCURRENT_INSTALLS=2
ARG UV_CONCURRENT_BUILDS=1
ENV PIP_INDEX_URL=${PIP_INDEX_URL}
ENV UV_DEFAULT_INDEX=${UV_DEFAULT_INDEX}
ENV UV_HTTP_TIMEOUT=${UV_HTTP_TIMEOUT}
ENV UV_CONCURRENT_DOWNLOADS=${UV_CONCURRENT_DOWNLOADS}
ENV UV_CONCURRENT_INSTALLS=${UV_CONCURRENT_INSTALLS}
ENV UV_CONCURRENT_BUILDS=${UV_CONCURRENT_BUILDS}

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src

WORKDIR /app

RUN pip install --no-cache-dir uv

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY alembic.ini langgraph.json ./
COPY migrations ./migrations
COPY scripts ./scripts
COPY src ./src
COPY evals ./evals
RUN uv sync --frozen --no-dev

RUN mkdir -p /app/data

EXPOSE 8000

CMD ["/app/.venv/bin/uvicorn", "api.app:app", "--host", "0.0.0.0", "--port", "8000"]
