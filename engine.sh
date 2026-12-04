#!/usr/bin/env sh
# Shared engine selection for build.sh / run.sh.
# Usage: source it, then call `select_engine "$@"`.
# Requires one of --docker / --podman. Sets: engine

select_engine() {
  engine=""
  for arg in "$@"; do
    case "$arg" in
      --docker) engine=docker ;;
      --podman) engine=podman ;;
      *) echo "Unknown argument: $arg" >&2; exit 1 ;;
    esac
  done
  if [ -z "$engine" ]; then
    echo "Missing engine: pass --docker or --podman" >&2
    exit 1
  fi
}
