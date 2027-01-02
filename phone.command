#!/bin/bash
set -eu
cd "$(dirname "$0")"
umask 077
exec "${FLOODSENSE_PYTHON:-$HOME/Flood-Sense/.venv/bin/python}" -B -m field.phone "$@"
