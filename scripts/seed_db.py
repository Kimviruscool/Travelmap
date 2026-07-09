# -*- coding: utf-8 -*-
"""destinations.json + GeoJSON → MySQL(destinations/seasons/destination_seasons) 적재.

실행: py scripts/seed_db.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import create_app  # noqa: E402
from geo import DATA_DIR, build_fallback_info, derive_destinations, seasons_from_label  # noqa: E402
from models import Destination, Season, db  # noqa: E402

CURATED = json.loads((DATA_DIR / "destinations.json").read_text(encoding="utf-8"))
CURATED_BY_KEY = {(d["province"], d["name"]): d for d in CURATED}


def main():
    app = create_app()
    with app.app_context():
        season_rows = {s.name: s for s in Season.query.all()}
        if not season_rows:
            raise SystemExit("seasons 테이블이 비어 있습니다. sql/schema.sql을 먼저 실행하세요.")

        existing = {d.id: d for d in Destination.query.all()}
        dest_units = derive_destinations()
        created, updated = 0, 0
        for unit in dest_units:
            key = (unit["province"], unit["name"])
            curated = CURATED_BY_KEY.get(key)
            info = curated or build_fallback_info(unit["id"], unit["name"], unit["province"])

            row = existing.get(unit["id"])
            if row is None:
                row = Destination(id=unit["id"])
                db.session.add(row)
                created += 1
            else:
                updated += 1

            row.name = unit["name"]
            row.province = unit["province"]
            row.tagline = info.get("tagline")
            row.description = info.get("description")
            row.spots = info.get("spots") or []
            row.foods = info.get("foods") or []
            row.tags = info.get("tags") or []
            row.season_label = info.get("season")
            row.is_curated = bool(curated)
            names = seasons_from_label(info.get("season"), list(season_rows.keys()))
            row.seasons = [season_rows[n] for n in names]

        # destinations는 upsert만 하고 삭제하지 않는다 — Destination을 지우면 visited가
        # ON DELETE CASCADE로 함께 삭제되어, 재배포/재시딩할 때마다 회원들의 방문기록이
        # 사라지는 사고로 이어지기 때문 (지금 배포 준비 중 발견해 upsert로 고침).
        db.session.commit()
        print(f"[seed_db] 신규 {created}개, 갱신 {updated}개 (총 {created + updated}개, 큐레이션 {len(CURATED_BY_KEY)}곳 포함).")


if __name__ == "__main__":
    main()
