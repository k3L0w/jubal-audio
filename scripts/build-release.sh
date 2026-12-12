#!/usr/bin/env bash
# Gera tarball de release + checksums em dist/.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VERSION="$(cat "$REPO_ROOT/VERSION" 2>/dev/null || echo "0.1.0")"
DIST="$REPO_ROOT/dist"
NAME="jubal-audio-$VERSION"
STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT

mkdir -p "$DIST" "$STAGE/$NAME"
rm -f "$DIST/$NAME.tar.gz" "$DIST/SHA256SUMS"

tar -C "$REPO_ROOT" \
  --exclude-vcs \
  --exclude='.venv*' \
  --exclude='venv' \
  --exclude='.pytest_cache' \
  --exclude='.ruff_cache' \
  --exclude='.vsh' \
  --exclude='__pycache__' \
  --exclude='*.pyc' \
  --exclude='backend/output' \
  --exclude='backend/input' \
  --exclude='node_modules' \
  --exclude='.next' \
  --exclude='dist' \
  --exclude='benchmarks/synthetic-audio' \
  --exclude='*.wav' \
  --exclude='*.mp3' \
  --exclude='*.tar.gz' \
  --exclude='.DS_Store' \
  --exclude='./apps/web' \
  --exclude='./apps/api' \
  --exclude='./services/worker-separation' \
  --exclude='./services/media-processing' \
  --exclude='./infra' \
  --exclude='./benchmarks' \
  --exclude='./packages' \
  --exclude='./docs/audits' \
  --exclude='./docs/benchmarks' \
  --exclude='./docs/infra' \
  --exclude='./docs/architecture' \
  --exclude='./docs/security' \
  --exclude='./docs/ops' \
  --exclude='./docs/SPRINT0' \
  --exclude='./docs/SPRINT1' \
  --exclude='./docs/SPRINT2' \
  --exclude='./docs/SPRINT3' \
  --exclude='./docs/HANDOFF_*' \
  --exclude='./docs/*_REPORT*' \
  --exclude='./docs/*_SPEC*' \
  --exclude='./docs/*_RESULTS*' \
  --exclude='./docs/EXECUTION_PLAN_*' \
  --exclude='./docs/GCP_*' \
  --exclude='./skills' \
  --exclude='./.github' \
  --exclude='./Dockerfile' \
  --exclude='./tests' \
  --exclude='./scripts/benchmarks' \
  --exclude='./setup_env.sh' \
  --exclude='./PRICING_STRATEGY.md' \
  --exclude='./PRODUCT_BRIEF.md' \
  --exclude='./ROADMAP.md' \
  --exclude='./ARCHITECTURE.md' \
  --exclude='./SECURITY.md' \
  -cf - . | tar -C "$STAGE/$NAME" -xf -

tar -C "$STAGE" -czf "$DIST/$NAME.tar.gz" "$NAME"

cd "$DIST"
sha256sum "$NAME.tar.gz" > SHA256SUMS

echo "Pacote: $DIST/$NAME.tar.gz"
echo "Checksum: $DIST/SHA256SUMS"
cat "$DIST/SHA256SUMS"
