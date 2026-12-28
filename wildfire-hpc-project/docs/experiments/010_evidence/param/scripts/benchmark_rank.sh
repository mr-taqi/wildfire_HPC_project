#!/bin/bash
set -e

exec /usr/bin/python3 \
    "$(dirname "$0")/benchmark_rank.py" \
    "$@"
