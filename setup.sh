#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
python3 -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: -r requirements.txt
digest=fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1
if ! echo "$digest  hand.task" | shasum -a 256 -c - >/dev/null 2>&1; then
    tmp=$(mktemp ./hand.task.XXXXXX)
    trap 'rm -f "$tmp"' EXIT
    curl -fsSL --retry 2 https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task -o "$tmp"
    echo "$digest  $tmp" | shasum -a 256 -c -
    mv "$tmp" hand.task
fi
.venv/bin/python camera.py --test
