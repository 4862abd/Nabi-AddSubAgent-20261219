# 나비 — 사내 업무 Multi-Agent 시스템

사내 규정 검색, 한결테크 서식 10종의 대화형 PDF 작성, Gmail 업무를 한 채팅에서 처리한다. 검증 범위는 각 단계 기록을 따른다.

최신 사용자 결정에 따라 챗봇 모델은 `OPEN_CHAT_MODEL`, 규정 임베딩 모델은 `OPENAI_EMBEDDING_MODE`와 OpenAI API 키를 사용한다. PDF에서 추출한 규정 구간과 사용자 질문을 OpenAI 임베딩 API로 전송하고 벡터는 ChromaDB에 저장한다. 서식 선택과 필수값 답변은 외부 모델을 호출하지 않는다.

## 개발 순서

1. 공통 개발 환경·서버 및 서비스 연결 준비
2. 기본 웹 채팅 메시지 송수신
3. 사내규칙 RAG Agent — 규정 검색·근거 답변
4. 보고서 작성 Agent — 양식 자동 작성·PDF 다운로드
5. Gmail MCP Agent — 검색 목록·선택 본문 조회·확인 후 송신
6. LangGraph Router — 업무별 Agent 자동 선택
7. Multi-Agent 통합 — 복합 업무·통합·제한 재계획
8. 예외 처리·안정화 — 오류·취소·중복 방지
9. 최종 테스트·시연 — 전체 MVP 검증

모든 단계는 요청받은 범위만 진행한다. 생성 LLM은 오케스트레이션에서만 사용하고 업무 Agent와 Integration은 생성 LLM 없이 처리한다. 규정 PDF 구간과 검색 질문은 사용자가 허용한 범위에서 임베딩을 위해 OpenAI API로 전송되며, 벡터는 ChromaDB에 저장한다. Gmail은 계정 준비 후 별도 Google 연결이 필요하다.

## 현재 구조

| 경로 | 역할 |
| --- | --- |
| backend/app/main.py | FastAPI 앱·CORS·라우터 연결 |
| backend/app/reporting/templates.py | 한결테크 원본 10종과 서식별 질문 대상 |
| backend/app/agents/report.py | 필수값 검증과 질문, 답변 치환 |
| backend/app/reporting/pdf.py | 원본 HTML을 Chromium으로 인쇄 |
| backend/app/services/reports.py | 서식 목록 및 세션별 PDF 관리 |
| frontend/src/components/ReportPanel.tsx | 채팅창의 양식 선택과 작성 취소 |
| backend/app/core/config.py | 루트 .env 읽기, OpenAI 키 비밀 필드·Chroma 경로 설정 |
| backend/app/db/postgres.py | 기존 PostgreSQL의 설정 검사·명시 호출 시 연결·종료, 자동 접속/쿼리 없음 |
| backend/app/api/routes/health.py | GET /api/health |
| backend/app/api/schemas/health.py | 상태 응답 스키마 |
| backend/app/services/database_health.py | PostgreSQL·ChromaDB 독립 상태 확인 |
| frontend/src/App.tsx | 1단계 개발 환경 화면·사용자 클릭에 의한 상태 확인 |
| frontend/src/services/api.ts | /api/health 호출·5초 대기 제한·응답 형식 검사 |
| frontend/vite.config.ts | 127.0.0.1:5173·/api 개발 프록시 |
| data/chroma, data/reports, data/logs | 후속 단계 로컬 자료 보관 위치. 아직 DB 생성/파일 로그 저장 없음 |
| docs | 요구사항·기능표·MVP·API·구현/검증 기록 |

Agent·Router·RAG·보고서·메일·테스트용 기존 빈 파일은 해당 단계에서 구현한다. 현재 상태 API는 의존 서비스의 실연결 성공을 보고하지 않는다.

## 설치

확인된 설치 도구는 Python 3.13.5, Node.js 26.13.0, npm 11.20.0이다. 이는 현재 PC의 관측값이며 강사 공통 환경이나 실행 통과 버전을 뜻하지 않는다. 현재 PC에서는 의존성 설치 결과를 구현 기록에서 확인하고, 다른 환경/재설치 때 아래 명령을 사용한다.

**프로젝트 루트의 PowerShell**에서 실행한다. 가상환경 활성화나 실행 정책 변경은 필요하지 않다.

```powershell
python -m venv backend/.venv
.\backend\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\backend\.venv\Scripts\python.exe -m playwright install chromium
npm.cmd --prefix frontend install --no-audit --no-fund
```

정확한 SDK 버전은 요구사항 목록에서 아직 고정하지 않았다. npm 설치가 생성한 package-lock.json은 해당 설치에서 해결된 버전을 기록한다. 다른 환경에서는 `npm.cmd --prefix frontend ci`로 그 목록을 사용한다. 설치 완료와 애플리케이션 실행 통과는 구분한다.

## 환경 변수

기본 포트/주소의 상태 서버는 .env 없이도 동작하도록 작성했다. 키·경로를 등록할 루트 .env를 공개 예시에서 생성했다. 실제 키는 아직 입력하지 않았다. 기존 .env가 있으면 덮어쓰지 않는다. 다른 환경에서는 .env.example을 같은 폴더의 .env로 복사해 사용한다.

| 위치·이름 | 용도 |
| --- | --- |
| 루트 NABI_APP_NAME | FastAPI 문서 제목 |
| 루트 NABI_ALLOWED_ORIGINS | JSON 문자열 목록 형태의 개발 화면 CORS 허용 주소 |
| 루트 CHROMA_DB_PATH | Chroma 저장 경로. 예: ./data/chroma 또는 D:/nabi-data/chroma. 상대 경로는 프로젝트 루트 기준 |
| 루트 OPENAI_API_KEY | 백엔드 전용 API 키. 실제 값은 루트 .env에만 등록, 프런트엔드/응답/로그 제외 |
| 루트 OPEN_CHAT_MODEL | 챗봇에서 사용할 모델명 |
| 루트 OPENAI_EMBEDDING_MODE | OpenAI 임베딩 API에 전달할 임베딩 모델 식별자 |
| 루트 RAG_CHUNK_SIZE | 규정 PDF 한 구간의 최대 문자 수. 기본 120자, 1 이상의 정수. 다음 업로드부터 적용되며 기존 PDF는 다시 업로드해야 함 |
| frontend의 NABI_BACKEND_PROXY_TARGET | Vite /api 프록시의 백엔드 주소, 기본 http://127.0.0.1:8000 |

VITE_ 접두사 변수에는 비밀을 넣지 않는다. 실제 .env·키·OAuth 인증 정보는 Git/문서/채팅에 넣지 않는다. .gitignore에 가상환경·node_modules·생성 자료·비밀 설정을 제외했다.

Chroma 경로는 루트 .env의 `CHROMA_DB_PATH`에 등록한다. 기존 `NABI_CHROMA_DIR` 이름도 읽으며 둘 다 있으면 `CHROMA_DB_PATH`가 우선한다. 빈 경로는 허용하지 않는다. 경로를 저장하는 것과 실제 Chroma 클라이언트 연결·인덱스 생성은 별개이며, 현재는 설정만 준비했다. .env를 바꾼 뒤 백엔드를 다시 시작하면 설정을 다시 읽는다.

루트 `.env`에 OpenAI 키와 `OPEN_CHAT_MODEL`, `OPENAI_EMBEDDING_MODE`, Chroma 경로를 지정한다. PDF 텍스트 구간과 질문은 임베딩 생성을 위해 OpenAI에 전송된다. 키를 채팅·스크린샷·frontend/.env·VITE_ 변수에 입력하지 않는다.

## PostgreSQL 연결 환경

기존 PostgreSQL 서버에 연결할 환경과 `psycopg` 드라이버를 추가했다. 새 PostgreSQL 서버·DB·사용자·테이블은 생성하지 않는다. 저장 대상과 스키마는 사용자 요청에 따라 추후 결정한다. 규정 벡터 검색용 ChromaDB와는 별개다.

루트 .env에 아래 항목을 마련했다. 주소·DB명·사용자·비밀번호·SSL 모드는 실제 서버 값으로 직접 입력한다. 아래 빈 항목은 의도적으로 미정이며 비밀번호를 채팅으로 보내지 않는다.

```env
PGHOST=
PGPORT=5432
PGDATABASE=
PGUSER=
PGPASSWORD=
PGSSLMODE=
PGSSLROOTCERT=
PGCONNECT_TIMEOUT=60
```

- `PGPORT`: 기본 5432이며 기존 서버의 실제 포트가 다르면 변경한다.
- `PGSSLMODE`: 서버 요구에 맞게 `disable`, `allow`, `prefer`, `require`, `verify-ca`, `verify-full` 중 지정한다. 자동 선택하지 않으며 실제 연결 전에 필수다.
- `PGSSLROOTCERT`: 서버가 CA 인증서를 요구하면 절대 경로를 지정한다. 그 외에는 빈 값으로 둔다.
- `PGPASSWORD`: 비밀번호 인증이면 등록한다. 공백이나 `#`가 포함되면 .env 문법에 맞게 따옴표로 감싼다. 비밀번호를 연결 URL에 끼워 넣지 않고 드라이버 인자로 전달한다.
- `PGCONNECT_TIMEOUT`: 연결 수립 대기 시간(초)이며 쿼리 실행 제한 시간이 아니다.

설정 변경 후 백엔드를 다시 시작한다. 서버 시작과 `/api/health`는 PostgreSQL에 자동 접속하지 않는다. 초기 화면은 `GET /health/dbcheck`를 호출해 PostgreSQL SELECT 1과 기존 Chroma 메타정보 접근을 확인한다. 사용 후 연결을 닫고 업무 데이터·테이블 생성·자동 커밋을 하지 않는다. 연결 풀은 아직 추가하지 않았다.

비밀번호는 `SecretStr`로 관리하고 설정 출력/직렬화에서 제외한다. DB 전용 설정을 지연 검증하므로 잘못된 PGSSLMODE가 웹 서버 시작을 막지 않도록 수정했다. 잘못된 값은 DB 카드에 ‘설정 오류’로 표시하며 실제 SSL 모드는 사용자 서버에 맞게 지정해야 한다. 실제 .env 값은 변경하지 않았다. **서버/DB/API/화면 테스트는 실행하지 않았다.** [연결 안내](docs/postgresql-setup.md), [DB 상태 명세](docs/db-health-api.md) 참조.

## 서버 기동 — 사용자가 실행

두 개의 PowerShell 터미널을 프로젝트 루트에서 연다.

**터미널 A — 백엔드**

```powershell
.\backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload --no-access-log
```

**터미널 B — 프런트엔드**

```powershell
npm.cmd --prefix frontend run dev -- --host 127.0.0.1
```

기본 주소는 백엔드 http://127.0.0.1:8000, 프런트엔드 http://127.0.0.1:5173이다. 포트가 사용 중이면 자동으로 다른 포트로 바꾸지 않고 오류로 알리도록 Vite strictPort를 적용했다. 종료는 각 터미널에서 Ctrl+C를 누른다.

## 휴가 추천

한국 시간 기준 내일부터 90일 동안 연차 1~5일로 쉴 수 있는 기간을 비교한다. 한국 공휴일·대체공휴일은 `holidays`로 계산한다. 임시공휴일이 추가되면 라이브러리 업데이트가 필요할 수 있다.

Google Cloud에서 Calendar API를 켜고 나비에 등록한 Gmail과 같은 데스크톱 OAuth 앱을 사용할 경우, 프로젝트 루트에서 다음 명령으로 달력 읽기 권한을 한 번 등록한다.

```powershell
.\backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
Push-Location backend
.\.venv\Scripts\python.exe -m app.integrations.google_calendar
Pop-Location
```

브라우저에서 개인 달력 계정을 선택하고 읽기 권한을 허용한다. Gmail 등록이 없거나 다른 앱을 쓰려면 등록 명령 끝에 `--client-json 'C:\경로\client_secret.json'`을 추가한다. 등록 파일은 저장소 밖에 둔다. Google Cloud 설정만으로는 기존 Gmail 토큰에 달력 권한이 추가되지 않는다.

채팅의 **휴가 추천**을 누르거나 ‘휴가 추천해줘’라고 입력한다. 최대 5개의 추천 버튼에서 신규 연차와 총 휴식 일수를 비교한다. Google 기본 달력의 제목에 ‘휴가’, ‘반차’, ‘반반차’가 있는 일정을 반영한다. 연휴에 이어지는 기존 휴가는 버튼에 표시하고, 오전·오후가 불명확한 반차와 반반차는 날짜별로 추가·변경 방법을 제안한다. 목록에 원하는 날이 없으면 **직접 날짜 선택**에서 달력으로 날짜를 고른다. 이어서 사용할 연차 일수를 선택한다. ‘네’로 확인하면 신청서의 시작일·종료일·사용단위·사용일수가 자동으로 채워진다. [연동 구조와 확인 방법](docs/leave-recommendation.md)

## 보고서 작성

채팅 입력창 위 **보고서 양식 선택**에서 하나를 고르면 바로 질문이 시작된다. 예를 들어 **연차휴가 신청서**를 고른 뒤 김나비 → 개발팀 → A001 → G2 → 연차(1일) → 2026-12-14 → 2026-12-15 → 2 순서로 답하면 PDF를 확인할 수 있다. 다른 서식을 선택하면 작성 중인 답변은 초기화된다. 규정 검색용 PDF만 별도로 업로드한다.

[서식별 질문 기준, 실행 테스트 및 문제 해결](docs/stage4-report-agent.md)

## 서버와 DB 확인 방법

1. 터미널 A에 Uvicorn 실행 주소와 앱 시작 완료 안내가 나타나고 즉시 종료되지 않는지 본다.
2. 별도 PowerShell에서 다음 요청을 보낸다.

```powershell
Invoke-RestMethod -Uri http://127.0.0.1:8000/api/health | ConvertTo-Json
```

예상 응답은 다음과 같다. **현재 실제 관측 응답이 아니다.**

```json
{
  "status": "ok",
  "service": "nabi-backend",
  "stage": 1
}
```

3. 백엔드와 Vite를 재시작하고 http://127.0.0.1:5173 을 연다. PostgreSQL·ChromaDB 카드가 자동 조회되며 ‘DB 상태 새로고침’으로 다시 확인한다. 연결됨·설정 필요·설정 오류·미초기화·연결 실패를 구분한다.
4. ‘서버 상태 확인’을 누른다. 백엔드가 실행 중이면 ‘연결됨’, ‘nabi-backend 서버가 정상 응답했습니다.’를 기대한다. 버튼을 누르기 전에는 ‘확인 전’이 정상이다.
5. OpenAI는 키 등록 설정만 준비한 상태이고 Gmail도 ‘준비 대기’로 유지된다. 서버 상태가 정상이더라도 실제 API 연결이 끝난 것은 아니다.

API 명세는 [stage1-api.md](docs/stage1-api.md), 수동 확인 계획/미실행 기록은 [test-results.md](docs/test-results.md) 참조. Swagger 문서는 http://127.0.0.1:8000/docs 에서 확인할 수 있다.

DB 상태 API는 http://127.0.0.1:8000/health/dbcheck 이다. DB 일부가 준비되지 않아도 200과 전체 degraded·개별 결과를 반환한다. 비밀번호·접속 문자열·실제 예외는 반환하지 않는다. Chroma 저장소가 아직 없으면 ‘미초기화’로 표시하며 이 조회에서 새 DB를 만들지 않는다.

## 실패 시 확인

| 증상 | 확인/조치 |
| --- | --- |
| Python 모듈을 찾지 못함 | 프로젝트 루트와 backend/.venv Python 사용 여부, 의존성 설치 결과 확인 |
| uvicorn 실행 즉시 설정 오류 | 루트 .env의 NABI_ALLOWED_ORIGINS가 JSON 문자열 목록인지 확인. 실제 비밀값은 공유하지 않음 |
| PostgreSQL 카드의 설정 오류 | PGSSLMODE를 disable/allow/prefer/require/verify-ca/verify-full 중 서버에 맞는 값으로 지정. 공백·대소문자는 정규화됨 |
| DB API가 프런트에서만 실패 | /health 프록시가 추가되어 Vite 재시작이 필요. 백엔드 주소도 확인 |
| 포트 사용 중 | 해당 포트를 쓰는 앱 확인 후 포트를 조정. 백엔드 변경 시 프런트 프록시 주소도 일치시킴 |
| 프런트 연결 실패·프록시 오류 | 터미널 A의 백엔드 실행 상태·8000 포트, frontend/.env 프록시 주소, 터미널 B 오류 확인 |
| 화면에서 상태 확인 중 실패 | API 주소를 PowerShell로 확인하고 두 터미널의 비밀정보를 가린 관련 오류만 공유 |
| / 에서 백엔드 404 | 백엔드는 /api/health와 /docs를 사용. 화면은 5173 포트에서 확인 |

실제 실행 로그·스크린샷·테스트 통과 결과는 아직 없다. 다음 단계는 별도 요청 시 기본 웹 채팅 송수신 구현이다.

구현 참고: [FastAPI 설정](https://fastapi.tiangolo.com/advanced/settings/), [FastAPI CORS](https://fastapi.tiangolo.com/tutorial/cors/), [Vite 시작 안내](https://vite.dev/guide/). 이 문서의 실행 예시는 현재 프로젝트 파일에 맞춰 작성했다.

키·설정 참고: [OpenAI 키 보관 안내](https://help.openai.com/en/articles/5112595-best-practices-for-api-key-safety), [Pydantic Settings](https://pydantic.dev/docs/validation/latest/concepts/pydantic_settings/). 키 등록은 실제 API 호출/인증 확인과 구분한다.
=======
README
>>>>>>> 6bbb299bb3f1adceed0445ac6af0b59396d256fa
