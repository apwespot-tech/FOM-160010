#!/usr/bin/env bash
# Запуск API в production-профиле. exec передаёт Gunicorn место главного процесса: сигнал остановки от Docker доходит до него сам
set -euo pipefail

python manage.py migrate --noinput
python manage.py collectstatic --noinput
exec gunicorn finance_planner.wsgi --bind 0.0.0.0:8000 --workers 3 --access-logfile -
