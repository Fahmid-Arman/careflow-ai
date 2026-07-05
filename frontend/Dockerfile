# CareFlow AI frontend image (Vite dev server for the compose setup).
FROM node:22-bookworm-slim

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . .

EXPOSE 5173

# --host makes the dev server reachable from outside the container. The API
# proxy target is provided via VITE_API_PROXY_TARGET (see vite.config.ts).
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]
