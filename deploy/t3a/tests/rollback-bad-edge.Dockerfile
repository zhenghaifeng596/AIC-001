# Test-only fixture: intentionally produces an Edge image that cannot start.
# The rollback drill tags this image as aic001-t3a-edge:local, verifies the
# failure, then restores the previously recorded good image.
FROM aic001-t3a-edge:rollback-good
USER root
RUN printf '\nthis_is_not_a_valid_nginx_directive;\n' >> /etc/nginx/nginx.conf
USER root
