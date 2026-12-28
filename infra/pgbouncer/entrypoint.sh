#!/bin/sh
set -eu

: "${POSTGRES_DB:?POSTGRES_DB must be set}"
: "${POSTGRES_USER:?POSTGRES_USER must be set}"
: "${POSTGRES_PASSWORD:?POSTGRES_PASSWORD must be set}"

escaped_password=$(printf '%s' "${POSTGRES_PASSWORD}" | sed 's/\\/\\\\/g; s/"/\\"/g')

sed \
  -e "s/__POSTGRES_DB__/${POSTGRES_DB}/g" \
  -e "s/__POSTGRES_USER__/${POSTGRES_USER}/g" \
  /etc/pgbouncer/pgbouncer.ini.tmpl > /tmp/pgbouncer.ini

umask 077
printf '"%s" "%s"\n' "${POSTGRES_USER}" "${escaped_password}" > /tmp/userlist.txt
chmod 600 /tmp/userlist.txt /tmp/pgbouncer.ini

exec pgbouncer /tmp/pgbouncer.ini
