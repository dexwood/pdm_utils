#!/usr/bin/env bash
set -euo pipefail

MYSQL_DATADIR="${MYSQL_DATADIR:-/var/lib/pdm-mariadb}"
MYSQL_SOCKET="${MYSQL_SOCKET:-/run/mysqld/mysqld.sock}"
MYSQL_PORT="${MYSQL_PORT:-3306}"
MYSQL_ROOT_PASSWORD="${MYSQL_ROOT_PASSWORD:-phage}"
MYSQL_DATABASE="${MYSQL_DATABASE:-}"

mkdir -p /run/mysqld "${MYSQL_DATADIR}"
chown -R mysql:mysql /run/mysqld "${MYSQL_DATADIR}"

wait_for_db() {
    local attempts=60
    while (( attempts > 0 )); do
        if mariadb-admin ping \
            --protocol=socket \
            --socket="${MYSQL_SOCKET}" \
            -uroot \
            -p"${MYSQL_ROOT_PASSWORD}" \
            >/dev/null 2>&1; then
            return 0
        fi

        if mariadb-admin ping \
            --protocol=socket \
            --socket="${MYSQL_SOCKET}" \
            >/dev/null 2>&1; then
            return 0
        fi

        sleep 1
        attempts=$((attempts - 1))
    done

    echo "MariaDB did not become ready in time" >&2
    return 1
}

start_db() {
    mariadbd \
        --user=mysql \
        --datadir="${MYSQL_DATADIR}" \
        --socket="${MYSQL_SOCKET}" \
        --port="${MYSQL_PORT}" \
        --bind-address=127.0.0.1 \
        --pid-file=/run/mysqld/mysqld.pid \
        --skip-name-resolve \
        >/tmp/mariadbd.log 2>&1 &
    MYSQLD_PID=$!
    wait_for_db
}

shutdown_db() {
    if [[ -S "${MYSQL_SOCKET}" ]]; then
        mariadb-admin \
            --protocol=socket \
            --socket="${MYSQL_SOCKET}" \
            -uroot \
            -p"${MYSQL_ROOT_PASSWORD}" \
            shutdown \
            >/dev/null 2>&1 || true
    fi
}

initialize_db() {
    mariadb-install-db \
        --user=mysql \
        --datadir="${MYSQL_DATADIR}" \
        >/dev/null

    start_db

    mariadb --protocol=socket --socket="${MYSQL_SOCKET}" -uroot <<SQL
ALTER USER 'root'@'localhost' IDENTIFIED BY '${MYSQL_ROOT_PASSWORD}';
CREATE USER IF NOT EXISTS 'root'@'127.0.0.1' IDENTIFIED BY '${MYSQL_ROOT_PASSWORD}';
CREATE USER IF NOT EXISTS 'root'@'::1' IDENTIFIED BY '${MYSQL_ROOT_PASSWORD}';
GRANT ALL PRIVILEGES ON *.* TO 'root'@'127.0.0.1' WITH GRANT OPTION;
GRANT ALL PRIVILEGES ON *.* TO 'root'@'::1' WITH GRANT OPTION;
FLUSH PRIVILEGES;
SQL

    if [[ -n "${MYSQL_DATABASE}" ]]; then
        mariadb \
            --protocol=socket \
            --socket="${MYSQL_SOCKET}" \
            -uroot \
            -p"${MYSQL_ROOT_PASSWORD}" \
            -e "CREATE DATABASE IF NOT EXISTS \`${MYSQL_DATABASE}\`;"
    fi

    shutdown_db
    wait "${MYSQLD_PID}" || true
}

if [[ ! -d "${MYSQL_DATADIR}/mysql" ]]; then
    initialize_db
fi

start_db
trap 'shutdown_db' EXIT

if [[ $# -eq 0 ]]; then
    set -- pdm_utils --help
elif [[ "$1" != "pdm_utils" ]] \
    && [[ "$1" != "bash" ]] \
    && [[ "$1" != "sh" ]] \
    && [[ "$1" != "python" ]] \
    && [[ "$1" != "python3" ]] \
    && [[ "$1" != "mysql" ]] \
    && [[ "$1" != "mariadb" ]] \
    && [[ "$1" != "mysqldump" ]]; then
    set -- pdm_utils "$@"
fi

"$@"
