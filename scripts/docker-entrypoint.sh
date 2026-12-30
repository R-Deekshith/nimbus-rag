#!/bin/sh
set -eu

token_file="${GOOGLE_OAUTH_TOKEN_FILE:-/home/nimbus/.config/nimbus/token.json}"
token_dir="$(dirname "$token_file")"
source_token="${GOOGLE_OAUTH_TOKEN_SOURCE_FILE:-/app/.secrets/token.json}"

mkdir -p "$token_dir"
if [ ! -s "$token_file" ] && [ -r "$source_token" ]; then
    umask 077
    temporary_file="${token_file}.tmp.$$"
    cp "$source_token" "$temporary_file"
    chmod 600 "$temporary_file"
    mv "$temporary_file" "$token_file"
fi

exec "$@"
