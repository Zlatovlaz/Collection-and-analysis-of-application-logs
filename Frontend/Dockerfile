# glibc (slim) base, not Alpine/musl: vite/rollup/esbuild ship
# platform-specific native binaries, and the glibc variants are the
# ones the lockfile was generated and verified with.
FROM node:22-slim
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . ./
EXPOSE 5173
# Dev server: vite.config.js proxies /api to API_TARGET and injects LOG_TOKEN server-side.
CMD ["npm", "run", "dev"]
