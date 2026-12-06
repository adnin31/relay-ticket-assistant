# Pinned minor version; Dependabot proposes base-image updates (.github/dependabot.yml).
FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    RELAY_DB_PATH=/data/relay.db

WORKDIR /srv
COPY pyproject.toml ./
COPY app ./app
RUN pip install . \
 && useradd --uid 10001 --no-create-home relay \
 && mkdir /data && chown relay /data

USER 10001
EXPOSE 8000
# /data is a mounted volume in Azure (see DEPLOYMENT.md); it holds the SQLite file.
VOLUME ["/data"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
