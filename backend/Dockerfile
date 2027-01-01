# One image for the API and both workers. Build it from the project folder.
FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.11.31 /uv /bin/uv

ENV PYTHONUNBUFFERED=1 UV_LINK_MODE=copy PLAYWRIGHT_BROWSERS_PATH=/opt/browsers
ENV PATH=/srv/backend/.venv/bin:$PATH
WORKDIR /srv/backend

# The libraries change less often than our code, so Docker can reuse these steps.
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --locked --no-dev --no-cache
# Playwright needs libatomic1 before it can install the rest by itself.
RUN apt-get update && apt-get install -y --no-install-recommends libatomic1 \
    && playwright install --with-deps --only-shell chromium \
    && rm -rf /var/lib/apt/lists/*

COPY backend/ ./
COPY scripts/ /srv/scripts/

RUN useradd --create-home --uid 1000 album && mkdir /srv/models && chown album /srv/models
USER album
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
