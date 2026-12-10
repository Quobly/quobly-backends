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
      -h|--help)
        echo "Usage: $0 --docker|--podman" >&2
        echo "Choose the container engine explicitly (mandatory)." >&2
        exit 0
        ;;
      *) echo "Unknown argument: $arg (expected --docker or --podman)" >&2; exit 1 ;;
    esac
  done

  if [ -z "$engine" ]; then
    cat >&2 <<EOF
Error: no container engine selected.
Usage: $0 --docker|--podman
The choice is mandatory and cannot be omitted.

Tip: use --docker if you have Docker installed, --podman for Podman.
EOF
    exit 1
  fi

  if ! command -v "$engine" >/dev/null 2>&1; then
    echo "Error: container engine '$engine' not found on PATH." >&2
    echo "Install '$engine' or re-run with the other engine: --docker / --podman." >&2
    exit 1
  fi
}
