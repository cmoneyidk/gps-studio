#!/bin/bash
# Run with:  bash start.sh
cd "$(dirname "$0")" || exit 1
[ -d .venv ] || python3 -m venv .venv || exit 1
.venv/bin/pip install -q -r requirements.txt || { echo "Install failed. You need a recent Python 3 and internet."; exit 1; }
.venv/bin/pymobiledevice3 mounter auto-mount || echo "(Developer image step reported a problem; continuing.)"
.venv/bin/python app.py
