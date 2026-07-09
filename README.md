# 방랑자의 지도 🧭

> 전국을 떠도는 방랑자여, 그대는 어디까지 가봤는가?

대한민국 시군구 지도를 Three.js 3D로 렌더링하고, 룰렛 방식으로 랜덤 여행지를
추천하는 Flask 웹사이트. 회원가입/로그인 후 "방문완료" 기록이 MySQL에 저장된다.

## 실행 방법

### 1. MySQL 준비

MySQL 서버가 실행 중이어야 하며(기본값 `root` / `1234`), 아래 스키마를 적용한다.

```bash
mysql -u root -p < sql/schema.sql
```

`sql/schema.sql`은 `travelmap` 데이터베이스와 `users`, `seasons`, `destinations`,
`destination_seasons`, `visited` 테이블을 생성하고 계절 4종(봄/여름/가을/겨울)을 미리 채운다.
접속 정보를 바꾸려면 환경변수로 재정의할 수 있다: `TRAVELMAP_DB_USER`,
`TRAVELMAP_DB_PASSWORD`, `TRAVELMAP_DB_HOST`, `TRAVELMAP_DB_PORT`, `TRAVELMAP_DB_NAME`.

### 2. 패키지 설치 & 여행지 데이터 적재

```bash
py -m pip install -r requirements.txt
py scripts/seed_db.py   # data/destinations.json + GeoJSON → MySQL 적재 (230개 여행지)
```

### 3. 서버 실행

```bash
py app.py
```

브라우저에서 http://127.0.0.1:5000 접속.

## Docker로 배포하기

Docker와 Docker Compose만 있으면 MySQL 설치 없이 어디서든 `docker compose up`으로 실행 가능하다.

```bash
cp .env.example .env
# .env를 열어 TRAVELMAP_DB_PASSWORD, TRAVELMAP_SECRET_KEY를 반드시 실제 값으로 변경
#   (시크릿 키 생성: python -c "import secrets; print(secrets.token_hex(32))")

docker compose up -d --build
```

- `app` 컨테이너가 뜰 때 `docker/entrypoint.sh`가 MySQL 연결을 기다린 뒤 `scripts/seed_db.py`를
  자동 실행해 여행지 데이터를 채우고 `gunicorn`으로 서버를 띄운다.
- `db` 컨테이너는 최초 기동 시 `sql/schema.sql`을 자동 적용한다(`docker-entrypoint-initdb.d`).
  이미 데이터가 있는 볼륨에서는 다시 실행되지 않는다.
- `seed_db.py`는 upsert 방식이라 **재배포해도 회원·방문기록이 삭제되지 않는다**
  (destinations만 최신 내용으로 갱신됨).
- 데이터는 `db_data`라는 named volume에 영구 저장된다. `docker compose down -v`는
  이 볼륨까지 지우므로 주의.

로컬 개발(Windows에서 `py app.py`)과 Docker 배포는 같은 코드베이스를 그대로 쓰며,
`TRAVELMAP_*` 환경변수로 동작이 갈린다 — 로컬은 `.env` 파일(선택) 또는 하드코딩된
개발용 기본값(`root`/`1234`)을, Docker는 `docker-compose.yml`이 `.env`에서 읽은 값을
컨테이너 환경변수로 주입한다.

## 기능

- **3D 지도** — 통계청 시군구 경계(GeoJSON) 251개를 입체 돌출(Extrude)로 렌더링,
  마우스 드래그 회전 / 휠 확대 / 호버 하이라이트 & 툴팁
- **랜덤 여행지 룰렛** — 점점 느려지는 하이라이트 스핀 → 카메라 비행 →
  당첨 지역이 솟아오르는 팝 애니메이션
- **필터** — 시도별 범위, 계절별(봄/여름/가을/겨울) 추천, 인기 여행지 위주, 가본 곳 제외
- **세분화된 지역 단위** — 특별시·광역시는 구/군 단위(예: 인천광역시 - 미추홀구, 동구, 중구, 연수구, 강화군)로,
  일반 시는 시 단위로 여행지를 구성 (세종특별자치시만 구 분할 없이 단일 지역)
- **로그인 / 회원가입** — 우측 상단 위젯. 아이디·비밀번호 기반 가입(비밀번호는 해시 저장),
  Flask-Login 세션 유지
- **여행지 정보 카드** — 한 줄 소개, 설명, 추천 명소, 먹거리, 추천 시기,
  네이버 검색/지도 바로가기
- **정복 기록 (MySQL 연동)** — 로그인 사용자만 "여기 가봤어요" 토글 가능,
  `visited` 테이블에 저장되어 재로그인 시에도 유지. 지도에 스탬프 색 표시,
  진행률 카운터 (n / 230곳)

## 구조

```
app.py                                  Flask 앱 팩토리 + REST API (DB/로그인 포함)
geo.py                                  GeoJSON → 230개 여행지 단위 변환 (공용 로직)
models.py                               SQLAlchemy 모델: User, Season, Destination, Visited
sql/schema.sql                          MySQL DDL (테이블 생성 + 계절 시드, 재실행해도 안전)
scripts/seed_db.py                      destinations.json → MySQL upsert 스크립트
data/skorea_municipalities_geo.json     시군구 경계 GeoJSON (통계청 2013, southkorea-maps)
data/destinations.json                  큐레이션 여행지 77곳 원본 (광역시는 구/군 단위, 명소·먹거리·추천계절)
templates/index.html                    메인 페이지 + 로그인 모달 (Three.js importmap)
static/js/main.js                       3D 지도 · 룰렛 · 로그인 · 방문기록 연동
static/css/style.css                    글래스모피즘 UI
Dockerfile                              앱 컨테이너 이미지 (Python 3.12 + gunicorn)
docker-compose.yml                      app + MySQL 컨테이너 구성
docker/entrypoint.sh                    DB 대기 → seed_db.py → gunicorn 실행
.env.example                            배포 시 채워야 할 환경변수 템플릿
```

## 데이터베이스 스키마

| 테이블 | 설명 |
|---|---|
| `users` | 아이디 테이블 — id, username(unique), password_hash, email, created_at |
| `seasons` | 계절 테이블 — 봄/여름/가을/겨울 4종 |
| `destinations` | 여행지 테이블 — id(`'37-영주시'`, `'23-미추홀구'` 형식), name, province, tagline, description, spots/foods/tags(JSON), is_curated |
| `destination_seasons` | 여행지 ↔ 계절 다대다 (계절별 "가기 좋은 곳" 분류) |
| `visited` | 방문완료 테이블 — user_id + destination_id (UNIQUE), visited_at |

## API

| 엔드포인트 | 설명 |
|---|---|
| `GET /api/map` | 시군구 GeoJSON |
| `GET /api/destinations` | 여행지 목록 + 시도/계절 목록 |
| `GET /api/random?province=&season=&curated_only=1&exclude=id,id` | 랜덤 추천 |
| `GET /api/destination/<id>` | 특정 여행지 상세 |
| `POST /api/auth/register` `{username,password,email?}` | 회원가입 |
| `POST /api/auth/login` `{username,password}` | 로그인 |
| `POST /api/auth/logout` | 로그아웃 |
| `GET /api/auth/me` | 현재 로그인 사용자 |
| `GET /api/visited` | 로그인 사용자의 방문완료 목록 (로그인 필요) |
| `POST /api/visited/<id>` / `DELETE /api/visited/<id>` | 방문완료 등록/취소 (로그인 필요) |
