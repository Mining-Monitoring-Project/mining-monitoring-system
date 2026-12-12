FROM ghcr.io/astral-sh/uv:python3.14-bookworm-slim

WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev

COPY backend ./backend
COPY ai ./ai
COPY geospatial ./geospatial

# Application entry point after FastAPI dependencies and routes are implemented.
CMD ["uv", "run", "python", "-m", "backend.app.main"]
