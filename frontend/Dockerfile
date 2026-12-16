# syntax=docker/dockerfile:1
FROM node:24.14.0-bookworm-slim AS build
WORKDIR /workspace
COPY package.json package-lock.json ./
COPY frontend/package.json ./frontend/package.json
RUN --mount=type=cache,target=/root/.npm npm ci
COPY frontend ./frontend
RUN npm run build

FROM nginxinc/nginx-unprivileged:1.28.0-alpine AS runtime
ENV RISK_PROXY_SCHEME=http
COPY infra/nginx/default.conf.template /etc/nginx/templates/default.conf.template
COPY --from=build /workspace/frontend/dist /usr/share/nginx/html
USER 101:101
EXPOSE 8080
