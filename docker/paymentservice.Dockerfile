ARG BUILDPLATFORM=linux/amd64
FROM --platform=$BUILDPLATFORM node:24.20.0-bookworm-slim AS builder

WORKDIR /usr/src/app
COPY package*.json ./

RUN if [ -f package-lock.json ]; then \
      npm ci --omit=dev --ignore-scripts; \
    else \
      npm install --omit=dev --ignore-scripts; \
    fi

FROM node:24.20.0-bookworm-slim

WORKDIR /usr/src/app
COPY --from=builder /usr/src/app/node_modules ./node_modules
COPY . .

EXPOSE 50051
ENTRYPOINT ["node", "index.js"]
