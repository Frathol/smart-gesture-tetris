#!/usr/bin/env bash
set -e

PI_USER="irengberi"
PI_HOST="${1:-10.116.213.226}"
PI_DIR="~/Documents/embedded/smart-gesture-tetris/"

rsync -avz \
  --exclude '.git' \
  --exclude 'venv' \
  --exclude '__pycache__' \
  --exclude '*.pyc' \
  --exclude 'logs/*.csv' \
  ./ "${PI_USER}@${PI_HOST}:${PI_DIR}"

echo "Sync selesai -> ${PI_USER}@${PI_HOST}:${PI_DIR}"
