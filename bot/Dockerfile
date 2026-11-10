# Môi trường development; build context là gốc dự án.
FROM node:24.22.2-bookworm-slim

ENV NODE_ENV=development
WORKDIR /app
RUN chown node:node /app
USER node

COPY --chown=node:node bot/package.json ./package.json
RUN npm install --package-lock=false --no-audit --no-fund

COPY --chown=node:node bot/tsconfig.json ./tsconfig.json
COPY --chown=node:node bot/src ./src

CMD ["npm", "run", "dev"]
