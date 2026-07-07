# -*- coding: utf-8 -*-
"""destinations.json + GeoJSON → MySQL(destinations/seasons/destination_seasons) 적재.

실행: py scripts/seed_db.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import create_app  # noqa: E402
from geo import DATA_DIR, derive_destinations  # noqa: E402
from models import Destination, Season, db  # noqa: E402

SEASON_NAMES = ["봄", "여름", "가을", "겨울"]

CURATED = json.loads((DATA_DIR / "destinations.json").read_text(encoding="utf-8"))
CURATED_BY_KEY = {(d["province"], d["name"]): d for d in CURATED}

FALLBACK_TAGLINES = [
    "아직 덜 알려진, 숨은 보석 같은 곳",
    "관광객보다 현지의 일상이 먼저 보이는 곳",
    "지도에서 한 번쯤 눈길이 머무는 곳",
    "느린 여행이 어울리는 조용한 동네",
]


def seasons_from_label(label: str, all_seasons: dict) -> list:
    """'봄·가을', '겨울(해돋이)·여름', '사계절' 같은 표기에서 계절을 추출."""
    if not label or "사계절" in label:
        return list(all_seasons.values())
    found = [all_seasons[name] for name in SEASON_NAMES if name in label]
    return found or list(all_seasons.values())


def build_fallback_info(dest_id: str, name: str, province: str) -> dict:
    import random
    rng = random.Random(dest_id)
    return {
        "tagline": rng.choice(FALLBACK_TAGLINES),
        "description": (
            f"{name}은(는) {province}에 자리한 여행지입니다. "
            "잘 알려진 관광 코스는 적지만, 그만큼 붐비지 않는 풍경과 "
            "동네만의 맛집·시장을 천천히 둘러보는 재미가 있습니다."
        ),
        "spots": [], "foods": [], "season": "사계절", "tags": ["숨은 여행지"],
    }


def main():
    app = create_app()
    with app.app_context():
        db.session.query(Destination).delete()
        db.session.commit()

        all_seasons = {s.name: s for s in Season.query.all()}
        if not all_seasons:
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
            row.seasons = seasons_from_label(info.get("season"), all_seasons)
            db.session.add(row)
            created += 1

        db.session.commit()
        print(f"[seed_db] {created}개 여행지 적재 완료 (큐레이션 {len(CURATED_BY_KEY)}곳 포함).")


if __name__ == "__main__":
    main()
