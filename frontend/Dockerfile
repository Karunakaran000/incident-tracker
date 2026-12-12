FROM node:20-alpine AS build

WORKDIR /app

COPY package.json package-lock.json ./

RUN npm ci --no-audit --no-fund

COPY . .

RUN npm run build

FROM nginxinc/nginx-unprivileged:1.27-alpine

ENV BACKEND_HOST=backend BACKEND_PORT=8000 DNS_RESOLVER=127.0.0.11

COPY nginx.conf.template /etc/nginx/templates/default.conf.template
COPY proxy_params.conf /etc/nginx/proxy_params.conf
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 8080

HEALTHCHECK --interval=15s --timeout=3s \
  CMD wget -q --spider http://127.0.0.1:8080/healthz || exit 1
