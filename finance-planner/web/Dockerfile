FROM node:24-alpine AS development

ENV NPM_CONFIG_FUND=false
ENV NPM_CONFIG_UPDATE_NOTIFIER=false

WORKDIR /app

RUN chown node:node /app

USER node

COPY --chown=node:node package.json package-lock.json ./
RUN npm ci

COPY --chown=node:node . .

EXPOSE 5173

CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]

# Production-профиль: та же установка зависимостей, затем сборка в dist/, а отдаёт собранный интерфейс Caddy без Node.js
FROM development AS build

RUN npm run build

FROM caddy:2.11-alpine AS production

COPY Caddyfile /etc/caddy/Caddyfile
COPY --from=build /app/dist /srv/web
