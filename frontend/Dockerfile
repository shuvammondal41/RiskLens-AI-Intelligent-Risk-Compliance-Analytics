FROM node:24.14.0-bookworm-slim
WORKDIR /workspace
COPY package.json package-lock.json ./
COPY frontend/package.json ./frontend/package.json
RUN npm ci
COPY frontend ./frontend
COPY tests/frontend ./tests/frontend
RUN npm run build && chown -R node:node /workspace
USER node
EXPOSE 5173
# This image serves the local development workspace, not a production deployment.
CMD ["npm", "run", "dev"]
