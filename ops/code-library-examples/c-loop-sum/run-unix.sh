#!/bin/sh
set -eu
cd "$(dirname "$0")"
if ! command -v cc >/dev/null 2>&1; then
    echo "C compiler not found. Install a C compiler, then run this script again."
    exit 1
fi
cc main.c -std=c11 -Wall -Wextra -o demo
./demo
