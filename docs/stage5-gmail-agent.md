# 5단계 Gmail MCP Agent

## 흐름과 책임

화면 → FastAPI 고정 배정 → Gmail Agent의 세션 상태 확인 → 로컬 MCP 서버 → Google Gmail API → 화면. 검색 결과 소속과 승인된 초안 버전은 서버 상태에서 확인한다. 발송용 PDF는 4단계가 이미 만든 산출물 ID를 넘겨받는다.

세션마다 현재 검색과 현재 초안을 보관한다. 수정은 새 버전과 새 승인을 요구하고 취소는 해당 초안을 닫는다. 승인 요청을 처리할 때 외부 호출 전에 상태를 `sending`으로 바꾼다. 동일 버전의 반복 요청은 현재 상태나 기존 결과를 반환한다. 읽기·검색의 MCP 호출 한도는 60초, 발송은 30초다. 발송 호출 이후 결과를 확인할 수 없으면 `unknown`으로 기록한다. 발송 자동 재시도는 0회다.

Gmail 검색창 문법으로 검색 결과를 최대 10개 가져온다. 선택한 메일의 일반 텍스트 본문을 우선 표시하고 HTML만 있으면 보이는 텍스트를 추출한다. Gmail Agent는 검색, 선택 본문 조회, 승인된 1인 수신 발송 도구를 호출한다. OAuth에서 승인한 Gmail 계정과 현재 검색·초안의 계정이 일치해야 한다. 첨부 파일은 같은 세션에서 만든 PDF 1개, 최대 10MB이며 승인 시 SHA-256으로 동일 파일인지 다시 확인한다.

## API

`/api/gmail` 하위의 API는 JSON을 사용한다. 주요 동작은 POST이며 등록 상태 확인은 `GET /api/gmail/status`다. `session_id`는 화면이 생성한 UUID다.

| 경로 | 요청 | 성공 응답 |
| --- | --- | --- |
| `/search` | `session_id`, `query` | 200 · `search_id`, `items` |
| `/read` | `session_id`, `search_id`, `message_id` | 200 · 선택 메일의 메타데이터, `body` |
| `/drafts` | `session_id`, `to`, `subject`, `body`, 선택 `artifact_id`; 수정 시 `draft_id`, `version` | 200 · `draft_id`, `version`, `sender`, `to`, `subject`, `body`, `attachment` |
| `/decision` | `session_id`, `draft_id`, `version`, `decision` (`send` 또는 `cancel`) | 200 · `status`, `message`, `message_id` (성공 시) |

잘못된 입력은 422, 현재 세션에서 찾을 수 없는 검색 결과·PDF는 404, 만료된 초안 버전이나 충돌은 409, MCP 검색·조회 실패는 502, OAuth 등록 정보가 없거나 유효하게 읽을 수 없으면 503을 반환한다. 발송은 `sending`, `sent`, `cancelled`, `failed`, `unknown`을 구분한다. Swagger에서 `search`를 먼저 실행한 경우 응답의 `search_id`와 목록의 `message_id`를 `read`에 쓴다.

## 실행

Google Cloud 프로젝트에서 Gmail API를 켜고 OAuth 동의 화면과 **데스크톱 앱** 유형의 OAuth 클라이언트를 만든다. 개인 Gmail 계정으로 외부용 테스트 상태에서 진행한다면 그 계정을 테스트 사용자에 추가한다. 아래의 경로와 이메일은 로컬 환경에 맞춰 입력한다. 인증은 브라우저에서 진행한다. 앱은 `gmail.readonly`와 `gmail.send` 권한으로 승인받은 계정 하나를 사용한다. [Google Gmail Python 설정](https://developers.google.com/workspace/gmail/api/quickstart/python) · [Gmail OAuth 권한](https://developers.google.com/workspace/gmail/api/auth/scopes)

저장소 루트에서 의존성을 설치하고 OAuth를 등록한다. 다운로드한 클라이언트 JSON은 저장소 밖에 둔다. 인증 정보는 Windows에서 `%LOCALAPPDATA%\NabiChatbot\gmail-oauth.json`에 저장되며, 백엔드와 등록 명령은 같은 Windows 사용자로 실행한다.

```powershell
.\backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
Push-Location backend
.\.venv\Scripts\python.exe -m app.integrations.oauth --client-json 'C:\경로\client_secret.json' --account '본인주소@gmail.com'
Pop-Location
.\backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload --no-access-log
```

다른 PowerShell 창에서 프런트엔드를 실행한다.

```powershell
npm.cmd --prefix frontend install
npm.cmd --prefix frontend run dev
```

Vite가 표시한 주소에서 Gmail 패널을 연다. 백엔드가 작업마다 로컬 Gmail MCP 프로세스를 자동 실행한다. 화면의 “Google OAuth 등록됨”은 인증 파일의 존재를 뜻한다. 계정과 권한은 실제 Gmail 호출 시 확인한다. SDK는 v1 API와 호환되는 범위로 제한한다. [MCP Python SDK v1](https://github.com/modelcontextprotocol/python-sdk/tree/v1.x)

## 수동 확인 항목

| 항목 | 확인 입력과 기대 결과 | 실제 결과 |
| --- | --- | --- |
| T-07·T-24 | 본인 Gmail에 실제로 있는 제목으로 검색한 뒤 목록에서 메일을 선택한다. 원문의 제목·발신자·본문 텍스트를 대조한다. 없는 검색어는 빈 목록을 표시한다. 다른 검색이나 세션의 ID는 404다. | 미실행 |
| T-08 | 본인 Gmail 주소와 확인용 제목·본문을 입력한다. 같은 화면에서 4단계 PDF를 만든 경우 첨부를 선택한다. 초안의 발신자·수신자·제목·본문·첨부 정보가 입력과 일치한다. | 미실행 |
| T-09·T-14 | 초안 수정 후 다시 확인한다. 이전 버전은 409다. 먼저 취소해 보낸편지함에 새 메일이 없는지 확인한다. 별도 초안을 승인하면 Gmail ID가 표시되며 보낸편지함에서 1건과 첨부를 확인할 수 있다. 결과가 불확실하면 보낸편지함부터 확인한다. | 미실행 |
| T-15·T-22 | 등록하지 않은 상태에서 작업이 차단되고, 등록 후 지정한 Google 계정의 데이터만 조회되는지 확인한다. | 미실행 |

단계 판정은 확인 필요다. 코드 구현을 반영했고 서버·브라우저·OAuth 연동·실제 발송은 사용자 요청에 따라 미실행했다. 세션 상태는 단일 백엔드 프로세스 메모리에 있으며 재시작하면 초기화된다. 여러 워커를 띄우면 현재 단계에서 초안 승인 상태를 공유할 수 없으므로 실행 예시의 단일 워커를 사용한다.

R-07·R-08·R-09·R-14·R-15 → F-15~F-19·F-26·F-31·F-32 → M-05·M-06 → S-05 → T-07~T-09·T-14·T-15·T-22·T-24.
