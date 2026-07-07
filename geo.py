# -*- coding: utf-8 -*-
"""GeoJSON 시군구 코드 → 여행지 단위 변환 로직 (app.py, seed_db.py 공용)."""
import json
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
NAME_OVERRIDES = {
    ("23", "남구"): "미추홀구",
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
