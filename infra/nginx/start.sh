#!/bin/sh
set -eu
case "$RISK_PROXY_SCHEME" in
    http|https) ;;
    *) echo "Invalid proxy scheme" >&2; exit 1 ;;
esac
umask 077
envsubst '${RISK_PROXY_SCHEME}' < /etc/nginx/default.conf.template > /tmp/risklens-server.conf
exec nginx -e /dev/stderr -g 'daemon off;'
