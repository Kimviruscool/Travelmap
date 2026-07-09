-- ============================================================
-- Travel Map — MySQL 스키마
-- 실행: mysql -u root -p < sql/schema.sql
-- 여러 번 실행해도 안전하도록 CREATE TABLE IF NOT EXISTS만 사용한다.
-- (예전엔 DROP TABLE로 시작해서, 재실행할 때마다 회원·방문기록이
--  통째로 날아가는 사고가 있었음 — 절대 DROP TABLE을 다시 넣지 말 것)
-- ============================================================

CREATE DATABASE IF NOT EXISTS travelmap
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

USE travelmap;

-- ------------------------------------------------------------
-- 1) 아이디(회원) 테이블
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS users (
  id            INT AUTO_INCREMENT PRIMARY KEY,
  username      VARCHAR(50)  NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  email         VARCHAR(120) NULL,
  created_at    TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ------------------------------------------------------------
-- 2) 계절 테이블
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS seasons (
  id            TINYINT AUTO_INCREMENT PRIMARY KEY,
  name          VARCHAR(20) NOT NULL UNIQUE,   -- 봄 / 여름 / 가을 / 겨울
  display_order TINYINT     NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

INSERT IGNORE INTO seasons (name, display_order) VALUES
  ('봄', 1), ('여름', 2), ('가을', 3), ('겨울', 4);

-- ------------------------------------------------------------
-- 3) 여행지 테이블
--    id 는 통계청 시도코드(2자리)-지역명 형식 (예: '37-영주시')
--    spots/foods/tags 는 리스트를 JSON 배열로 저장
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS destinations (
  id           VARCHAR(20)  PRIMARY KEY,
  name         VARCHAR(100) NOT NULL,
  province     VARCHAR(50)  NOT NULL,
  tagline      VARCHAR(255) NULL,
  description  TEXT         NULL,
  spots        JSON         NULL,
  foods        JSON         NULL,
  tags         JSON         NULL,
  season_label VARCHAR(50)  NULL,             -- 원본 표기 (예: '봄·가을')
  is_curated   TINYINT(1)   NOT NULL DEFAULT 0,
  created_at   TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_province (province)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ------------------------------------------------------------
-- 4) 여행지 ↔ 계절 다대다 분류 테이블
--    "봄에 가기 좋은 곳", "겨울에 가기 좋은 곳" 조회에 사용
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS destination_seasons (
  destination_id VARCHAR(20) NOT NULL,
  season_id      TINYINT     NOT NULL,
  PRIMARY KEY (destination_id, season_id),
  FOREIGN KEY (destination_id) REFERENCES destinations(id) ON DELETE CASCADE,
  FOREIGN KEY (season_id)      REFERENCES seasons(id)      ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ------------------------------------------------------------
-- 5) 방문완료 테이블 (회원별 여행지 방문 기록)
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS visited (
  id             INT AUTO_INCREMENT PRIMARY KEY,
  user_id        INT         NOT NULL,
  destination_id VARCHAR(20) NOT NULL,
  visited_at     TIMESTAMP   NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uniq_user_dest (user_id, destination_id),
  FOREIGN KEY (user_id)        REFERENCES users(id)        ON DELETE CASCADE,
  FOREIGN KEY (destination_id) REFERENCES destinations(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- select * from visited;
-- select * from users;
-- select * from seasons;
-- select * from destinations;
-- select * from destination_seasons;