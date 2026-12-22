FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN groupadd --system greatgen && useradd --system --gid greatgen --home /app greatgen

COPY pyproject.toml README.md LICENSE ./
COPY great_generator ./great_generator
COPY enterprise_synth ./enterprise_synth

RUN python -m pip install --upgrade pip \
    && python -m pip install ".[mcp-remote]" \
    && mkdir -p /artifacts \
    && chown -R greatgen:greatgen /app /artifacts

USER greatgen

ENV GREAT_GENERATOR_MCP_ALLOWED_ROOT=/artifacts \
    GREAT_GENERATOR_MCP_HOST=127.0.0.1 \
    GREAT_GENERATOR_MCP_PORT=8000 \
    GREAT_GENERATOR_MCP_PATH=/mcp

EXPOSE 8000

CMD ["great-generator-mcp", "--transport", "streamable-http"]
