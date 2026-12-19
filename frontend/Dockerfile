# syntax=docker/dockerfile:1
FROM node:24.24.0-bookworm-slim@sha256:57701ab7c5e907b8a28c043c4ae5dad66156fc2016bc05602f07d688cf2c0202 AS build
WORKDIR /workspace
COPY package.json package-lock.json ./
COPY frontend/package.json ./frontend/package.json
RUN --mount=type=cache,target=/root/.npm npm ci
COPY frontend ./frontend
RUN npm run build

FROM alpine:3.24.4@sha256:f59abe656b692d901e184be3445e084786602108599d2a51d229c0f5a48c71bf AS runtime
RUN apk upgrade --no-cache && apk add --no-cache 'nginx>=1.30.7' gettext-envsubst
ENV RISK_PROXY_SCHEME=http
COPY infra/nginx/nginx.conf infra/nginx/default.conf.template infra/nginx/start.sh /etc/nginx/
COPY --from=build /workspace/frontend/dist /usr/share/nginx/html
USER 101:101
EXPOSE 8080
CMD ["sh", "/etc/nginx/start.sh"]
