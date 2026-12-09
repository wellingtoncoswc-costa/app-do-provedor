FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.5 /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY app ./app
RUN useradd --system --uid 10001 bff
USER bff
EXPOSE 8000
CMD ["/app/.venv/bin/uvicorn", "app.main:criar_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
