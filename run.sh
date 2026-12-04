#!/usr/bin/env sh
set -eu

. "$(dirname "$0")/engine.sh"
select_engine "$@"

# copy notebooks into a scratch directory
tmpdir="$(mktemp -d "${TMPDIR:-/tmp}/quobly-backends.XXXXXX")"
cp -r "$PWD/vendor/notebooks/." "$tmpdir/"
echo "Jupyter working copy: $tmpdir" >&2

exec "$engine" run --rm -it  \
  -p 127.0.0.1:8888:8888  \
  --env-file notebook.env \
  -v "$tmpdir:/notebooks:Z" \
  quobly-backends
