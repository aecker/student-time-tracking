#!/bin/sh
# Serve the app from this laptop so colleagues can try it (demo use only).
#
#   scripts/share.sh [port]        default port: 8000
#
# Runs with DEBUG off (no error pages with internal details) and accepts any
# host name, so colleagues can use your laptop's IP address or a tunnel URL.
set -eu
cd "$(dirname "$0")/.."
PORT="${1:-8000}"

export DEBUG=False
export ALLOWED_HOSTS='*'
export CSRF_TRUSTED_ORIGINS="https://*.trycloudflare.com"
export SECURE_COOKIES=False

.venv/bin/python manage.py migrate --noinput -v0
.venv/bin/python manage.py collectstatic --noinput -v0

IP=$(ipconfig getifaddr en0 2>/dev/null || ipconfig getifaddr en1 2>/dev/null || echo "<your-ip>")
echo ""
echo "  On this laptop:              http://localhost:$PORT"
echo "  Colleagues on your network:  http://$IP:$PORT"
echo "  Stop with Ctrl+C."
echo ""
exec .venv/bin/gunicorn config.wsgi:application --bind "0.0.0.0:$PORT" --workers 2 --access-logfile -
