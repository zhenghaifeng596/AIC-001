FROM public.ecr.aws/docker/library/node@sha256:deb5d6677935319519001805859a80efb24b45a7e9e291f574809f3b938eba6f AS frontend-build

WORKDIR /src/frontend

COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund

COPY frontend/ ./
RUN npm run build

FROM public.ecr.aws/docker/library/nginx@sha256:5616878291a2eed594aee8db4dade5878cf7edcb475e59193904b198d9b830de AS runtime

RUN apk add --no-cache iptables

COPY deploy/t3a/edge/nginx.conf /etc/nginx/nginx.conf
COPY --from=frontend-build /src/frontend/dist /usr/share/nginx/html
COPY deploy/t3a/edge/edge-entrypoint.sh /usr/local/bin/t3a-edge-entrypoint

RUN chown -R nginx:nginx /usr/share/nginx/html \
    && chmod -R a+rX /usr/share/nginx/html \
    && chmod 0755 /usr/local/bin/t3a-edge-entrypoint

USER root

EXPOSE 10080 10443

ENTRYPOINT ["/usr/local/bin/t3a-edge-entrypoint"]
