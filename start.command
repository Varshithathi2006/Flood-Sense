#!/bin/bash
set -eu
cd "$(dirname "$0")"
umask 077
python_bin="${FLOODSENSE_PYTHON:-$HOME/Flood-Sense/.venv/bin/python}"
if [ ! -x "$python_bin" ]; then
  echo 'Set FLOODSENSE_PYTHON to your existing Python interpreter with the server dependencies.'
  exit 1
fi
exec "$python_bin" -B -m field.local "$@"
