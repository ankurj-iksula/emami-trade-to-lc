# Trade to LC screens image: builds the React screens, then serves them with nginx.
# nginx also passes /api/ and /admin/ to the backend (see infra/deploy/nginx.conf).
#
# The nginx settings live in infra/deploy, outside this folder, so the build gets a second
# named folder called "deploy":
#   docker compose -f docker-compose.prod.yml build frontend      (Compose passes it)
#   docker build --build-context deploy=infra/deploy -t trade-lc-frontend frontend
# (run the second command from the repository root)

# Stage 1: build the screens.
FROM node:22-slim AS build
WORKDIR /src
# Packages first, so code changes do not reinstall them.
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
# live: the screens call /api on the same address instead of using demo data.
ENV VITE_API_MODE=live
RUN npx vite build

# Stage 2: serve the built screens.
FROM nginx:alpine
# Backend address; on Docker Compose the backend service is called "web".
ENV BACKEND_URL=http://web:8000 \
    NGINX_ENTRYPOINT_LOCAL_RESOLVERS=1
# Settings template; the image fills in BACKEND_URL and the DNS servers at start.
COPY --from=deploy nginx.conf /etc/nginx/templates/default.conf.template
# Built screens.
COPY --from=build /src/dist /usr/share/nginx/html
# Admin page styles are mounted here from the backend's static volume.
RUN mkdir -p /srv/static
EXPOSE 80
