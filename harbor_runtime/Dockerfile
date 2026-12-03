# Company image for Harbor: adherence-bench runtime + company resources + the company server.
# Build from the repo root:  docker build -f harbor_runtime/Dockerfile -t <image> .
FROM ghcr.io/astral-sh/uv:0.13.4@sha256:9f130421e930bfbdc563c00740466603f8723158e90297d07957c2294640262b AS uv
FROM node:22.23.5-bookworm-slim@sha256:e9f565d32859f0cbfb52125eafe8be39390f24dac302dc3cdf566e8ba3ab21ee AS node
FROM python:3.12.13-slim-bookworm@sha256:4766d8b510c428e595d74b9cc5bbb2fae8e26316fffb4adc89908d79aacd58a2
COPY --from=uv /uv /usr/local/bin/uv
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates git \
    && rm -rf /var/lib/apt/lists/*
COPY --from=node /usr/local/bin/node /usr/local/bin/node
COPY --from=node /usr/local/lib/node_modules/npm /usr/local/lib/node_modules/npm
COPY --chmod=755 harbor_runtime/npm /usr/local/bin/npm
RUN npm install -g acpx@0.11.2 && npm cache clean --force
WORKDIR /opt/adherence-bench
ENV UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never UV_COMPILE_BYTECODE=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY pyproject.toml uv.lock README.md LICENSE ./
RUN uv sync --locked --no-install-project
COPY adherence_bench/ adherence_bench/
COPY companies/ companies/
RUN uv sync --locked && python -m compileall -q adherence_bench
COPY harbor_runtime/company_server.py harbor_runtime/
RUN mkdir -p /app /var/lib/adherence-bench
WORKDIR /app
