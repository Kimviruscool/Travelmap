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
        db.session.query(Destination).delete()
        db.session.commit()

        season_rows = {s.name: s for s in Season.query.all()}
        if not season_rows:
            raise SystemExit("seasons 테이블이 비어 있습니다. sql/schema.sql을 먼저 실행하세요.")

        dest_units = derive_destinations()
        created = 0
        for unit in dest_units:
            key = (unit["province"], unit["name"])
            curated = CURATED_BY_KEY.get(key)
            info = curated or build_fallback_info(unit["id"], unit["name"], unit["province"])

            row = Destination(
                id=unit["id"],
                name=unit["name"],
                province=unit["province"],
                tagline=info.get("tagline"),
                description=info.get("description"),
                spots=info.get("spots") or [],
                foods=info.get("foods") or [],
                tags=info.get("tags") or [],
                season_label=info.get("season"),
                is_curated=bool(curated),
            )
            names = seasons_from_label(info.get("season"), list(season_rows.keys()))
            row.seasons = [season_rows[n] for n in names]
            db.session.add(row)
            created += 1

        db.session.commit()
        print(f"[seed_db] {created}개 여행지 적재 완료 (큐레이션 {len(CURATED_BY_KEY)}곳 포함).")


if __name__ == "__main__":
    main()
