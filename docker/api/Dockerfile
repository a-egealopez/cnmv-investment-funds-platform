FROM python:3.12-slim

# Debian security patches released after the base image was built
RUN apt-get update \
    && apt-get upgrade -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements/api.txt ./
RUN pip install --no-cache-dir -r api.txt

RUN useradd --create-home --uid 1000 app
USER app

ENV CNMV_DATA_DIR=/data
ENV PYTHONPATH=/app

COPY --chown=app:app config.py ./
COPY --chown=app:app api/ api/

# Shown by /health; CD passes the commit SHA
ARG APP_VERSION=dev
ENV APP_VERSION=$APP_VERSION

EXPOSE 8000

CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]