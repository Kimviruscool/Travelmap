#!/bin/sh
set -e

echo "[entrypoint] MySQL 연결 대기 중..."
python - <<'PY'
import os
import sys
import time

import pymysql

host = os.environ.get("TRAVELMAP_DB_HOST", "db")
port = int(os.environ.get("TRAVELMAP_DB_PORT", "3306"))
user = os.environ.get("TRAVELMAP_DB_USER", "root")
password = os.environ.get("TRAVELMAP_DB_PASSWORD", "")
name = os.environ.get("TRAVELMAP_DB_NAME", "travelmap")

for attempt in range(60):
    try:
        conn = pymysql.connect(host=host, port=port, user=user, password=password, database=name)
        conn.close()
        print("[entrypoint] MySQL 연결 성공")
        sys.exit(0)
    except Exception as exc:  # noqa: BLE001
        print(f"[entrypoint] 대기 중... ({attempt + 1}/60) {exc}")
        time.sleep(2)

print("[entrypoint] MySQL 연결 실패 - 종료")
sys.exit(1)
PY

echo "[entrypoint] 여행지 데이터 시딩 (upsert, 기존 회원/방문기록은 건드리지 않음)..."
python scripts/seed_db.py

echo "[entrypoint] 앱 시작: $*"
exec "$@"
