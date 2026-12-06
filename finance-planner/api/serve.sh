#!/usr/bin/env bash
# Запуск API в production-профиле. exec передаёт Gunicorn место главного процесса: сигнал остановки от Docker доходит до него сам
set -euo pipefail

python manage.py migrate --noinput
python manage.py createcachetable
python manage.py collectstatic --noinput

# Запрос приходит от Caddy, поэтому адрес клиента в журнале берётся из X-Forwarded-For, который Caddy ставит сам
gunicorn_options=(
    --bind 0.0.0.0:8000
    --workers 3
    --access-logfile -
    --access-logformat '%({x-forwarded-for}i)s %(t)s "%(r)s" %(s)s %(b)s'
)

exec gunicorn finance_planner.wsgi "${gunicorn_options[@]}"
