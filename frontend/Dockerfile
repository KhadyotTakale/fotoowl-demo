# Build it from the project folder.
FROM node:24-slim AS build
WORKDIR /srv/frontend
ENV NEXT_TELEMETRY_DISABLED=1
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
# Next.js saves this address in the build.
ARG BACKEND_URL
RUN BACKEND_URL=$BACKEND_URL npm run build && npm prune --omit=dev

FROM node:24-slim
WORKDIR /srv/frontend
ENV NEXT_TELEMETRY_DISABLED=1 NODE_ENV=production
COPY --from=build --chown=node /srv/frontend ./
USER node
CMD ["node", "node_modules/next/dist/bin/next", "start"]
