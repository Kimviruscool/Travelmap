# -*- coding: utf-8 -*-
"""GeoJSON 시군구 코드 → 여행지 단위 변환 로직 (app.py, seed_db.py 공용)."""
import json
import random
import re
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
GEOJSON_PATH = DATA_DIR / "skorea_municipalities_geo.json"

# 통계청 행정구역 코드 앞 2자리 → 시도명
PROVINCES = {
    "11": "서울특별시", "21": "부산광역시", "22": "대구광역시", "23": "인천광역시",
    "24": "광주광역시", "25": "대전광역시", "26": "울산광역시", "29": "세종특별자치시",
    "31": "경기도", "32": "강원도", "33": "충청북도", "34": "충청남도",
    "35": "전라북도", "36": "전라남도", "37": "경상북도", "38": "경상남도",
    "39": "제주특별자치도",
}
# 세종특별자치시는 이 데이터셋에서 구/군 하위 분할 없이 단일 지역으로만 존재
SEJONG_PREFIX = "29"
# 2013년 통계청 경계 기준 데이터라 이후 개명된 행정구역명을 최신 명칭으로 보정
# (예: 인천 남구 → 미추홀구, 2018년 개명. 경계 자체는 변경 없음)
# 독도(37440, 직접 추가한 폴리곤)는 행정구역상 울릉군 소속이므로 같은 여행지로 병합
NAME_OVERRIDES = {
    ("23", "남구"): "미추홀구",
    ("37", "독도"): "울릉군",
}
# "수원시권선구" 같은 일반시 산하 행정구 → "수원시"로 병합
_CITY_DISTRICT = re.compile(r"^(.+?시)(.+구)$")


def dest_name(prefix: str, name: str) -> str:
    if prefix == SEJONG_PREFIX:
        return PROVINCES[prefix]
    name = NAME_OVERRIDES.get((prefix, name), name)
    if prefix in {"11", "21", "22", "23", "24", "25", "26"}:
        # 특별시·광역시는 구/군 단위를 그대로 개별 여행지로 사용
        return name
    m = _CITY_DISTRICT.match(name)
    return m.group(1) if m else name


def load_geojson(path: Path = GEOJSON_PATH) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def derive_destinations(geojson: dict | None = None) -> list[dict]:
    """GeoJSON features를 병합해 여행지 단위 목록을 만든다 (광역시는 구/군 단위 유지).

    반환: [{"id", "name", "province", "codes": [...]}]  (id, name 오름차순 정렬)
    """
    geojson = geojson or load_geojson()
    merged: dict[str, dict] = {}
    for feat in geojson["features"]:
        props = feat["properties"]
        code = props["code"]
        prefix = code[:2]
        province = PROVINCES[prefix]
        name = dest_name(prefix, props["name"])
        dest_id = f"{prefix}-{name}"
        dest = merged.setdefault(dest_id, {
            "id": dest_id, "name": name, "province": province, "codes": [],
        })
        dest["codes"].append(code)
    return sorted(merged.values(), key=lambda d: d["id"])


SEASON_NAMES = ["봄", "여름", "가을", "겨울"]

FALLBACK_TAGLINES = [
    "아직 덜 알려진, 숨은 보석 같은 곳",
    "관광객보다 현지의 일상이 먼저 보이는 곳",
    "지도에서 한 번쯤 눈길이 머무는 곳",
    "느린 여행이 어울리는 조용한 동네",
]


def build_fallback_info(dest_id: str, name: str, province: str) -> dict:
    """큐레이션이 없는 여행지에 사용할 기본 안내문 (DB seed·API 폴백 공용)."""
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


def seasons_from_label(label: str, all_season_names: list) -> list:
    """'봄·가을', '겨울(해돋이)·여름', '사계절' 같은 표기에서 계절명을 추출."""
    if not label or "사계절" in label:
        return list(all_season_names)
    found = [name for name in SEASON_NAMES if name in label]
    return found or list(all_season_names)
