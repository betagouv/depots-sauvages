#!/bin/bash
set -e

MAX_ATTEMPTS=${WORKER_DB_WAIT_MAX_ATTEMPTS:-60}
SLEEP_SECONDS=${WORKER_DB_WAIT_SLEEP_SECONDS:-5}

echo "⏳ Waiting for django_tasks_database_dbtaskresult table to exist..."

attempt=1
while [ "$attempt" -le "$MAX_ATTEMPTS" ]; do
    if python manage.py shell -c "
import sys
from django.db import connection
try:
    sys.exit(0 if 'django_tasks_database_dbtaskresult' in connection.introspection.table_names() else 1)
except Exception:
    sys.exit(1)
" 2>/dev/null; then
        echo "✅ Table django_tasks_database_dbtaskresult is ready."
        break
    fi

    if [ "$attempt" -eq "$MAX_ATTEMPTS" ]; then
        echo "❌ Table django_tasks_database_dbtaskresult still missing after $((MAX_ATTEMPTS * SLEEP_SECONDS))s. Exiting."
        exit 1
    fi

    echo "⏳ Table not ready yet (attempt $attempt/$MAX_ATTEMPTS), retrying in ${SLEEP_SECONDS}s..."
    attempt=$((attempt + 1))
    sleep "$SLEEP_SECONDS"
done

echo "🔄 Starting django-tasks worker for app ($DJANGO_SETTINGS_MODULE)..."

exec python manage.py db_worker --queue-name default,emails,documents

