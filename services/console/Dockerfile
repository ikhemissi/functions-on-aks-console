# The console (ADR-0004): one Python service, dependencies locked with uv, running as a non-root user.
FROM python:3.13-slim

COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --frozen --no-dev --no-install-project
COPY console ./console

RUN useradd --uid 10001 --no-create-home console
USER 10001
EXPOSE 8000
# The ingress terminates TLS: trust its forwarded headers so that redirects keep https.
CMD [".venv/bin/uvicorn", "console.main:create_app_from_environment", "--factory", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
