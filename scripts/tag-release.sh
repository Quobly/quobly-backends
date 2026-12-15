#!/usr/bin/env bash
set -euo pipefail

commit=$(git rev-parse HEAD)

version=$(
    git show "$commit:pyproject.toml" |
        python3 -c 'import sys, tomllib; print(tomllib.loads(sys.stdin.read())["project"]["version"])'
)

tag="v${version}"

git tag -a "$tag" "$commit" -m "Release ${version}"

echo "Created tag ${tag}"
