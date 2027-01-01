FROM node:24-alpine AS build
WORKDIR /site
COPY package.json package-lock.json ./
RUN npm ci --ignore-scripts
COPY . .
# Shown on the privacy page and in the terms.
ARG VITE_SITE_OWNER VITE_CONTACT_EMAIL
RUN npm run build

# This nginx image runs without root.
FROM nginxinc/nginx-unprivileged:stable-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /site/dist /usr/share/nginx/html
EXPOSE 8080
