FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app/backend
RUN pip install --no-cache-dir uv
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev
COPY backend/ ./
COPY scripts/ /app/scripts/
RUN useradd --create-home ocean && mkdir -p /app/data/raw && chown -R ocean:ocean /app
USER ocean
EXPOSE 8000
CMD [".venv/bin/python", "/app/scripts/container_start.py"]
