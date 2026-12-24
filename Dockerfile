FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web ./
RUN npm run build

FROM python:3.13-slim AS base
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /srv
RUN useradd --create-home tenderlytics
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

FROM base AS worker
COPY requirements-model.txt ./
RUN pip install --no-cache-dir -r requirements-model.txt
COPY tenderlytics ./tenderlytics
COPY models ./models
USER tenderlytics
CMD ["python", "-m", "tenderlytics.refresh"]

FROM base AS app
ENV FORWARDED_ALLOW_IPS=*
COPY tenderlytics ./tenderlytics
COPY models/report.json models/words.json ./models/
COPY --from=web /web/dist ./web/dist
USER tenderlytics
EXPOSE 8000
CMD ["sh", "-c", "exec uvicorn tenderlytics.api:app --host 0.0.0.0 --port ${PORT:-8000}"]
