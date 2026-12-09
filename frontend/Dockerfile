FROM nginx:1.28-alpine
ENV PORT=8080 API_UPSTREAM=backend:8000 API_SCHEME=http
COPY frontend/default.conf.template /etc/nginx/templates/default.conf.template
COPY frontend/index.html frontend/style.css frontend/app.js frontend/studio.js /usr/share/nginx/html/
EXPOSE 8080
