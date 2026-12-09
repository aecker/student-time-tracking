#!/bin/sh
# Consistent copy of the SQLite database plus the exported PDFs.
set -eu
DEST=/backups
STAMP=$(date +%Y-%m-%d)
mkdir -p "$DEST"
python - <<PY
import sqlite3
src = sqlite3.connect("/data/db.sqlite3")
dst = sqlite3.connect("$DEST/db-$STAMP.sqlite3")
src.backup(dst)
dst.close(); src.close()
PY
tar -czf "$DEST/media-$STAMP.tar.gz" -C /data media 2>/dev/null || true
find "$DEST" -type f -mtime +30 -delete
