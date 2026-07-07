-- ============================================================
-- 방랑자의 지도 — MySQL 스키마
-- 실행: mysql -u root -p < sql/schema.sql
-- ============================================================

CREATE DATABASE IF NOT EXISTS travelmap
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

USE travelmap;

-- ------------------------------------------------------------
-- 1) 아이디(회원) 테이블
-- ------------------------------------------------------------
DROP TABLE IF EXISTS visited;
DROP TABLE IF EXISTS destination_seasons;
DROP TABLE IF EXISTS destinations;
DROP TABLE IF EXISTS seasons;
DROP TABLE IF EXISTS users;

CREATE TABLE users (
  id            INT AUTO_INCREMENT PRIMARY KEY,
  username      VARCHAR(50)  NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  email         VARCHAR(120) NULL,
  created_at    TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ------------------------------------------------------------
-- 2) 계절 테이블
-- ------------------------------------------------------------
CREATE TABLE seasons (
  id            TINYINT AUTO_INCREMENT PRIMARY KEY,
  name          VARCHAR(20) NOT NULL UNIQUE,   -- 봄 / 여름 / 가을 / 겨울
  display_order TINYINT     NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

INSERT INTO seasons (name, display_order) VALUES
  ('봄', 1), ('여름', 2), ('가을', 3), ('겨울', 4);

-- ------------------------------------------------------------
-- 3) 여행지 테이블
--    id 는 통계청 시도코드(2자리)-지역명 형식 (예: '37-영주시')
--    spots/foods/tags 는 리스트를 JSON 배열로 저장
-- ------------------------------------------------------------
CREATE TABLE destinations (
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
CREATE TABLE destination_seasons (
  destination_id VARCHAR(20) NOT NULL,
  season_id      TINYINT     NOT NULL,
  PRIMARY KEY (destination_id, season_id),
  FOREIGN KEY (destination_id) REFERENCES destinations(id) ON DELETE CASCADE,
  FOREIGN KEY (season_id)      REFERENCES seasons(id)      ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ------------------------------------------------------------
-- 5) 방문완료 테이블 (회원별 여행지 방문 기록)
-- ------------------------------------------------------------
CREATE TABLE visited (
  id             INT AUTO_INCREMENT PRIMARY KEY,
  user_id        INT         NOT NULL,
  destination_id VARCHAR(20) NOT NULL,
  visited_at     TIMESTAMP   NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uniq_user_dest (user_id, destination_id),
  FOREIGN KEY (user_id)        REFERENCES users(id)        ON DELETE CASCADE,
  FOREIGN KEY (destination_id) REFERENCES destinations(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ------------------------------------------------------------
-- 예시 조회
-- ------------------------------------------------------------
-- 봄에 가기 좋은 여행지 목록
--   SELECT d.name, d.province
--   FROM destinations d
--   JOIN destination_seasons ds ON ds.destination_id = d.id
--   JOIN seasons s ON s.id = ds.season_id
--   WHERE s.name = '봄';
--
-- 특정 회원이 방문 완료한 여행지
--   SELECT d.name, v.visited_at
--   FROM visited v
--   JOIN destinations d ON d.id = v.destination_id
--   WHERE v.user_id = 1;
