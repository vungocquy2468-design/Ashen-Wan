# Build context là gốc dự án.
FROM node:24.22.2-bookworm-slim AS build
WORKDIR /app
RUN chown node:node /app
USER node
COPY --chown=node:node bot/package.json bot/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY --chown=node:node bot/tsconfig.json ./tsconfig.json
COPY --chown=node:node bot/src ./src
RUN npm run build && npm prune --omit=dev --no-audit --no-fund

FROM node:24.22.2-bookworm-slim
ENV NODE_ENV=production
WORKDIR /app
COPY --from=build --chown=node:node /app/package.json ./package.json
COPY --from=build --chown=node:node /app/node_modules ./node_modules
COPY --from=build --chown=node:node /app/dist ./dist
USER node
CMD ["npm", "start"]
