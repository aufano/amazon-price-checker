#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="${1:-$(cd "$(dirname "$0")/.." && pwd)}"
cd "$REPO_DIR"

echo "==> Comprobando Docker..."
if ! command -v docker >/dev/null; then
  echo "Instala Docker: https://docs.docker.com/engine/install/debian/"
  exit 1
fi

if ! docker compose version >/dev/null 2>&1; then
  echo "Instala Docker Compose plugin."
  exit 1
fi

if [ ! -f .env ]; then
  cp .env.example .env
  echo "Creado .env — edítalo con TELEGRAM_BOT_TOKEN y TELEGRAM_CHAT_ID"
  exit 1
fi

mkdir -p data

echo "==> Construyendo y arrancando..."
docker compose up -d --build

echo ""
echo "Listo. UI en http://$(hostname -I | awk '{print $1}'):8002"
echo "Logs: docker compose logs -f"
