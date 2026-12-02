FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends git docker.io curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt requirements-harbor.txt ./
RUN pip install --no-cache-dir -r requirements.txt
# Harbor 0.25.x (set --build-arg INSTALL_HARBOR=false to skip)
ARG INSTALL_HARBOR=true
RUN if [ "$INSTALL_HARBOR" = "true" ]; then pip install --no-cache-dir -r requirements-harbor.txt; fi

COPY app ./app
COPY pytest.ini ./
COPY tests ./tests
COPY scripts ./scripts
RUN mkdir -p workspace generated_tasks

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --retries=3 CMD curl -fs http://localhost:8000/api/health || exit 1
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
