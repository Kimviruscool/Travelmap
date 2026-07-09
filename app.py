# -*- coding: utf-8 -*-
"""랜덤 여행지 추천 — Flask 백엔드 (MySQL + 로그인)

여행지/계절 정보는 MySQL(travelmap)에서, 시군구 폴리곤 좌표는 GeoJSON에서 읽는다.
회원가입/로그인 후에만 '방문완료' 기록이 서버(DB)에 저장된다.
"""
import os

from dotenv import load_dotenv
from flask import Flask, jsonify, request, send_file, session
from flask_login import (
    LoginManager, current_user, login_required, login_user, logout_user,
)

from geo import GEOJSON_PATH, build_fallback_info, derive_destinations, seasons_from_label
from models import Destination, Season, User, Visited, db

load_dotenv()  # 로컬 개발용 .env 파일이 있으면 읽어들임 (Docker는 compose가 직접 환경변수로 주입)

DB_USER = os.environ.get("TRAVELMAP_DB_USER", "root")
DB_PASSWORD = os.environ.get("TRAVELMAP_DB_PASSWORD", "1234")
DB_HOST = os.environ.get("TRAVELMAP_DB_HOST", "127.0.0.1")
DB_PORT = os.environ.get("TRAVELMAP_DB_PORT", "3306")
DB_NAME = os.environ.get("TRAVELMAP_DB_NAME", "travelmap")
SQLALCHEMY_URI = (
    f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}?charset=utf8mb4"
)

# GeoJSON 기준 여행지 단위 (id -> 구성 시군구 코드 목록). 광역시는 구/군 단위 유지. 서버 시작 시 1회 계산.
# 이 목록이 항상 "정답" — DB(destinations 테이블)는 부가 정보(큐레이션)일 뿐, DB가 비어있거나
# 스키마 재적용으로 유실돼도 지도 위 모든 지역이 최소한의 정보로 응답되도록 보장한다.
DEST_UNITS = derive_destinations()
CODES_BY_ID = {u["id"]: u["codes"] for u in DEST_UNITS}
UNITS_BY_ID = {u["id"]: u for u in DEST_UNITS}
PROVINCES_ORDERED = sorted({u["province"] for u in DEST_UNITS})


def create_app():
    app = Flask(__name__)
    app.config["JSON_AS_ASCII"] = False
    app.config["SQLALCHEMY_DATABASE_URI"] = SQLALCHEMY_URI
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.secret_key = os.environ.get("TRAVELMAP_SECRET_KEY", "dev-secret-change-me")

    db.init_app(app)

    login_manager = LoginManager()
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    @login_manager.unauthorized_handler
    def unauthorized():
        return jsonify({"error": "로그인이 필요합니다."}), 401

    register_routes(app)
    return app


def _fallback_payload(unit: dict) -> dict:
    """DB에 아직 해당 여행지 행이 없을 때(재시딩 누락 등) 최소 정보로 응답을 채운다."""
    info = build_fallback_info(unit["id"], unit["name"], unit["province"])
    return {
        "id": unit["id"], "name": unit["name"], "province": unit["province"],
        "curated": False, "codes": unit["codes"],
        "info": {**info, "seasons": ["봄", "여름", "가을", "겨울"]},
    }


def _dest_payload_for_unit(unit: dict, row: Destination | None) -> dict:
    if row is not None:
        return row.to_dict(codes=unit["codes"])
    return _fallback_payload(unit)


def _get_or_create_destination_row(dest_id: str) -> Destination | None:
    """visited 등록 시 FK 무결성을 위해, geo 목록엔 있지만 DB엔 없는 여행지를 즉석에서 채워 넣는다."""
    row = Destination.query.get(dest_id)
    if row:
        return row
    unit = UNITS_BY_ID.get(dest_id)
    if not unit:
        return None
    info = build_fallback_info(unit["id"], unit["name"], unit["province"])
    row = Destination(
        id=unit["id"], name=unit["name"], province=unit["province"],
        tagline=info["tagline"], description=info["description"],
        spots=info["spots"], foods=info["foods"], tags=info["tags"],
        season_label=info["season"], is_curated=False,
    )
    season_names = seasons_from_label(info["season"], [s.name for s in Season.query.all()])
    row.seasons = Season.query.filter(Season.name.in_(season_names)).all()
    db.session.add(row)
    db.session.commit()
    return row


def register_routes(app: Flask):
    @app.route("/")
    def index():
        from flask import render_template
        return render_template("index.html")

    # ---------------- 지도 / 여행지 ----------------
    @app.route("/api/map")
    def api_map():
        return send_file(GEOJSON_PATH, mimetype="application/json")

    @app.route("/api/destinations")
    def api_destinations():
        rows_by_id = {d.id: d for d in Destination.query.all()}
        destinations = [_dest_payload_for_unit(u, rows_by_id.get(u["id"])) for u in DEST_UNITS]
        season_names = [s.name for s in Season.query.order_by(Season.display_order).all()] or [
            "봄", "여름", "가을", "겨울",
        ]
        return jsonify({
            "provinces": PROVINCES_ORDERED,
            "seasons": season_names,
            "destinations": destinations,
        })

    @app.route("/api/destination/<dest_id>")
    def api_destination(dest_id):
        unit = UNITS_BY_ID.get(dest_id)
        if not unit:
            return jsonify({"error": "unknown destination"}), 404
        return jsonify(_dest_payload_for_unit(unit, Destination.query.get(dest_id)))

    @app.route("/api/random")
    def api_random():
        import random

        province = request.args.get("province", "").strip()
        season = request.args.get("season", "").strip()
        curated_only = request.args.get("curated_only", "0") == "1"
        exclude = {x for x in request.args.get("exclude", "").split(",") if x}

        # DB가 비어있어도(재시딩 누락 등) 최소한 지역 필터만으로는 항상 응답 가능하도록
        # curated_only/season 필터가 걸리지 않은 경우엔 geo 목록을 기준으로 pool을 구성한다.
        if not curated_only and not season:
            units = DEST_UNITS
            if province:
                units = [u for u in units if u["province"] == province]
            if exclude:
                filtered = [u for u in units if u["id"] not in exclude]
                if filtered:
                    units = filtered
            if not units:
                return jsonify({"error": "조건에 맞는 여행지가 없습니다."}), 404
            unit = random.choice(units)
            return jsonify(_dest_payload_for_unit(unit, Destination.query.get(unit["id"])))

        query = Destination.query
        if province:
            query = query.filter(Destination.province == province)
        if curated_only:
            query = query.filter(Destination.is_curated.is_(True))
        if season:
            query = query.join(Destination.seasons).filter(Season.name == season)

        pool = query.all()
        if exclude:
            filtered = [d for d in pool if d.id not in exclude]
            if filtered:
                pool = filtered
        if not pool:
            return jsonify({"error": "조건에 맞는 여행지가 없습니다."}), 404

        row = random.choice(pool)
        return jsonify(_dest_payload_for_unit(UNITS_BY_ID[row.id], row))

    # ---------------- 회원가입 / 로그인 ----------------
    @app.route("/api/auth/register", methods=["POST"])
    def api_register():
        data = request.get_json(silent=True) or {}
        username = (data.get("username") or "").strip()
        password = data.get("password") or ""
        email = (data.get("email") or "").strip() or None

        if len(username) < 3 or len(username) > 50:
            return jsonify({"error": "아이디는 3~50자로 입력해주세요."}), 400
        if len(password) < 4:
            return jsonify({"error": "비밀번호는 4자 이상이어야 합니다."}), 400
        if User.query.filter_by(username=username).first():
            return jsonify({"error": "이미 사용 중인 아이디입니다."}), 409

        user = User(username=username, email=email)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        login_user(user)
        return jsonify({"id": user.id, "username": user.username}), 201

    @app.route("/api/auth/login", methods=["POST"])
    def api_login():
        data = request.get_json(silent=True) or {}
        username = (data.get("username") or "").strip()
        password = data.get("password") or ""

        user = User.query.filter_by(username=username).first()
        if not user or not user.check_password(password):
            return jsonify({"error": "아이디 또는 비밀번호가 올바르지 않습니다."}), 401

        login_user(user, remember=True)
        return jsonify({"id": user.id, "username": user.username})

    @app.route("/api/auth/logout", methods=["POST"])
    @login_required
    def api_logout():
        logout_user()
        session.clear()
        return jsonify({"ok": True})

    @app.route("/api/auth/me")
    def api_me():
        if current_user.is_authenticated:
            return jsonify({"id": current_user.id, "username": current_user.username})
        return jsonify(None)

    # ---------------- 방문완료 (로그인 필요) ----------------
    @app.route("/api/visited", methods=["GET"])
    @login_required
    def api_visited_list():
        rows = Visited.query.filter_by(user_id=current_user.id).all()
        return jsonify({"visited": [r.destination_id for r in rows]})

    @app.route("/api/visited/<dest_id>", methods=["POST"])
    @login_required
    def api_visited_add(dest_id):
        if not _get_or_create_destination_row(dest_id):
            return jsonify({"error": "unknown destination"}), 404
        if not Visited.query.filter_by(user_id=current_user.id, destination_id=dest_id).first():
            db.session.add(Visited(user_id=current_user.id, destination_id=dest_id))
            db.session.commit()
        return jsonify({"ok": True})

    @app.route("/api/visited/<dest_id>", methods=["DELETE"])
    @login_required
    def api_visited_remove(dest_id):
        row = Visited.query.filter_by(user_id=current_user.id, destination_id=dest_id).first()
        if row:
            db.session.delete(row)
            db.session.commit()
        return jsonify({"ok": True})


app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
