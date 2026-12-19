# DB 연결 상태 API

작성일: 2026-12-13. 추적: **R-18 → F-34 → S-01/M-09 → T-26**.

## 1. API 개요

| 항목 | 계약 |
| --- | --- |
| Method / Endpoint | GET /health/dbcheck |
| 목적 | 초기 화면 자동 조회·DB 상태 새로고침 |
| 정상 처리 | 200. 개별 DB 장애도 각각 상태와 전체 degraded로 반환 |
| 예기치 못한 앱 오류 | 500, 비밀정보 없는 응답 |
| 전체 status | 두 DB 모두 connected면 ok, 그 외 degraded |

## 2. Request Body

없음. 접속 정보는 루트 .env에서만 읽고 HTTP로 받지 않는다. 시작 시 DB를 연결하지 않는다. 초기 화면이 이 API를 요청하면 연결 확인이 시작된다. 기존 GET /api/health는 프로세스 생존 확인으로 유지한다.

## 3. Response Body

| 필드 | 타입 | 의미 |
| --- | --- | --- |
| status | ok / degraded | 전체 상태 |
| postgresql.status / chromadb.status | 상태 enum | 각 DB 결과 |
| postgresql.message / chromadb.message | string | 비밀번호·접속 문자열·실제 예외 없는 안내 |

| 상태 enum | 화면 | 의미 |
| --- | --- | --- |
| connected | 연결됨 | 기본 질의 또는 기존 Chroma 메타정보 접근 성공 |
| not_configured | 설정 필요 | 필수 PG 설정 누락 |
| configuration_error | 설정 오류 | PGSSLMODE·포트·시간·경로 형식 오류 |
| not_initialized | 미초기화 | 지정 경로에 기존 Chroma DB가 없음 |
| unavailable | 연결 실패 | 인증/권한/응답/호환성/시간 초과 |

구조 예시이며 실제 관측 응답은 아니다.

```json
{
  "status": "degraded",
  "postgresql": {"status": "not_configured", "message": "PostgreSQL 설정이 필요합니다: PGHOST, PGDATABASE, PGUSER, PGSSLMODE"},
  "chromadb": {"status": "not_initialized", "message": "설정 경로에 초기화된 ChromaDB가 없습니다. 상태 확인에서는 새 DB를 생성하지 않습니다."}
}
```

## 4. 확인과 실패 처리

PostgreSQL은 명시 연결 모듈로 SELECT 1을 실행하고 닫는다. 상태 확인에만 연결 최대 3초(기존 설정이 더 짧으면 그 값), 질의 최대 3초를 적용한다. 업무 데이터 읽기/쓰기·테이블 생성·자동 커밋은 하지 않는다.

Chroma는 CHROMA_DB_PATH의 chroma.sqlite3 존재를 먼저 확인하고, 기존 PersistentClient의 컬렉션 메타정보에 접근한다. 새 DB/컬렉션·임베딩은 생성하지 않고 migrations=validate로 자동 마이그레이션을 적용하지 않는다. 익명 텔레메트리는 끄고 사용한 클라이언트는 닫는다. 저장 형식/SDK가 맞지 않으면 연결 실패다. [저장 구조](https://cookbook.chromadb.dev/core/storage-layout/), [클라이언트 API](https://github.com/chroma-core/chroma/blob/main/chromadb/api/client.py)

두 작업은 독립적으로 작업 스레드에서 확인하며 각각 8초 응답 제한을 둔다. 한도가 지나면 unavailable을 반환한다. 시작된 동기 드라이버 작업을 강제 종료하지는 않으며 해당 작업 종료 때 자원을 정리한다. 프런트 요청 대기는 15초다. React 개발 모드의 중복 구독은 진행 중 요청을 공유하며 완료 후 새로고침은 새 요청이다.

## 5. 관련 파일

| 역할 | 파일 |
| --- | --- |
| 지연 설정 검증 | backend/app/core/config.py |
| 라우터·스키마 | backend/app/api/routes/health.py, backend/app/api/schemas/health.py |
| 상태 서비스 | backend/app/services/database_health.py |
| PostgreSQL·Chroma | backend/app/db/postgres.py, backend/app/vectorstores/chroma.py |
| 초기 화면·카드 | frontend/src/App.tsx, frontend/src/components/DatabaseStatusCard.tsx |
| 요청·프록시 | frontend/src/services/api.ts, frontend/vite.config.ts |

## 6. 사용자 확인 방법

백엔드와 Vite를 재시작하고 http://127.0.0.1:5173 을 열면 PostgreSQL·ChromaDB 카드가 자동 확인된다. DB 상태 새로고침으로 다시 조회한다. /health 개발 프록시를 추가했으므로 Vite 재시작도 필요하다. .env 변경 후에는 설정 캐시를 갱신하도록 백엔드를 다시 시작한다.

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health/dbcheck | ConvertTo-Json -Depth 4
```

Swagger의 GET /health/dbcheck로도 확인 가능하다. 이는 안내이며 직접 실행하지 않았다. connected는 검색/임베딩 품질이나 업무 저장 전체 검증이 아니다. Chroma가 미초기화이면 기존 DB 경로 또는 후속 초기화/인덱싱 단계의 준비를 확인한다.

## PGSSLMODE 오류 기록

사용자 로그는 main.py의 get_settings() → Settings()에서 PGSSLMODE Literal 검증 실패를 보였다. DB 전용 설정을 앱 시작 시 검증하여 잘못된 DB 값이 전체 웹 서버를 중단시키던 구조가 원인이다. 실제 .env 값은 읽거나 바꾸지 않았으므로 구체적인 입력값은 단정하지 않는다.

Settings와 PostgreSQLSettings·ChromaStoreSettings를 분리해 DB 확인 요청 때만 각 설정을 검증하도록 수정했다. PGSSLMODE 공백·대소문자는 정규화하되 SSL 정책은 선택하지 않는다. 잘못된 값은 configuration_error와 허용 모드 안내로 표시하고 실제 비밀번호/잘못된 원문은 응답하지 않는다. 사용자가 서버에 맞게 값을 수정해야 한다.

## T-26 계획과 단계 판정

| 사례 | 구분 | 기대값 | 실제 결과 |
| --- | --- | --- | --- |
| 두 DB 정상 | 자동/수동 계획 | 각 connected·전체 ok | 미실행 |
| 잘못된/빈 PG 설정 | 자동/수동 계획 | 웹 시작을 막지 않고 설정 오류/필요, 다른 DB 결과 유지 | 미실행 |
| PG 연결/응답 실패·시간 초과 | 자동 계획 | unavailable·degraded·비밀 비노출 | 미실행 |
| Chroma 없음/잘못된 경로/형식 오류 | 자동/수동 계획 | 미초기화/설정 오류/연결 실패 구분, 새 DB 없음 | 미실행 |
| 초기 화면·새로고침·프록시 실패 | 자동/수동 계획 | 자동 조회·재조회·실패 안내 | 미실행 |

- 판정: **확인 필요**. 코드 작성과 사용자 로그 기반 분석은 완료, 수정 후 실제 동작은 미검증.
- 수정 전 근거: 사용자 제공 PGSSLMODE ValidationError. 직접 재현하지 않음.
- 수정 후: 소스 읽기 검토만 수행. 사용자 지시에 따라 서버/API/브라우저/빌드/테스트 미실행.
