#!/bin/sh
# Build the installable plugin folder in out/tarantula-pro (needs Node + npm).
set -e
cd "$(dirname "$0")"
[ -d node_modules ] || npm ci --ignore-scripts   # pinned lock file; no package install scripts
npm run build
rm -rf out && mkdir -p out/tarantula-pro/dist out/tarantula-pro/py_modules
cp plugin.json package.json main.py out/tarantula-pro/
cp ../../LICENSE out/tarantula-pro/
cp dist/index.js out/tarantula-pro/dist/
# the same protocol module Deadband uses
cp ../../vendors/gamesir/models/t3pro/protocol.py out/tarantula-pro/py_modules/t3pro_protocol.py
echo "install: sudo cp -r out/tarantula-pro ~/homebrew/plugins/ && sudo systemctl restart plugin_loader"
