# 1단계 API 명세 — 서버 상태

## 1. API 개요

| 항목 | 내용 |
| --- | --- |
| API 이름 | 백엔드 생존 상태 확인 |
| 기능 설명 | FastAPI 프로세스가 요청에 응답하는지 확인. AI·Chroma·Gmail 연결 확인과 구분 |
| Method | GET |
| Endpoint | /api/health |
| 성공 상태 코드 | 200 |
| 실패 상태 코드 | 예상하지 못한 내부 오류 500. 프로세스 미실행/포트 불일치는 HTTP 응답이 없을 수 있음 |
| 연결 | 사용자 S-01 공통 서버 기반, F-02·F-25의 기반 설정 지원 |

## 2. Request Body

없음. 인증 정보·개인정보·질의·메일 내용을 받지 않는다.

## 3. Response Body

| 필드명 | 타입 | 설명 | 예시 |
| --- | --- | --- | --- |
| status | literal string | 서버 응답 상태 | ok |
| service | string | 서비스 식별자 | nabi-backend |
| stage | literal int | 현재 구현 단계 | 1 |

```json
{"status":"ok","service":"nabi-backend","stage":1}
```

이 응답은 생성 LLM·임베딩·Chroma·Gmail의 준비/연결 성공을 의미하지 않는다.

## 4. 예외 응답

| 상황 | 응답/안내 |
| --- | --- |
| 서버 미실행·포트 불일치 | 브라우저/PowerShell 연결 오류. 서버 터미널 확인 |
| 프런트 프록시 연결 실패 | 상태 화면에 연결 실패. 백엔드 기동·프록시 주소 확인 |
| 내부 오류 | 500 일반 오류, 비밀값을 응답에 넣지 않음 |
| 업로드·채팅 요청 | 이번 단계 미구현. API를 성공한 것처럼 응답하지 않음 |

## 5. 관련 파일

| 역할 | 파일 경로 |
| --- | --- |
| 앱 | backend/app/main.py |
| Router | backend/app/api/routes/health.py |
| Schema | backend/app/api/schemas/health.py |
| 설정 | backend/app/core/config.py |
| 화면/API 호출 | frontend/src/App.tsx, frontend/src/services/api.ts |

## 6. Swagger 확인 방법 — 안내만 작성

http://127.0.0.1:8000/docs 에서 GET /api/health를 선택하고 실행하면 위 응답과 200을 기대한다. 사용자 요청에 따라 서버 기동·Swagger 접속·HTTP 호출을 수행하지 않았다. 현재 실제 결과는 미실행이다.

파일 업로드는 비적용이다. 자세한 수동 기동/확인 절차는 루트 README와 test-results.md를 따른다.

## 추가 API: GET /health/dbcheck

초기 화면이 PostgreSQL·ChromaDB 상태를 자동 조회한다. 200에 전체 status(ok/degraded)·postgresql/chromadb의 status/message를 반환한다. 기본 /api/health는 DB를 호출하지 않는다. 비밀·접속 문자열·실제 예외를 응답하지 않는다. 상세 스키마·오류·시간·확인 방법은 [DB 상태 명세](db-health-api.md) 참조. 실제 API 확인은 미실행이다.
