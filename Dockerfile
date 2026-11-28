# The app server with the built frontend. The graphs are in their own containers
# (docker-compose.yml); the texts and the catalogue are mounted read-only from ./data.

FROM node:24-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY kgapp/ kgapp/
COPY config/ config/
COPY --from=web /web/dist web/dist
ENV KG_NEO4J_HOST=service
EXPOSE 8000
CMD ["uvicorn", "kgapp.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
