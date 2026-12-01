#!/bin/sh
set -eu
cd "$(dirname "$0")"
command -v cc >/dev/null 2>&1 || { echo "Install a C compiler (cc) first."; exit 1; }
cc main.c -std=c11 -Wall -Wextra -O2 -o maze
./maze
echo "Open maze.svg in your browser."
