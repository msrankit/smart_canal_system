#!/usr/bin/env bash
# Only needed if you edit dashboard/src/app.jsx:  recompiles JSX -> dashboard/app.js (requires Node).
set -euo pipefail
cd "$(dirname "$0")"
npx --yes esbuild@0.21 src/app.jsx --outfile=app.js --target=es2018
