#!/bin/sh
# Runs INSIDE the Postgres container (called by the Makefile). A script file avoids cmd.exe mangling $ and quotes.
exec psql -U "$POSTGRES_USER" -d "$1" -q -v ON_ERROR_STOP=1 -f /q.psql
