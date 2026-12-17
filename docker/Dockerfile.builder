# The building agent: Claude Code, aip and its skill, and the guard's own code to try a reply with.
# No KORA file. What it may read of the dev results is mounted.
FROM node:26-slim
COPY --from=ghcr.io/astral-sh/uv:0.11.14 /uv /usr/local/bin/uv
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates git && rm -rf /var/lib/apt/lists/*
RUN npm install -g @anthropic-ai/claude-code@2.1.328
ENV UV_PYTHON_INSTALL_DIR=/opt/python PATH=/opt/venv/bin:$PATH AIP_SERVER=none PYTHONPATH=/app
RUN uv venv --python 3.14 /opt/venv && VIRTUAL_ENV=/opt/venv uv pip install "agent-instruction-protocol==0.9.1" httpx \
    && mkdir -p /opt/aip && aip skill install --path /opt/aip
WORKDIR /app
COPY bench/__init__.py bench/guard.py bench/try_turn.py bench/
COPY models.json models.json
RUN useradd -m bench
USER bench
WORKDIR /work
