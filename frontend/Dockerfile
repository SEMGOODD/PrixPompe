FROM node:24-alpine AS build

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . .
RUN npm run build

# =====================================================================

FROM ghcr.io/nginx/nginx-unprivileged:1.30-alpine

USER root
RUN apk upgrade --no-cache

COPY nginx.conf.template /etc/nginx/templates/default.conf.template
COPY --from=build /app/dist /usr/share/nginx/html

ENV API_URL=http://api:8000

EXPOSE 8080

USER 101