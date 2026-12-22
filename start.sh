#!/bin/sh
cd "$(dirname "$0")" || exit 1
command -v node >/dev/null || { echo "This app needs Node.js 22 or newer: https://nodejs.org (or: brew install node)"; exit 1; }
exec node app/server.mjs --open
