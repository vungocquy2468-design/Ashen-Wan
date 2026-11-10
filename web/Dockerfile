# Môi trường development; build context là gốc dự án.
FROM node:24.22.2-bookworm-slim

ENV NODE_ENV=development
WORKDIR /app
RUN chown node:node /app
USER node

COPY --chown=node:node web/package.json ./package.json
RUN npm install --package-lock=false --no-audit --no-fund

COPY --chown=node:node web/tsconfig.json web/vite.config.ts web/index.html ./
COPY --chown=node:node web/src ./src
COPY --chown=node:node web/public ./public

EXPOSE 15173
CMD ["npm", "run", "dev"]
