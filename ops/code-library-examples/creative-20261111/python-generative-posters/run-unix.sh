#!/bin/sh
set -eu
cd "$(dirname "$0")"
command -v python3 >/dev/null 2>&1 || { echo "Install Python 3.9+ first."; exit 1; }
python3 poster.py
echo "Open poster.svg in your browser."
