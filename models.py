# -*- coding: utf-8 -*-
"""SQLAlchemy 모델 — 아이디 / 계절 / 여행지 / 방문완료 테이블."""
from datetime import datetime

from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash

db = SQLAlchemy()


class User(db.Model, UserMixin):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    email = db.Column(db.String(120), nullable=True)
    created_at = db.Column(db.TIMESTAMP, default=datetime.utcnow)

    visited = db.relationship("Visited", backref="user", cascade="all, delete-orphan")

    def set_password(self, raw_password: str) -> None:
        self.password_hash = generate_password_hash(raw_password)

    def check_password(self, raw_password: str) -> bool:
        return check_password_hash(self.password_hash, raw_password)


class Season(db.Model):
    __tablename__ = "seasons"

    id = db.Column(db.SmallInteger, primary_key=True)
    name = db.Column(db.String(20), unique=True, nullable=False)
    display_order = db.Column(db.SmallInteger, nullable=False)


# 여행지 ↔ 계절 다대다 연결 테이블
destination_seasons = db.Table(
    "destination_seasons",
    db.Column("destination_id", db.String(20), db.ForeignKey("destinations.id", ondelete="CASCADE"), primary_key=True),
    db.Column("season_id", db.SmallInteger, db.ForeignKey("seasons.id", ondelete="CASCADE"), primary_key=True),
)


class Destination(db.Model):
    __tablename__ = "destinations"

    id = db.Column(db.String(20), primary_key=True)  # 예: '37-영주시'
    name = db.Column(db.String(100), nullable=False)
    province = db.Column(db.String(50), nullable=False, index=True)
    tagline = db.Column(db.String(255), nullable=True)
    description = db.Column(db.Text, nullable=True)
    spots = db.Column(db.JSON, nullable=True)
    foods = db.Column(db.JSON, nullable=True)
    tags = db.Column(db.JSON, nullable=True)
    season_label = db.Column(db.String(50), nullable=True)
    is_curated = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.TIMESTAMP, default=datetime.utcnow)

    seasons = db.relationship("Season", secondary=destination_seasons, backref="destinations")

    def to_dict(self, codes=None):
        return {
            "id": self.id,
            "name": self.name,
            "province": self.province,
            "curated": bool(self.is_curated),
            "codes": codes or [],
            "info": {
                "tagline": self.tagline,
                "description": self.description,
                "spots": self.spots or [],
                "foods": self.foods or [],
                "season": self.season_label,
                "seasons": [s.name for s in self.seasons],
                "tags": self.tags or [],
            },
        }


class Visited(db.Model):
    __tablename__ = "visited"
    __table_args__ = (db.UniqueConstraint("user_id", "destination_id", name="uniq_user_dest"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    destination_id = db.Column(db.String(20), db.ForeignKey("destinations.id", ondelete="CASCADE"), nullable=False)
    visited_at = db.Column(db.TIMESTAMP, default=datetime.utcnow)
