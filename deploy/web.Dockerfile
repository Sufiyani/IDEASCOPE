# IdeaScope web image: React production build served by Caddy.  Owner: Member 1
# Build context is the repository root (see docker-compose.prod.yml).

# 1. build the React app
FROM node:24-alpine AS build
WORKDIR /app
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# 2. serve it
FROM caddy:2.8.4-alpine
COPY deploy/Caddyfile /etc/caddy/Caddyfile
COPY --from=build /app/dist /srv
