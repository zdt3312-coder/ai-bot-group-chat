#!/usr/bin/env bash
# 一键部署：./install.sh   （需要 Docker；没有 Docker 会自动改用 python3 直接跑）
set -e
cd "$(dirname "$0")"
[ -f .env ] || cp .env.example .env
if command -v docker >/dev/null 2>&1; then
  echo "🐳 用 Docker 部署中…"
  docker compose up -d --build
  echo "✅ 已启动：http://localhost:8000"
  echo "   停止：docker compose down"
else
  echo "未检测到 Docker，改用 python3 直接运行（零依赖）…"
  echo "✅ 启动后打开：http://localhost:8000"
  exec python3 main.py
fi
