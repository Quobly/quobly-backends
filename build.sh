#!/usr/bin/env sh
set -eu

. "$(dirname "$0")/engine.sh"
select_engine "$@"

"$engine" build -t quobly-backends -f Containerfile .
