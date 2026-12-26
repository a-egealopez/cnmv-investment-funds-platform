# syntax=docker/dockerfile:1

# Gold export the API serves, from a data release. The build fails if the file does
# not match the checksum. To publish new data, change both values.
FROM python:3.12-slim AS gold
ARG GOLD_RELEASE=data-202608
ARG GOLD_SHA256=13d891e100147a8bafcc5a79cf414585938b402cc7083a49e2ee7cf6da31e856
ADD --checksum=sha256:${GOLD_SHA256} \
    https://github.com/a-egealopez/cnmv-investment-funds-platform/releases/download/${GOLD_RELEASE}/gold_export.tar.gz \
    /tmp/gold_export.tar.gz
RUN mkdir -p /data/exports \
    && tar -xzf /tmp/gold_export.tar.gz -C /data/exports --no-same-owner

FROM python:3.12-slim

# Debian security patches released after the base image was built
RUN apt-get update \
    && apt-get upgrade -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements/api.txt ./
RUN pip install --no-cache-dir -r api.txt

RUN useradd --create-home --uid 1000 app
# A volume mounted on /data, as Compose does, replaces it with the local data
COPY --from=gold /data /data
USER app

ENV CNMV_DATA_DIR=/data
ENV PYTHONPATH=/app

COPY --chown=app:app config.py ./
COPY --chown=app:app api/ api/

# Shown by /health; CD passes the commit SHA
ARG APP_COMMIT=dev
ENV APP_COMMIT=$APP_COMMIT

EXPOSE 8000

# The hosting chooses the port through PORT
CMD ["sh", "-c", "exec uvicorn api.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
