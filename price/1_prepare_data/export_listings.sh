#!/bin/sh
# Chạy BÊN TRONG container Postgres (Makefile gọi). Dùng sh thay vì gõ thẳng lệnh để Windows/cmd không làm hỏng dấu $ và dấu nháy.
exec psql -U "$POSTGRES_USER" -d "$1" -q -v ON_ERROR_STOP=1 -f /q.psql
