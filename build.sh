#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/frontend"
node -e 'const [major, minor]=process.versions.node.split(".").map(Number);if (!(major>=23||major===22&&minor>=12||major===20&&minor>=19)){console.error("Use Node 22.12+ or 20.19+");process.exit(1)}'
if [[ ! -x node_modules/.bin/vite || ! -x node_modules/.bin/tsc || ! -s package-lock.json || package.json -nt node_modules/.package-lock.json ]]; then
    if [[ -s package-lock.json && ! package.json -nt package-lock.json ]]; then
        npm ci --no-fund --no-audit
    else
        npm install --no-fund --no-audit
    fi
fi
npm test
npm run build
