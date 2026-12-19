#!/usr/bin/env bash

set -euo pipefail #	Включение строгого режима обработки ошибок Bash.

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)" # Определение корневого каталога проекта.
cd "$ROOT"

export PGDATA="$ROOT/data" #Определение переменной PGDATA, содержащей путь к каталогу данных PostgreSQL.
export USER="$(id -un)" # Определение имени текущего системного пользователя.

mkdir -p logs postgres #	Создание каталогов для журналов, сокетов и временных файлов.
mkdir -p cache/{client_body,proxy,fastcgi,uwsgi,scgi}

NGINX_CMD=(nginx -p "$ROOT/" -c "$ROOT/nginx.conf" -e "$ROOT/logs/error.log")

cleanup() {
    "${NGINX_CMD[@]}" -s quit 2>/dev/null || true
    pg_ctl -D "$PGDATA" -m fast -w stop 2>/dev/null || true #	Корректная остановка PostgreSQL при завершении работы скрипта.
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

# Initialization of PostgreSQL
if [ ! -f "$PGDATA/PG_VERSION" ]; then #Проверка наличия ранее инициализированного кластера PostgreSQL.
    initdb -D "$PGDATA" --locale=C --encoding=UTF8 --auth=trust #	Инициализация нового кластера базы данных.

    #Формирование конфигурационного файла PostgreSQL из шаблона с подстановкой актуального пути к каталогу Unix-сокетов.
    sed "s|replace_unix_dir|$ROOT/postgres|g" \ 
        postgresql.conf.tpl > "$PGDATA/postgresql.conf"
fi

# Проверка состояния сервера PostgreSQL.
if ! pg_ctl -D "$PGDATA" status >/dev/null 2>&1; then
    pg_ctl -D "$PGDATA" -l "$ROOT/logs/postgresql.log" -w start # Запуск PostgreSQL и ожидание его готовности.
fi

# Проверка наличия базы данных appdb.
if ! psql -h 127.0.0.1 -d postgres -tAc \
    "SELECT 1 FROM pg_database WHERE datname='appdb'" | grep -qx 1; then
    createdb -h 127.0.0.1 appdb # Создание базы данных при её отсутствии.
fi

# Check and start NGINX
"${NGINX_CMD[@]}" -t
"${NGINX_CMD[@]}"

echo "NGINX: http://localhost:8080"
echo "Starting Flask with Waitress..."

# Start Flask application
python main.py