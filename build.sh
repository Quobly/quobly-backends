#!/usr/bin/env sh
set -euo pipefail

. "$(dirname "$0")/engine.sh"
select_engine "$@"

"$engine" build -t quobly-backends -f Containerfile .
