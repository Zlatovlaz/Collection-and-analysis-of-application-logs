FROM node:22-alpine
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . ./
EXPOSE 5173
# Dev server: vite.config.js proxies /api to API_TARGET and injects LOG_TOKEN server-side.
CMD ["npm", "run", "dev"]
