#!/bin/zsh
# Re-enable everything this workspace disabled on the Fire TV.
# Usage: ./restore.sh [--dry-run] [--all-baseline] [--ip 192.168.1.50]
DIR="${0:A:h}"
if [ -x "$DIR/.venv/bin/python" ]; then
  exec "$DIR/.venv/bin/python" "$DIR/restore.py" "$@"
fi
exec python3 "$DIR/restore.py" "$@"
