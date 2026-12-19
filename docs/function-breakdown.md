# 나비 — 사내 업무 Multi-Agent 시스템 기능 분해표

## 1. 프로젝트 정보

| 항목 | 내용 |
| --- | --- |
| 프로젝트명 | 나비 |
| 기준 문서 | [requirements.md](requirements.md)의 R-01~R-17, T-01~T-16 및 이번 사용자 지시·추가 답변 |
| 작성일 | 2026-12-13 |
| 목적 | 규정 확인·보고서 PDF 작성·사용자 확인 후 Gmail 송신을 구현 가능한 기능으로 분해 |
| 대상·환경 | 지정 테스트 사용자 1명, 개인 Gmail 계정 1개, 로컬 PC |
| 작업 범위 | 기능·데이터·책임·실패·검증 계약을 문서화. 코드·설치·모델 호출·계정 연결·실제 발송은 수행하지 않음 |
| 문서 상태 | **확인 필요** — OpenAI 키·Chroma 경로 등록 반영. Router만 OpenAI API·로컬 임베딩·업무/Integration LLM 미사용. 모델·전송 범위·실제 Gmail 계약은 미정 |

### 기준과 최신 결정

원본 요구사항은 수정하지 않는다. 이 문서에서 최신 사용자 지시를 우선 반영하며, 후속 요구사항 갱신 시 아래 차이를 반영해야 한다. U-ID는 이번 대화의 추가 제약을 추적하는 보조 ID로, 원본 R-ID를 대체하지 않는다.

| 추적 | 최신 결정 | 원본 대비 반영 |
| --- | --- | --- |
| U-01 | React + Vite Chat UI, FastAPI + Uvicorn | Q-09의 화면·서버 구성 확정. 로컬 개발·실습 범위 유지 |
| U-02 | LangGraph Router, Shared State 경유 연결 | Agent 간 직접 호출 금지. MVP는 기존대로 순차 실행 |
| U-03 | Router만 OpenAI API, 로컬 임베딩, ChromaDB | 최신 사용자 재확정. OPENAI_API_KEY·OPENAI_MODEL·CHROMA_DB_PATH를 루트 .env에 등록. 모델/업무 자료 전송 범위 미정, 실호출 없음 |
| U-04 | 사내규칙 RAG Agent, 보고서 작성 Agent, Gmail MCP Agent | 기존 Policy/Report/Mail 역할에 대응. Gmail 연결 방식은 MCP로 지정 |
| U-05 | 작업 종료 후 Integration Agent 통합, 부족 시 Router 재구성 | Integration은 누락·불일치 보고, Router는 재계획·실행 담당 |
| U-06 | 사용자 HTML → 추출 → 로컬 임베딩 → ChromaDB 저장/검색 | 기존 로컬 경로 불필요. 실제 원문·정답 사례는 자료 제공 후 확인 |
| U-07 | 종료 버튼·탭 닫기·브라우저 종료 시 세션 종료, 새로고침·일시 단절은 60초 유예 | 유예 내 연결 회복은 같은 세션 유지. 닫기 신호 유실 등 감지 한계는 운영 계약에 명시 |
| U-08 | 자동 재시도 최대 3회, 재계획 최대 3회 | 최초 실행/계획을 제외한 추가 횟수로 구분. 성공·불확실 송신의 재발송 금지 유지 |
| U-09 | Google OAuth·Gmail MCP, 검색 목록/선택 본문 조회·확인 후 송신 | 계정은 사용자 추후 준비. 실제 도구·최소 권한·검색/본문 한도·테스트 대상은 연결 전 확인 |
| 사용자 추가 답변 | 보고서 항목 확정, Router만 OpenAI API·로컬 임베딩, 업무/Integration Agent LLM 미사용, 9단계 개발 순서·메일 검색/본문 조회 포함 확정 | 종전 외부 AI API·송신 전용·Agent별 LLM 추후 선택 결정을 최신 답변으로 대체 |
| 사용자 추가 답변 | 보관·시간·크기·RAG 초기 조정값은 MVP 계획 단계에서 기존 제안대로 확정 | 아래 운영 기준에 반영. 모델·차원은 별도 미정 유지 |

두 보고서·PDF·Chat UI 초안·명시 발송 선택·세션 운영·근거/담당자 추측 금지를 유지한다. 최신 메일 범위는 검색 목록·선택 본문 조회·승인 송신이며 첨부 다운로드·자동 답장·Gmail 초안 저장은 제외한다. 생성 LLM은 Router만 내부 실행, 임베딩은 로컬이다. 모델·실행기·버전은 미정이다.

## 2. 기능 분해표

우선순위는 구현 의존성과 핵심 가치에 따른 작업 순서다. ‘높음’은 새 MVP 확정이 아니라 기존 MVP 기능과 이번 구조 제약을 구현하는 데 필요하다는 뜻이다. 상세 필드·실패·검증은 뒤의 계약을 따른다.

| F-ID | 대분류 | 세부 기능 | 입력 | 처리 | 출력 | 구현 우선순위 | 관련 Agent/API |
| --- | --- | --- | --- | --- | --- | --- | --- |
| F-01 | 화면 | 요청·추가 답변 입력 | 사용자 텍스트·세션/작업 식별자 | 개별·복합 요청과 질문 응답을 제출 | 요청 이벤트 | 높음 | React Chat UI |
| F-02 | API/상태 | 요청 검증·세션/작업 초기화 | 요청 이벤트 | 빈 입력·종료 세션·식별자 불일치 검사, 현재 세션 작업 생성 | 초기 Shared State 또는 입력 오류 | 높음 | FastAPI / Session 서비스 |
| F-03 | AI 판단 | 의도 분석·작업 계획 | 요청·State | OpenAI LLM으로 업무·의존성·담당 역할 계획 | 계획 후보 | 높음 | Router / OpenAI LLM |
| F-04 | 제어 | 계획 검증·다음 작업 배정 | 계획·상태·검증 결과 | 허용 역할·의존성·버전·발송 조건 검사 후 한 작업 배정 | 실행할 Task 또는 대기/종료 결정 | 높음 | Router / LangGraph |
| F-05 | 상태 | Agent 결과 반영·소유권 검사 | Task 결과 패치 | 세션·작업·버전·필드 소유권 검증, 이력 보존 | 갱신 State | 높음 | Shared State 적용 계층 |
| F-06 | 제어/API | 추가 질문·응답 후 재개 | 누락 목록·사용자 응답 | 질문을 작업과 연결, 유효 응답 반영, 안전한 미완료 지점 재개 | 대기 또는 갱신 입력 | 높음 | Router / FastAPI / Chat UI |
| F-07 | 데이터 준비 | 제공된 HTML 규정의 텍스트/출처 추출 | F-30이 검증한 HTML 데이터·문서 식별 정보 | 표시 본문·제목·조항·구간 추출, 스크립트 실행 없이 청크화 | 출처 있는 Chunk 목록 | 높음 | RAG 자료 준비 모듈 |
| F-08 | 데이터 준비 | 로컬 임베딩·Chroma 인덱스 생성 | Chunk·로컬 모델 설정 | 로컬 인코딩 후 문서/모델/차원 버전과 저장 | IndexInfo·준비 상태 | 높음 | 로컬 임베딩 / ChromaDB |
| F-09 | RAG | 질의 임베딩·근거 검색 | 규정 질문·인덱스 | 질의 임베딩 후 관련 청크 조회, 출처 유지 | 검색 근거 후보 | 높음 | 사내규칙 RAG Agent |
| F-10 | RAG | 근거 발췌·담당자 추출·충돌 표시 | 질문·검색 근거 | 생성 LLM 없이 근거 구간·필드 추출, 정의된 검사 기준으로 부족/상충 표시 | PolicyResult | 높음 | 사내규칙 RAG Agent |
| F-11 | 보고서 | 보고서 종류 선택 | 요청·선택 응답 | 일반 업무/연차신청 두 양식 중 선택, 모호하면 질문 | 양식 ID | 높음 | 보고서 작성 Agent |
| F-12 | 보고서 | 필수 항목 수집·검증 | 양식 계약·사용자 값·필요 근거 | 필수값·형식·규정 의존 조건 검사 | 검증된 값 또는 누락 항목 | 높음 | 보고서 작성 Agent |
| F-13 | 보고서 | 양식 채우기·필수값/근거 검사 | 검증 값·필요한 PolicyResult | 생성 LLM 없이 확정 양식에 값과 근거 반영 | ReportContent | 높음 | 보고서 작성 Agent |
| F-14 | 파일 | 한글 PDF 생성·확인 | ReportContent | PDF 렌더링·열기/내용 확인, 산출물 등록 | PDF Artifact | 높음 | 보고서 Agent의 PDF 모듈 |
| F-15 | 메일 | 송신 초안 구성·검증 | 사용자 값·목적·필요 파일 | 생성 LLM 없이 송신 양식 채우기, 주소/첨부 검증·버전 생성 | MailDraft | 높음 | Gmail MCP Agent |
| F-16 | 화면/승인 | 초안 표시·발송/취소/수정 입력 | MailDraft·사용자 선택 | 현재 초안과 첨부를 표시하고 선택 제출 | DecisionInput | 높음 | React Chat UI / FastAPI |
| F-17 | 송신 통제 | 승인 버전·중복 실행 검증 | DecisionInput·현재 초안·외부 작업 이력 | 서버에서 내용 버전 일치·명시 승인·중복 여부 확인 | 승인 기록 또는 송신 차단 | 높음 | Router / 송신 가드 |
| F-18 | MCP | OAuth 연결 상태 확인·Gmail 송신 | 검증된 승인·초안·연결 상태 | 송신 전 가드 재검사, 송신 허용 도구만 실행 | 송신 도구 응답 | 높음 | Gmail MCP Agent / OAuth |
| F-19 | 외부 작업 | 송신 결과 분류·중복 방지 기록 | 송신 응답·작업 ID | 성공/실패/불확실 구분, 성공 시 외부 ID 보존 | MailSearchInput / MailSearchResult | 입력={query_text:string 필수, filters:object?}. 지원 조건 키·한도는 실제 스키마 후 확정. 결과={task_id:string, search_id:string, items:MailSummary[], status:enum(found/empty/failed), error_code:string?}; MailSummary={message_id:string 필수, subject:string?, from:string?, received_at:string?, snippet:string?}, 실제 응답에 없는 표시값은 생성하지 않음 |
| MailReadResult | task_id:string, search_id:string, message_id:string, body:string?, status:enum(ready/failed), error_code:string? — ? 외 필수. ready면 body 필수. 현재 검색 목록에서 선택한 같은 계정의 ID만 허용, 본문을 생성 LLM으로 요약/재작성하지 않음 |
| SendAction | 높음 | Gmail MCP Agent / State |
| F-20 | 제어 | 실패 분류·제한 재시도·후행 중단 | 오류·시도/시간 상태 | 일시 오류만 한도 내 재시도, 의존 작업 차단 | 재시도/질문/종료 결정 | 높음 | Router / LangGraph |
| F-21 | 통합 | 결과 조합·누락/형식 검사 | 종료된 작업 결과·파일·오류 | 생성 LLM 없이 계약/참조 검사, 완료/부분 완료 조합 | IntegrationResult | 높음 | Integration Agent |
| F-22 | 제어 | 부족 결과에 대한 작업 재구성 | IntegrationResult.issues·기존 상태 | 부족 원인에 맞는 소유 Agent 작업만 재계획 | 새 계획 버전 또는 종료 결정 | 높음 | Router |
| F-23 | 화면 | 진행·질문·최종 결과 표시 | 사용자용 상태·IntegrationResult | 근거·보고서 링크·송신 상태·미완료 사유 표시 | Chat UI 결과 | 높음 | React / FastAPI |
| F-24 | API/파일 | 생성 PDF 제공 | 세션·Artifact ID | 현재 세션 소유 파일·종류·존재 검사 | PDF 다운로드 또는 오류 | 높음 | FastAPI / 파일 서비스 |
| F-25 | 공통 | OpenAI 비밀 설정·호출 역할·전송 경계 | API 키/모델·허용 자료·로컬 임베딩·Chroma 경로 | 키 비노출·Router만 생성 LLM·합의 자료만 전송·설정/연결 오류 분류 | 결과 또는 차단 사유 | 높음 | AI 설정/어댑터 |
| F-26 | 공통 | Gmail 계정·도구·권한 제한 | 실제 MCP 도구·OAuth 계정/권한 | 확정 검색/본문/송신 도구만 노출, 초안저장·첨부다운로드·자동답장 등 배제 | 허용 도구·연결 상태 | 높음 | MCP 어댑터 |
| F-27 | 진단 | 민감 내용 없는 실행 이력 | 작업 상태 전이·오류 코드·사용량 | ID·시각·횟수·상태 기록, 비밀/본문 제외 | 검증용 이력 | 중간 | 공통 진단 모듈 |
| F-28 | 세션 | 종료·후속 실행 차단·자료 정리 | 종료 버튼/접속 종료 감지·세션 | 종료 표시, 신규 작업/발송 차단, 보관 정책 적용 | 종료 상태·정리 결과 | 높음 | React / FastAPI / Session 서비스 |
| F-29 | 검증/문서 | 고정 사례 검증·실행 안내 정리 | 합의한 계약·고정 사례·실제 구현 | T-ID별 기능/AI 품질/오류 검증, 실제 결과와 실행 방법 기록 | 테스트 기록·README | 중간 | 테스트 / Documentation |
| F-30 | 화면/API | 사용자 HTML 제공·접수·문서 식별 | 사용자 선택 HTML·현재 세션 | 파일/크기/본문 유효성 검사, 세션별 document_id·버전 부여, 인덱싱 요청 연결 | DocumentSource·준비/실패 상태 | 높음 | React 파일 입력 / FastAPI / RAG 자료 준비 모듈 |
| F-31 | 메일 | 메일 검색·결과 목록 | 사용자 검색어/지원 조건·지정 계정 | 생성 LLM 없이 실제 MCP 검색 결과를 검증해 목록 저장/표시 | MailSearchResult | 높음 | Gmail MCP Agent |
| F-32 | 메일 | 선택한 메일 본문 조회 | 현재 검색 결과의 message_id·세션/작업 | 지정 계정·결과 소속 검사 후 본문 조회, 원문 표시 | MailReadResult | 높음 | Gmail MCP Agent |
| F-33 | DB 연결 | 기존 PostgreSQL 연결 환경 | PG 주소/DB/계정/SSL 설정 | 필수값 검사·비밀 보호, 명시 호출할 때만 연결·사용 후 종료 | 연결 객체 또는 비밀 없는 오류 | 높음 | backend/app/core/config.py / db/postgres.py |
| F-34 | DB 상태/화면 | 초기 DB 상태 조회·새로고침 | GET /health/dbcheck·서버 DB 설정 | PG SELECT 1·기존 Chroma 메타정보 접근·DB별 설정/실패 격리 | DB 상태 JSON·초기 화면 카드 | 높음 | health.py / database_health.py / App.tsx |

최신 답변에 따라 F-30과 F-07~F-08은 프로그램에서 사용자가 제공한 규정 자료를 접수·인덱싱하는 기능이다. Chat UI의 HTML 파일 입력을 구현 후보로 제안하며, 로컬 기존 경로나 별도 관리자 화면·사내 저장소 자동 연동은 요구하지 않는다. F-29는 향후 구현 단계 작업이며 이번에는 검증 계획만 작성한다.

## 3. API 기능 목록

아래 URL·동사·필드는 **구현 계약 후보**다. 프레임워크 설정이나 실제 엔드포인트는 생성하지 않았다. 에이전트별 공개 API 대신 하나의 업무 진입점에서 Router를 통한다. UI가 노드 이름·도구명·임의 State 패치를 제출할 수 없도록 한다.

| 기능 | Endpoint 후보 | 설명 | 우선순위 |
| --- | --- | --- | --- |
| 세션 시작 | POST /api/sessions | session_id 발급, 세션별 초기 상태 생성. 로그인 기능과 별개 | 높음 |
| HTML 제공 | POST /api/sessions/{session_id}/documents | HTML multipart → document_id·준비 상태. 로컬 임베딩 후 적재, 외부 AI 호출 없음 | 높음 |
| 업무 요청 | POST /api/sessions/{session_id}/requests | text 필수 → request_id·현재 사용자용 상태. Router 진입 | 높음 |
| 추가 답변 | POST /api/sessions/{session_id}/requests/{request_id}/answers | question_id·answer 필수 → 현재 대기 작업에 반영 | 높음 |
| 초안 선택 | POST /api/sessions/{session_id}/requests/{request_id}/mail-decisions | draft_id·version·send/cancel/revise, 수정 시 변경값 → 서버 가드 검사. 단순 ‘확인’은 send로 추측하지 않음 | 높음 |
| 진행/결과 조회 | GET /api/sessions/{session_id}/requests/{request_id} | 사용자용 진행·질문·초안·결과만 반환. 전체 State/비밀 설정은 반환하지 않음 | 높음 |
| PDF 제공 | GET /api/sessions/{session_id}/artifacts/{artifact_id} | 소유·존재 확인 후 PDF 반환. 임의 로컬 경로 입력 불가 | 높음 |
| 세션 종료 | POST /api/sessions/{session_id}/end | 종료 버튼 처리, 종료 세션의 새 요청·재개·송신 차단 | 높음 |

업무 입력 형식은 JSON 객체, HTML 제공은 multipart 파일, 식별자는 string이다. 입력 오류·종료 세션·기한 지난 초안·권한/연결 문제·외부 실패를 구분해 error_code·사용자용 message·request_id(생성된 경우)를 반환하는 구조를 제안한다. 오류별 HTTP 상태 코드·동기/비동기 응답 방식은 후속 구조 단계에서 구체화한다. 화면 갱신은 단순 상태 조회를 후보로 두며 SSE/WebSocket·토큰 스트리밍을 필수 기능으로 추가하지 않는다.

## 4. AI Agent 기능 목록과 책임 경계

Router의 OpenAI API 판단은 계획 후보이며, LangGraph 제어 계층이 역할·의존성·승인·세션·한도를 검증한다. 생성 LLM은 오케스트레이션만 호출한다. RAG는 로컬 임베딩 검색·근거 발췌/필드 추출, 보고서/메일은 양식 채우기, Integration은 계약 검사·결과 조합을 수행하며 생성 LLM을 사용하지 않는다. 세부 추출/충돌 검사 규칙은 구현 전 확인한다.

| Agent 기능 | 입력 | 처리 | 출력 | 우선순위 |
| --- | --- | --- | --- | --- |
| Router | 요청·State 요약·결과/오류/통합 이슈 | 요청 분해·선행 조건·담당 Agent 선정, 실행 제어, 대기·재개·제한 재계획 | Task 계획·다음 작업·대기/종료 상태 | 높음 |
| 사내규칙 RAG Agent | 배정된 검색 질문·인덱스·범위 허용 설정 | 규정 검색, 문서/조항 근거 답변, 담당자·주소 추출, 근거 부족/상충 보고 | PolicyResult 또는 필요한 질문 | 높음 |
| 보고서 작성 Agent | 배정 Task·양식·사용자 작성값·필요한 PolicyResult | 양식 선택·필수값 확인·보고서 작성/자체 검토·PDF 생성 | ReportResult 또는 누락 필드 | 높음 |
| Gmail MCP Agent | 검색/조회 또는 송신 Task·사용자 값·필요 Artifact·승인 상태 | 생성 LLM 없이 검색 목록·선택 본문 조회, 초안 양식 채우기·승인 송신·응답 분류 | MailSearchResult·MailReadResult·MailDraft·SendAction | 높음 |
| Integration Agent | 이번 계획에서 종료된 모든 작업 결과·오류·요청 | 요청 충족·정합성 검토, 결과 통합, 부족 항목 명세 | IntegrationResult | 높음 |

### 수행하지 않는 책임

| 역할 | 수행하지 않는 일 | 다른 작업이 필요할 때 |
| --- | --- | --- |
| Router | 규정 사실 생성, 보고서 본문/PDF 작성, 메일 본문 작성·MCP 직접 송신, 최종 업무 결과 대신 작성 | 해당 소유 Agent의 Task를 배정 |
| RAG Agent | 보고서 작성, 수신자 추측, 이메일 초안/발송, 다른 Agent 호출 | 부족 근거/담당자 정보를 State 결과로 보고 |
| 보고서 Agent | Chroma 직접 검색·규정 해석 대행, 담당자 추측, 메일 초안/발송, 다른 Agent 호출 | 필요한 규정 질문을 Router에 결과로 전달 |
| Gmail MCP Agent | 규정 검색·보고서/PDF 작성·승인 대행·Gmail 초안 저장·첨부 다운로드·자동 답장·다른 Agent 직접 호출 | 필요한 주소·파일·선택/승인 부족을 Router에 결과로 전달 |
| Integration Agent | 새 근거 검색·규정 답변 대행, 보고서/PDF 재작성, 메일 내용 변경·발송, 다음 Agent 선택·직접 호출 | issues에 부족 결과·관련 task_id·이유를 기록. Router가 담당 역할·순서를 결정 |

Integration은 생성 LLM 없이 기존 결과를 정해진 형식으로 조합하고 필수 결과/형식/참조 누락을 검사한다. 새 사실·규정 해석·원본 파일/메일 수정을 생성하지 않는다. 부족 이슈만 반환하고 재배정·재계획은 Router가 판단한다. 메일 본문도 선택 결과 그대로 표시하며 생성 LLM 요약/재작성 기능을 추가하지 않는다.

## 5. 후순위 기능

| 기능 | 후순위 이유 | 추후 구현 방향 |
| --- | --- | --- |
| 실제 사내 양식·추가 보고서 유형 | 현재 두 임시 양식으로 제한 | 별도 요구사항과 양식 계약 검토 |
| 영구 State·재접속/재시작 복구 | 원본 MVP 제외 | 사용자 재요청 시 저장·복구·외부 작업 계약 설계 |
| 다중 사용자·사내 인증·관리자 화면 | 지정 1명·로컬 실습 범위 | 별도 사용자/자료 권한 설계 |
| 독립 작업 병렬 실행 | 원본 MVP는 순차 실행 | 필요 시 결과 병합·동시성 계약 추가 |
| 클라우드 배포·실제 사내 문서 자동 연동 | 로컬·고정 자료 범위 | 별도 운영 요구 정의 |

검색 목록·선택 본문 조회는 MVP 포함이다. Gmail 초안 저장·첨부 다운로드·자동 답장·무승인 송신·불확실 송신 자동 재발송은 제외한다. DOCX/Markdown 다운로드도 추가하지 않는다. 업무/Integration Agent 생성 LLM과 미승인 자료 전송을 제외한다.

## 6. 추천 구현 순서

사용자가 확정한 개발 순서다. 제품 요청 실행은 여전히 Router/Shared State 중심이며 개발 시점의 고정 역할 배정과 S-06 자동 선택을 구분한다.

| 단계 | 기능 | 연결 F-ID | 확인/시연 |
| --- | --- | --- | --- |
| S-01 | 공통 개발 환경·서버 및 외부 서비스 연결 | F-02·F-25·F-26·F-27·F-33 | 모델·실행기·위치 확인 후 내부 연결 점검. Gmail은 계정 준비 전 모의 연결만, 실제 계정은 추후 |
| S-02 | 기본 웹 채팅 메시지 송수신 | F-01·F-02·F-05·F-06·F-23·F-28 | 메시지 왕복·빈 입력·서버 오류 안내. Agent 간 직접 호출 없이 공통 실행 경로 확인 |
| S-03 | 사내규칙 RAG Agent — 규정 검색·근거 답변 | F-07·F-08·F-09·F-10·F-30 | 제공 문서의 실제 구간·조항 확인, 근거 없음/상충/담당자 없음 안내. 생성 LLM 호출 없음 |
| S-04 | 보고서 작성 Agent — 자동 작성·PDF 다운로드 | F-11·F-12·F-13·F-14·F-24 | 일반 업무/연차신청 각각 필수값·날짜·입력 일치·한글 확인. RAG 결과는 State 참조, 직접 호출 없음 |
| S-05 | Gmail MCP Agent — 메일 검색·확인 후 발송 | F-15·F-16·F-17·F-18·F-19·F-26·F-31·F-32 | Google OAuth 등록 후 실제 Gmail 검색·본문 조회·승인 송신. [MCP 도구와 승인 흐름](stage5-gmail-agent.md) |
| S-06 | LangGraph Router — 업무별 Agent 자동 선택 | F-03·F-04 | OpenAI 기반 업무 계획, 허용 작업 검증, Shared State 기반 LangGraph 실행. 상세: [6~7단계 안내](stage6-7-router-integration.md) |
| S-07 | Multi-Agent 통합 — 복합 업무 자동 처리 | F-04·F-05·F-06·F-21·F-22 | 의존 순차 실행·Integration·최대 3회 재계획·메일 발송 승인. 상세: [6~7단계 안내](stage6-7-router-integration.md) |
| S-08 | 예외 처리·안정화 — 오류·취소·중복 방지 | F-17·F-19·F-20·F-25·F-27·F-28 | 오류 주입·연속 취소·중복/늦은 이벤트·unknown 송신·종료 사례. 한도 우회·자동 재발송 없음 |
| S-09 | 최종 테스트·시연 — 전체 MVP 검증 | F-29 (전체 기능) | R/F/T 추적·기대/실제값·통과/실패/미실행 기록, 실행 방법 재현. 실제 Gmail 미검증이면 명시 |

개발 순서와 제품 실행 흐름은 구분한다. S-03~S-05에서는 공통 Task·Shared State 형식에 따라 고정된 담당 역할을 배정하여 개별 Agent를 시연하고, S-06에서 LLM 기반 자동 선택을 연결한다. 각 Agent는 다른 Agent를 직접 호출하지 않으며, 선행 결과가 필요하면 이미 기록된 State 참조를 입력으로 받는다. S-07에서 의존 작업의 연속 실행·Integration·제한 재계획을 통합한다. 입력 검증·승인/취소·중복 송신 방지 등 기본 가드는 해당 기능 구현 시부터 적용하고 S-08에서 전체 오류 흐름을 강화한다. S-09만이 테스트 시점인 것은 아니며 매 단계 구현 → 시연 → 정상/주요 오류 검증 → 결과 기록 후 다음 단계로 진행한다.

## 요구사항 추적

모든 R-ID는 원본 MVP 요구다. U-ID는 최신 구조·제약 추적용이다. T-01~T-16의 ID는 유지하되 T-07은 메일 검색/선택 본문 포함, T-16은 내부 AI 정책으로 갱신한다. T-17~T-25는 이 문서에서 추가한 검증 계획이다. R-ID → F-ID → MVP → 담당 Agent/API → T-ID를 추적한다.

| R-ID / 추가 제약 | F-ID | 기능과 우선순위 | 정상·오류 검증 T-ID |
| --- | --- | --- | --- |
| R-01 | F-01~F-04 | 요청 분석·허용 작업 계획 / 높음 | T-01 |
| R-02 | F-11 | 두 보고서 종류 선택 / 높음 | T-02 |
| R-03 | F-06·F-12 | 누락 질문·입력 검증·재개 / 높음 | T-03 |
| R-04 | F-13·F-14·F-24 | 입력 일치 PDF 작성·제공 / 높음 | T-04 |
| R-05 | F-30·F-07~F-10 | 사용자 제공 HTML 근거 검색·답변 / 높음 | T-05·T-19 |
| R-06 | F-06·F-10·F-15 | 근거/담당자 없음·상충·수신 주소 확인 / 높음 | T-06 |
| R-07 | F-03·F-26·F-31·F-32 | 검색 목록·선택 본문 조회·지정 계정/허용 도구 / 높음 | T-07·T-24 |
| R-08 | F-15·F-16 | 챗봇 내 송신 초안 / 높음 | T-08 |
| R-09 | F-16~F-18 | 초안 확인·취소·수정·승인 검증 / 높음 | T-09 |
| R-10 | F-02·F-05·F-06·F-17·F-19 | 현재 세션 State·재개·작업 분리 / 높음 | T-10 |
| R-11 | F-20 | 실패 분류·후행 중단·제한 재시도 / 높음 | T-11 |
| R-12 | F-03~F-06·F-09~F-19 | 복합 작업 의존성 순차 실행 / 높음 | T-12 |
| R-13 | F-21·F-23·F-24 | 완료/부분 완료·파일·미완료 이유 / 높음 | T-13 |
| R-14 | F-17~F-20 | 송신 결과·중복 방지·불확실 중단 / 높음 | T-14 |
| R-15 | F-02·F-24~F-28 | 지정 계정·State/파일 분리·비밀 비노출 / 높음, 이력은 중간 | T-15 |
| R-16 | F-03·F-20·F-25 | OpenAI Router LLM·로컬 임베딩·미승인 전송 차단·업무 Agent LLM 미사용 / 높음 | T-16·T-18·T-22 |
| R-17 | F-33 | S-01 기존 PostgreSQL 연결 환경만 구성 / 높음 | T-25 |
| R-18 | F-34 | S-01 DB 상태 API·초기 자동 표시·수동 갱신 / 높음 | T-26 |
| U-01·U-07 | F-01·F-02·F-16·F-23·F-24·F-28 | 웹 Chat·세션 종료 / 높음 | T-23 |
| U-02·U-04 | F-04·F-05·F-09~F-19·F-21 | Router/State 경유·역할 경계 / 높음 | T-17·T-18 |
| U-03·U-06 | F-30·F-07~F-10·F-25 | HTML 제공·Embedding·Chroma / 높음 | T-19·T-22 |
| U-05·U-08 | F-20~F-22 | 통합 후 부족 재계획·한도 / 높음 | T-20·T-21 |
| U-09 | F-18·F-26 | Google OAuth·실제 MCP 계약 / 높음 | T-07·T-15·T-22 |
| 전체 R-ID의 검증·문서 지원 | F-29 | 테스트 기록·README / 중간 | T-01~T-25 |

## 기능별 상세 계약

### 공통 데이터 형식 — 구현 후보

아래 타입과 필드 이름은 기능 간 연결을 검토하기 위한 문서상의 계약 제안이다. 실행 코드나 설치 설정이 아니다. `?`는 조건부/선택, `[]`는 목록, `null`은 아직 값 없음이다. string은 문자열, int는 정수, bool은 참/거짓, object는 구조화 객체, date는 YYYY-MM-DD 형식의 날짜 문자열이다. 사용자 실명·메일 주소·본문은 로그 대상이 아니다.

| 구조 | 필드·타입·필수 여부 |
| --- | --- |
| RequestInput | text:string 필수, session_id:string 필수(세션 생성 후), request_id:string은 서버 생성 |
| Task | task_id:string, plan_version:int, kind:enum(policy/report/mail_search/mail_read/mail_draft/mail_send/integrate), owner:enum(policy/report/mail/integration), depends_on:string[], input_refs:string[], status:enum(pending/running/waiting_input/waiting_approval/succeeded/failed/cancelled/blocked/unknown), attempt:int, retry_count:int, max_attempts:int, output_ref:string? — ? 외 필수. 초기 pending·attempt=0·retry_count=0·max_attempts=4·output_ref=null |
| Plan | version:int, tasks:Task[], replan_count:int, max_replans:int — 필수. tasks는 policy/report/mail 업무 작업만 포함하며 통합 작업은 별도 integration_task로 관리. 첫 계획 version=1·replan_count=0 |
| Question | question_id:string, task_id:string, fields:string[], message:string — 필수. 답변은 question_id:string·answer:object/string 필수 |
| DocumentSource | document_id:string, owner_session_id:string, original_filename:string, document_version:string, media_type:string, size_bytes:int 필수, html_text:string?는 접수/추출 중에만 필요. UploadInput은 현재 세션에 사용자가 제공하는 HTML 파일이며 기존 경로를 받지 않음. html_text는 로그·PublicView에 넣지 않고 인덱싱 후 메모리에서 해제하는 제안 |
| Chunk | chunk_id:string, document_id:string, document_version:string, title:string, source_label:string, locator:string, clause:string?, text:string — ? 외 필수. source_label은 원본 파일명/문서명, locator는 HTML anchor 또는 추출 구간 식별자. 없는 조항/페이지 번호를 만들지 않음 |
| IndexInfo | index_id:string, owner_session_id:string, source_versions:object, embedding_model:string, dimensions:int, chunk_policy:object, ready:bool — 필수. 모델·차원은 결정 후 실제 값으로 기록 |
| PolicyResult | task_id:string, question:string, answer:string?, evidence:Chunk[], contacts:Contact[], findings:string[], status:enum(supported/insufficient/conflict) — ? 외 필수. Contact={name:string?, department:string?, email:string?, source_chunk_id:string 필수} |
| ReportData | template_id:enum(work_report/leave_request) 필수, template_version:string 필수, values:object 필수, policy_result_refs:string[] 필수(불필요 시 빈 목록), missing_fields:string[] 필수 |
| ReportContent / ReportResult | ReportContent={template_id:string, template_version:string, fields:object, body:string, evidence_refs:string[]} 필수. ReportResult={task_id:string, content_ref:string, artifact_id:string, version:int} 필수 |
| Artifact | artifact_id:string, owner_session_id:string, request_id:string, version:int, filename:string, media_type:string(application/pdf), storage_ref:string, ready:bool — 필수. storage_ref는 서버 내부용 |
| MailDraft | draft_id:string, version:int, task_id:string, to:string[], subject:string, body:string, attachment_refs:ArtifactRef[], content_digest:string — 필수. ArtifactRef={artifact_id:string, version:int} 필수. 첨부가 필요 없는 단독 송신은 빈 목록 허용; 보고서 발송 요청이면 완성 PDF 필수 |
| DecisionInput / Approval | DecisionInput={draft_id:string, version:int, decision:enum(send/cancel/revise), changes:object?}. Approval={draft_id:string, version:int, content_digest:string, approved:bool, source_event_id:string} 필수. source_event_id는 실제 사용자 입력 이벤트와 연결 |
| MailDraftView | draft_id:string, version:int, to:string[], subject:string, body:string, attachments:{artifact_id:string,version:int,filename:string}[] — 필수. 확인 화면에는 첨부 파일명까지 표시하고 서버 내부 storage_ref는 제외 |
| SendAction | action_id:string, task_id:string, draft_id:string, draft_version:int, content_digest:string, status:enum(pending/succeeded/failed/unknown), external_id:string?, error_code:string? — ? 외 필수. failed는 송신 미수행이 확실한 실패, unknown은 송신 여부 미확인 |
| ErrorInfo | task_id:string?, code:string, category:enum(input/auth/transient/policy/quality/unknown), message:string, retryable:bool — ? 외 필수. message는 비밀/원문 제거한 사용자용 안내 |
| AgentPatch | session_id:string, request_id:string, task_id:string, plan_version:int, input_versions:object, payload:object, outcome:enum(succeeded/needs_input/failed/unknown) — 필수. 다른 Agent 데이터나 다음 실행 대상을 포함할 수 없음 |
| IntegrationResult | request_id:string, plan_version:int, summary:string, result_refs:string[], issues:Issue[], status:enum(complete/partial/insufficient/failed/cancelled) — 필수. Issue={task_id:string?, missing_result:string, reason:string} |
| PublicView | session_id:string, request_id:string, status:string, progress:object[], question:Question?, draft:MailDraftView?, result:IntegrationResult?, error:ErrorInfo? — ? 외 필수. 파일은 사용자용 다운로드 참조로 변환, 내부 경로/토큰 제외 |

### Shared State의 초기값과 읽기·쓰기 소유권

업무 결과는 Agent가 패치를 반환하고, State 적용 계층(F-05)이 검증 후 반영한다. 원본 결과·시도 이력은 역할별 저장소에 버전으로 보존하며 다른 Agent가 덮어쓰지 않는다. Router는 실행 제어 상태만 갱신한다. Gmail 도구 응답을 Router가 임의로 성공으로 바꿀 수 없다.

| State 필드·타입 | 초기값 | 읽는 역할 | 쓰기 소유자 / 허용 범위 |
| --- | --- | --- | --- |
| session_id:string, request_id:string, user_request:string | 서버 발급 ID·검증된 요청 | Router 및 필요한 Agent에 최소 입력 제공 | API 입력 경계. Agent는 수정 불가 |
| session_status:enum(active/ended), request_status:string | active / pending | 모든 실행 가드 | Session 서비스가 종료, Router가 작업 상태 전이 |
| plan:Plan?, active_task_id:string? | null / null | Router, 현재 Task Agent, Integration | Router만 계획·선행 조건·작업 상태 전이 작성 |
| user_inputs:object, pending_question:Question? | {} / null | Router·관련 Agent | API가 사용자 응답 접수, Router 검증 후 반영. Agent는 질문 후보만 반환 |
| corpus:IndexInfo? | null | RAG | 사용자 HTML 제공·인덱싱 성공 후 자료 준비 모듈이 기록. 대화 전체 State 영구 저장과 구분 |
| documents:map<string,DocumentSource> | {} | 자료 준비 모듈·RAG에 필요한 문서 메타정보 | 파일 접수 계층이 소유 세션·문서 버전 등록. HTML 본문은 입력 처리 동안만 보유하는 제안 |
| policy_results:map<string,PolicyResult> | {} | Router·RAG·필요한 Report/Mail·Integration | RAG만 자기 Task 결과 추가 |
| report_data:map<string,ReportData>, report_results:map<string,ReportResult> | {} / {} | Router·Report·필요한 Mail·Integration | Report만 양식·작성 결과 추가 |
| artifacts:map<string,Artifact> | {} | Router·Report·Mail·Integration·파일 API | Report의 PDF 모듈 등록, 파일 서비스 수명주기 관리 |
| mail_search_results:map<string,MailSearchResult>, mail_read_results:map<string,MailReadResult> | {} / {} | Router·Gmail·Integration·사용자용 투영 | Gmail Agent가 자기 결과만 기록, 계정/세션/Task 연결 검사. 본문은 로그/외부 AI 전송 제외 |
| mail_drafts:map<string,MailDraft> | {} | Router·Mail·Integration·UI 투영 | Gmail Agent만 초안 생성/수정. 변경 시 버전 증가 |
| approvals:map<string,Approval> | {} | Router·송신 가드·Gmail Agent | API 사용자 이벤트를 F-17이 검증한 기록만 허용. LLM/Agent 임의 생성 금지 |
| completed_actions:map<string,SendAction> | {} | Router·Gmail Agent·Integration | 송신 실행 계층/Gmail Agent가 실제 응답으로 상태 기록. pending/unknown도 포함하는 외부 작업 장부 |
| errors:ErrorInfo[], events:object[] | [] / [] | Router·Integration·검증 도구 | 오류/진단 계층이 필요한 상태 정보만 추가 |
| integration:IntegrationResult? | null | Router·UI | Integration만 작성. Router는 issues를 읽어 재계획 여부 결정 |
| integration_task:Task? | null | Router·Integration | Router가 업무 작업 종료 후 kind=integrate·owner=integration으로 배정. 통합 결과 패치도 이 task_id로 검증 |
| limits:object, usage:object | 아래 한도 설정 / 0회·0사용량 | Router·공통 호출 가드 | 설정 계층·호출 계층. Agent 임의 상향 불가 |

업무별 세션/요청 ID를 모두 대조한다. API는 브라우저가 넘긴 전체 State를 신뢰하지 않는다. 현재 세션 안에서 후속 대화를 이어가되 요청별 작업 이력을 분리한다. Agent에는 배정 Task의 input_refs로 지정한 필요한 데이터만 전달한다. 인증 키·OAuth 토큰은 비밀 저장소/인증 계층에서만 관리하며 Shared State·LLM 프롬프트·PublicView에 넣지 않는다.

### 기능별 선행·후행·오류·검증 계약

입출력은 위 공통 타입의 필수·선택 규칙을 그대로 사용한다. 후행의 ‘Router’는 반드시 State 반영(F-05) 후 F-04 또는 F-20으로 복귀함을 뜻하며, Agent 간 호출을 뜻하지 않는다. 테스트는 전부 **계획/미실행**이다.

| F-ID | 선행 → 후행 | 입력 → 처리 → 출력 | 실패 조건·사용자 안내·진행/중단 | 검증 입력·기대값 / T-ID |
| --- | --- | --- | --- | --- |
| F-01 | 세션 시작 → F-02/F-06 | RequestInput 또는 Question 답변 → 입력 제출 | 빈 입력은 입력 요청, 제출 중 중복 조작 안내. 서버 검증도 필수 | 빈 입력·복합 요청·질문 답변 각각 올바른 이벤트 / T-01·T-03 |
| F-02 | F-01 → F-03 | RequestInput → 식별자/세션·필수값 검사 → 초기 State | 종료/다른 세션 ID는 거절하고 실행 안 함 | 정상 ID·종료/타 세션 ID → 생성/차단 구분 / T-10·T-15·T-23 |
| F-03 | F-02/F-06 → F-04 | 요청·State → OpenAI LLM으로 의도/계획 후보 | 모호함 질문·범위 밖 차단. 키/모델·인증/연결/추론 실패는 F-20, 다른 제공사로 임의 대체 없음 | 규정/보고서/검색/본문/송신 단일·복합 요청 → 허용 역할만 / T-01·T-07·T-16 |
| F-04 | F-03/F-05/F-22 → 소유 Agent/F-06/F-21 | Plan·State → 순환/존재하지 않는 의존성·역할·승인 검사 → 실행 Task | 잘못된 계획 차단, 의존 실패 시 후행 blocked, 누락은 대기. 승인 없는 send 배정 불가 | 선행 미완료·잘못된 owner·승인 없음 → 호출 0회 / T-12·T-17 |
| F-05 | 모든 Agent 완료 → Router | AgentPatch → ID/버전/필드 소유권 검사 → State | 잘못된 필드·늦게 도착한 이전 버전 결과 거절. 해당 작업만 오류 처리 | Report가 mail_drafts 수정·과거 버전 패치 → 반영 안 함 / T-10·T-17 |
| F-06 | Router의 누락 판단 → F-04 | Question·답변 → 질문/Task 연결·값 검증 → user_inputs | 무응답은 대기, 잘못된 question_id는 거절. 완료 단계를 무조건 재실행하지 않음 | 필수값 하나 누락 후 답변 → 같은 작업 재개 / T-03·T-10 |
| F-07 | F-30 → F-08 | DocumentSource → 본문/출처 추출·청크화 → Chunk[] | 본문 없음·읽기/추출 실패는 자료 확인 안내. 조항/담당자 없음은 메타정보 누락 표시 | 제목/조항/본문·스크립트 포함 HTML → 표시 본문과 실제 구간만 / T-05·T-19 |
| F-08 | F-07·F-25 → 인덱스 준비 | Chunk[] → 로컬 임베딩/저장 → IndexInfo | 모델 미설정·연결/자원 실패 안내, 외부 AI 대체 금지, 부분 ready=false | 미설정·임베딩 실패·모델/차원 변경 → 차단/실패/재생성 / T-16·T-19·T-22 |
| F-09 | F-04·준비된 F-08 → F-10 | 질문:string·IndexInfo → 질의 임베딩·검색 → Chunk[] | 자료 미제공은 HTML 제공 안내, 인덱스 준비 중이면 대기 안내. 인덱스 불일치면 검색 중단·재생성 안내. 검색 없음은 정상적인 근거 부족 결과 | 고정 질문·문서 밖 질문·미제공 자료 → 정답 구간/근거 없음/제공 안내 구분 / T-05·T-06·T-19 |
| F-10 | F-09 → Router | 질문·Chunk[] → 근거 일치·충돌·담당자 검토 → PolicyResult | 부족/상충이면 단정 금지. 이름만 있고 주소 없으면 사용자 확인. 하위 규정 의존 작업 차단 | 근거 없음·상충·주소 없음 → 생성 사실 없이 상태·질문 / T-05·T-06 |
| F-11 | F-04/F-06 → F-12/Router | 요청·선택값 → 양식 선택 → template_id | 모호하면 두 양식 안내. 합의한 임시 양식을 공식 사내 양식으로 표시 금지 | 보고서 유형 명시/미명시 → 선택/질문 / T-02 |
| F-12 | F-11·필요한 F-10 → F-13/Router | ReportData → 확정 양식 필수값·규정 의존 검사 → values/missing_fields | 누락/잘못된 날짜 등은 질문. 근거가 필수인 요청에서 근거 부족이면 작성 진행 안 함 | 필수값 누락·앞뒤 날짜 오류 → 질문; 승인된 값 → 진행 / T-03·T-06 |
| F-13 | F-12 → F-14 | ReportData·PolicyResult 참조 → 작성·입력/근거 일치 점검 → ReportContent | 사실·항목·인용 불일치는 자기 역할 내 수정 요청. 검색은 Router에 요청 | 두 양식 고정 입력 → 값/출처 일치, 없는 사실 없음 / T-04·T-05 |
| F-14 | F-13 → Router/F-24 | ReportContent → 한글 PDF 생성/검사 → ReportResult·Artifact | 생성/파일 확인 실패는 ready=false, 초안 첨부·다운로드 성공 표시 금지 | 한글·날짜·필수값 포함 입력/렌더링 실패 → 읽히는 PDF/오류 / T-04·T-11 |
| F-15 | F-04·필요 파일/주소 확보 → Router/F-16 | 주소·목적·ArtifactRef[] → 초안 구성/확인 → MailDraft | 주소 불명·필수 첨부 없음은 질문/대기. 보고서 생성·규정 검색 대행 금지 | 보고서 첨부 요청·주소 없음 → 올바른 파일/주소 질문 / T-06·T-08 |
| F-16 | F-15 → F-17 | MailDraft → to/subject/body/attachments 표시 → DecisionInput | 무응답·취소는 송신 안 함. 수정은 새 초안 후 새 선택 | 미응답·취소·수정 → 송신 호출 0회 / T-08·T-09 |
| F-17 | F-16 → F-04/F-18 | DecisionInput·현재 draft·actions → 버전/동일 내용/중복 검증 → Approval | 과거 선택·다른 내용·성공 완료/unknown 작업은 차단. 수정 시 승인 무효화 | 같은 버전 send·오래된 승인·중복 선택 → 1회 이하 송신 / T-09·T-14 |
| F-18 | F-17·F-26 → F-19 | 승인·현재 초안·OAuth 연결 → 송신 직전 가드·pending 기록·도구 호출 → 응답 | 연결/권한 오류는 안내·미송신 실패. 호출 후 타임아웃은 unknown. 세션 종료면 새 호출 차단 | OAuth 만료·정상 송신·호출 후 타임아웃 → 실패/응답/불확실 / T-11·T-14·T-15 |
| F-19 | F-18 → Router | 도구 응답 → 상태/결과 ID 검증 → SendAction | 명시 성공+외부 ID 없는 결과를 임의 성공 처리하지 않음. 불확실이면 Gmail 직접 확인 안내 | 성공 응답·명시 거절·응답 유실 → succeeded/failed/unknown / T-14 |
| F-20 | 각 단계 오류 → F-04/F-06/F-21 | ErrorInfo·횟수·한도 → 오류 분류/후행 차단 → 제어 결정 | 일시 오류만 최대 3회 추가. 입력/권한 오류는 수정 대기; unknown 송신 재시도/자동 확인 검색 금지 | 일시 오류 지속·권한 오류·unknown 송신 → 한도 종료/질문/재발송 0회 / T-11·T-14·T-21 |
| F-21 | 해당 계획의 모든 Task 종료 → Router | 결과·요청·종료 상태 → 누락/정합성 검토 → IntegrationResult | 실패/취소도 통합하되 성공으로 표시 안 함. 누락은 issues, 내용 보완 작업 직접 수행 안 함 | 송신 취소+PDF 완료·근거 누락 → 파일 제공/partial 또는 insufficient / T-13·T-18·T-20 |
| F-22 | F-21의 issues → F-04/최종 F-23 | IntegrationResult·Plan → 부족 원인·의존성 검토 → 새 Plan | 최대 3회 재계획 후 남은 부족 안내·종료. 성공 송신/unknown 재발송 금지. 변경된 첨부/본문은 재승인 | PDF 형식 누락·근거 부족·반복 부족 → 소유 Agent 작업/한도 종료 / T-20·T-21 |
| F-23 | 진행 이벤트/F-21 → 사용자 | PublicView → 상태·질문·근거·파일·송신 결과 표시 | 부분 완료/실패/대기/불확실 구분. 내부 경로·비밀 노출 금지 | partial·unknown·대기 입력 → 각각 정확한 안내 / T-10·T-13·T-14 |
| F-24 | F-14 → 사용자/메일 첨부 참조 | session_id·artifact_id → 소유·ready·존재 확인 → PDF | 타 세션·삭제·미생성 파일은 제공 안 함. 보고서 소실 시 오류 안내 | 정상/타 세션/삭제된 ID → 다운로드/거절/없음 / T-04·T-15·T-23 |
| F-25 | 모델/전송 계약 확인 → F-03/F-08/F-09 | OpenAI 키/모델·호출 역할·허용 자료·로컬 임베딩 → 검사 | 업무/Integration 생성 LLM·미승인 전송 차단. 키/모델 미설정·인증/연결/시간 오류 구분 | 미설정·역할 침범·범위 밖 자료 → 차단/안내. 이번에는 설정만 구현 / T-16·T-18·T-22 |
| F-26 | 계정·실제 MCP 계약 → F-18/F-31/F-32 | 계정·권한·도구 → 검색/본문/송신 allowlist | 계정 미준비·스키마/최소 권한 미확인 시 실연동 차단. 제외 도구는 미노출 | 지정/타 계정·허용/제외 도구·권한 부족 → 실행/차단 구분 / T-07·T-15·T-22·T-24 |
| F-27 | 상태 전이 → F-29 | 상태·ID·횟수·가린 오류 → 허용 메타정보 기록 → events | 본문/주소/키/토큰 기록 금지. 기록 실패를 송신 성공/실패 판단으로 대체하지 않음 | 합성 비밀 표식·개인정보 입력 → 기록에 값 없음 / T-15 |
| F-28 | 종료 이벤트/감지 → 종료 | session_id·종료 신호 → ended·신규 실행 차단·정리 → 종료 결과 | 이미 외부로 나간 송신은 취소 보장 불가. 진행 중 송신 결과 미확인 시 unknown 기록, 자동 재시작/재발송 없음 | 승인 대기 중 종료·송신 중 종료 → 새 호출 0회/불확실 보존 / T-23 |
| F-29 | 계약 합의·후속 구현 → 기록 문서 | 고정 사례·T-ID → 기능/AI 품질/모의·실제 구분 → 결과·README | 자료/계약/실행 없으면 미실행 사유 명시. 테스트했다고 표기하지 않음 | 모든 R/F와 T 연결·재현 절차 검토 / T-01~T-25 |
| F-30 | 유효 세션·HTML 제공 → F-07/F-08 | 파일·크기·인코딩·소유 세션 검사 → DocumentSource | 잘못된/초과/빈 HTML 거절, 스크립트/외부 링크 실행·수집 없음. 임베딩 로컬 | 정상/잘못된/초과 파일·외부 AI 대체 → 접수/거절/거절/차단 / T-19·T-22 |
| F-31 | 공통 Task 배정·F-26 → 결과 패치/사용자 목록 | MailSearchInput → 계정/조건 검증·모의 또는 실제 MCP 검색 → MailSearchResult | 조건 모호하면 질문, 결과 없음 정상 empty, 계정/권한/도구 오류는 안내. 준비 전 실제 호출 없음 | 정상/결과 없음/권한 실패/타 계정 → 목록/empty/오류/차단 / T-07·T-24 |
| F-32 | F-31·사용자 선택·F-26 → 결과 패치/본문 표시 | search_id·message_id → 같은 세션/검색 목록/계정 검사·본문 도구 → MailReadResult | 목록 외 ID·다른 계정·권한/도구 실패 차단/안내. 첨부 다운로드·생성 LLM 요약 없음 | 올바른/위조 ID·본문 조회 실패 → 원문/차단/오류 / T-07·T-24 |
| F-33 | S-01 설정 등록 → 후속 저장 기능은 미정 | PGHOST/PGDATABASE/PGUSER/PGSSLMODE:string 필수(연결 시), PGPORT:int 기본 5432, PGPASSWORD:SecretStr?·PGSSLROOTCERT:string?, PGCONNECT_TIMEOUT:int 기본 60 → 검사·명시 연결/종료 | 설정 누락은 이름만 안내, 연결 오류는 일반 메시지. 자격증명/연결 객체를 Shared State·응답·로그에 넣지 않음. 자동 접속/SQL/커밋/DDL 없음 | 설정 누락·연결/종료·인증/SSL 실패·비밀 비노출, 모두 미실행 / T-25. 상세는 postgresql-setup.md |
| F-34 | F-33·Chroma設定 → 초기 화면/수동 갱신 | 본문 없는 GET → 독립 DB 확인 → status:ok/degraded, postgresql/chromadb:{status,message} | 설정 필요/설정 오류/미초기화/연결 실패 구분, 비밀/원래 예외 없음. PG 연결/질의 제한·작업 8초·UI 15초. DB 설정은 요청 때 검증, 새 DB/컬렉션 없음 | 정상·SSL 오류·한쪽 실패·미초기화·초기/재조회·비밀 비노출, 모두 미실행 / T-26, db-health-api.md |

### 보고서 항목 — 사용자 검토 후 확정

사용자가 제안 항목을 검토하고 ‘제안한 항목으로 확정’으로 선택했다. 아래 필수/선택 항목을 임시 양식의 기준으로 사용한다. 실제 사내 공식 양식은 아니다. 일반 업무보고서의 ‘업무 내용’은 사실 입력을 받고 문장화하며 실적·수치를 생성하지 않는다. 연차 일수·가능 여부는 실제 규정 근거와 필요한 입력이 확인되기 전 자동 계산/확정하지 않는다.

| 양식 | 필수 항목·타입 | 선택 항목·타입 | 검증·예상 출력 |
| --- | --- | --- | --- |
| 일반 업무보고서 | 제목:string, 작성자:string, 소속:string, 보고일:date, 보고 대상 기간:{start:date,end:date}, 업무 내용:string | 성과:string, 이슈:string, 향후 계획:string, 비고:string | 날짜 유효·기간 시작≤끝·필수 내용 비어있지 않음. 입력값을 포함한 한글 PDF |
| 연차신청 보고서 | 제목:string, 신청자:string, 소속:string, 신청일:date, 휴가 기간:{start:date,end:date} | 사유:string, 인수인계 내용:string, 비상 연락처:string | 날짜 유효·시작≤끝. 사유·연락처는 선택. 실제 규정과 항목 충돌이 확인되면 사용자에게 별도 확인 |

보고서 수신/승인 담당자를 이 양식의 필수 입력으로 임의 추가하지 않는다. 메일 발송을 요청할 때 규정에서 확인하거나 사용자가 지정한 수신 주소를 별도로 받는다. 배치 후보는 제목 → 작성자/소속/날짜 → 기간 → 본문 → 선택 항목이다. T-02~T-04는 이 필수/선택 계약으로 검증하되 실제 PDF 생성 결과는 구현 후 판정한다.

## 부록: Router·Shared State 중심 Workflow 계약

### 1. Workflow 개요

| 항목 | 내용 |
| --- | --- |
| Workflow 이름 | 나비 업무 요청 Router Workflow |
| 한 줄 설명 | 필요한 업무만 순차 배정하고 Shared State로 결과를 연결한 뒤 통합 |
| 해결하려는 작업 | 규정 질의, 보고서 PDF, 확인 후 송신, 이들의 의존성 있는 복합 요청 |
| 사용 기술 | React/Vite/TypeScript, FastAPI/Uvicorn, LangGraph Router, OpenAI 오케스트레이션 LLM·로컬 임베딩, ChromaDB, Gmail MCP/Google OAuth(실계정 추후) |

### 2. Agent 목록

본문 4절의 Agent 표·책임 경계와 Shared State 소유권 표를 단일 기준으로 사용한다. Agent 간 직접 메서드 호출·도구 대행·다른 Agent 결과 덮어쓰기는 허용하지 않는다. PDF 생성과 인덱싱은 담당 역할의 내부 모듈이며 새로운 Sub-Agent가 아니다.

### 3. Workflow 흐름

| 순서 | 단계 | 설명 | 다음 단계 |
| --- | --- | --- | --- |
| 1 | API 입력·State 초기화 | 요청별 식별·현재 세션 검사 | Router |
| 2 | Router 계획·배정 | 필요한 작업만 포함, 의존 조건 충족 여부 확인 | 선택된 하나의 Agent 또는 질문/대기 |
| 3 | Agent 실행 | 배정 입력을 읽고 자기 역할 결과 패치 반환 | State 검증·적용 → Router |
| 4 | 중간 UI 응답 | 누락 질문·초안·발송 선택은 즉시 표시 | 사용자 응답 → API → Router |
| 5 | 의존 후행 작업 | 예: 근거 → 보고서 → 초안 → 명시 선택 → 송신 | 매번 State 적용 → Router |
| 6 | 작업 종료 확인 | 계획 내 모든 작업이 성공/실패/취소/차단/불확실로 종료되었는지 확인 | Integration |
| 7 | Integration 검토·통합 | 업무 결과와 미완료 사유를 통합, 부족하면 issues 반환 | State 적용 → Router |
| 8 | 최종 분기 | 충분하면 최종 반환, 안전하게 보완 가능하면 제한 재계획 | UI 최종 결과 또는 단계 2 |

‘모든 작업 완료’는 모든 Agent를 무조건 실행한다는 뜻이 아니다. **이번 요청에서 계획한 작업**이 종료된 상태를 뜻한다. 실패/취소/차단/불확실을 성공으로 간주하지 않는다. waiting_input/waiting_approval은 종료가 아니므로 통합 완료로 처리하지 않는다. 오류 후 의존 작업은 blocked 처리한 뒤 부분 결과를 통합한다.

### 4. 조건 분기

| 조건 | 이동할 단계 | 설명 |
| --- | --- | --- |
| 요청이 모호하거나 필수 입력 없음 | Router 질문 → 사용자 응답 대기 | Agent의 missing_fields/질문 후보를 사용자 질문으로 연결 |
| 규정이 필요한 요청 | Router → RAG | 검색 성공과 답변 근거 타당성을 각각 확인 |
| 규정 근거가 불필요한 보고서 단독 요청 | Router → Report | RAG를 불필요하게 실행하지 않음 |
| 보고서/주소가 확보된 발송 요청 | Router → Gmail 초안 → 사용자 선택 | 보고서 첨부가 필요한 요청은 해당 Artifact.ready 필수 |
| 명시 send·현재 초안 동일·미송신·세션 유효 | Router → Gmail 송신 | 외부 호출 직전에도 조건 재검증 |
| 미응답·cancel·버전 불일치 | 대기/취소/새 초안 | 송신 호출 없음 |
| 성공 송신 또는 unknown 송신 이력 | 송신 재실행 차단 | unknown은 사용자 직접 확인, 자동 확인 검색/재발송 없음. 별도 사용자 요청의 검색/선택 본문은 허용 |
| 일시 오류이며 안전 재시도 허용 | Router → 같은 소유 역할 | 횟수·전체 기한 검사. 범위 변경 없이 재시도 |
| 통합 이슈가 보완 가능·재계획 여유 있음 | Router 재계획 | 새 근거·보고서 등 필요한 역할만 배정 |
| 통합 이슈가 남거나 한도 소진 | 부분/실패 최종 반환 | 완료 파일과 남은 문제 제공, 무한 루프 금지 |
| 세션 종료 | 종료 가드·정리 | 신규 실행/승인/송신 차단. 재접속 복구 없음 |
| Integration 자체 오류·재시도 소진 | API의 구조화 실패 응답 | 통합 실패와 기존 산출물 참조만 표시. Router가 다른 역할의 통합 문장을 대신 생성하지 않음 |

### 5. 검증 기준

원본 T-01~T-16은 [requirements.md](requirements.md)의 수용 기준을 그대로 사용한다. 아래는 추가 구조 검증이다. 각 행은 향후 자동 또는 수동 검증 계획이며 실제 결과는 **미실행**이다.

| 검증 항목 | 기준 | 실패 시 처리 |
| --- | --- | --- |
| T-17 / 자동 계획: 연결·쓰기 경계 | Agent 간 직접 호출 0건, 모든 결과가 State를 거쳐 Router 복귀. 타 역할 필드 패치 거절 | 연결/패치 계약 보완 |
| T-18 / 자동+수동 계획: 역할 경계 | 업무/Integration 생성 LLM 호출 0회, 역할 밖 도구/쓰기 없음, Integration 부족은 issues로만 반환 | 역할·호출·도구 경계 보완 |
| T-19 / 자동+수동 계획: HTML 제공·검색과 근거 | 사용자 제공 HTML을 검증/저장한 후 실제 제목/구간/조항으로 인용. 원문 없는 조항·담당자 생성 없음. 인덱스 모델/차원 불일치·다른 세션 인덱스 사용 차단 | 접수·추출·검색·답변을 분리 평가, 인덱스 재생성 |
| T-20 / 자동 계획: 부족 결과 재구성 | Integration.issues → Router → 적합 소유 Agent, 의존 후행 산출물·승인 버전 갱신. 성공/unknown 송신 재실행 없음 | Router 분기·버전 무효화 보완 |
| T-21 / 자동 계획: 한도 | 안전 작업은 최초+추가3회 이내, 재계획은 최초 계획+추가3회 이내. 재계획으로 같은 실패 Task의 시도 카운터 초기화 불가 | 카운터·기한 가드 보완 |
| T-22 / 자동 계획·실연동 미실행: 설정/전송 경계 | 키를 UI/응답/로그/직렬화에 노출하지 않음, 합의 전송 범위·Router만 생성 LLM·로컬 임베딩 확인. Gmail 계정/도구 미준비 시 실제 호출 없음 | 실제 연결 전 키/모델·자료 범위·Gmail 계약 확인 |
| T-23 / 자동+수동 계획: 세션 종료 | 종료 버튼·탭/브라우저 종료 감지 후 ended, 새 요청/늦은 승인/송신 차단. 새로고침·일시 단절은 60초 내 회복 시 같은 세션, 초과 시 종료. 닫기 신호 유실·진행 중 송신 구분 | 종료 감지·가드·잔여 자료 정리 보완 |
| T-24 / 자동+수동 계획: 메일 검색·본문 | 사용자 검색 조건에 따른 실제/모의 목록과 선택 ID의 본문 일치, empty/오류/타 계정·목록 외 ID 차단, 생성 LLM/첨부 다운로드/자동 답장 없음. 송신 불확실 자동 검색과 구분 | 검색/선택/계정·본문 계약 보완 |
| T-25 / 자동+수동 계획: PostgreSQL 환경 | 필수값/형식·비밀 비노출·명시 연결/종료·인증/SSL 오류, 자동 접속/DDL 없음. 실제 DB 테스트는 미실행 | 계정·서버 SSL/접근 정책 확인 후 별도 요청 시 검증, 저장 대상은 추후 결정 |
| T-26 / 자동+수동 계획: DB 상태·기동 오류 격리 | /health/dbcheck·초기 자동/수동 조회·두 DB 독립 결과·잘못된 PGSSLMODE의 상태 오류 안내·미초기화·시간 초과·비밀 비노출 | db-health-api.md 계획 참조, 실행 미실행 |

정상 복합 고정 사례: “연차 규정을 확인하고 연차신청 보고서를 작성해 담당자에게 보내줘.” 기대 순서는 근거·담당자 확인 → 누락 질문 → 답변 반영 → PDF → 초안 → 사용자 send → 송신 응답 → 통합이다. 실제 조항·기간·주소·정답은 사용자 HTML/검증 사례 확인 후 고정한다. 기본 송신 검증은 모의 도구이며 실제 발송은 별도 지정한 대상·내용으로만 검증한다.

### 6. LangGraph 확장 구조

| 구성 요소 | 이름 | 설명 |
| --- | --- | --- |
| State | Shared State | 본문 타입·초기값·쓰기 소유권 적용. 같은 세션 동안 메모리 유지 |
| Node | Router | 계획·배정·질문·실패·재계획 분기, 실행 가드 적용 |
| Node | Policy / Report / Gmail / Integration | 자기 입력 참조만 읽고 자기 결과 패치 반환 |
| Edge | Agent → State 적용 → Router | Agent끼리 직결하지 않음. Integration도 결과 반영 후 Router 복귀 |
| Conditional Edge | Router → 허용 Node/대기/종료 | 검증된 결정만 실제 경로로 실행 |
| 중단·재개 | pending_question / approval 대기 | 같은 세션·요청·질문·초안 버전으로 재개. 완료 외부 작업 재실행 금지 |
| 저장 범위 | 세션 메모리 / 독립 인덱스·PDF | 영구 대화 체크포인트 제외. 인덱스·파일의 디스크 보관은 별도 제안 정책 적용 |

병렬 노드 실행·병렬 결과 reducer는 이번 MVP에 비적용이다. 요청/이벤트 재전송에 대한 서버 검증과 버전 검사는 순차 처리에서도 필요하다.

### 7. 텍스트 다이어그램

```text
React Chat UI ↔ FastAPI ↔ 세션별 Shared State
                         ↕
                    LangGraph Router
                         │
          허용된 하나의 작업만 선택·실행
                         │
          ┌──────────────┼──────────────┐
          ↓              ↓              ↓
       RAG Agent     Report Agent    Gmail MCP Agent
          │              │              │
          └─────── 결과 패치 → State ────┘
                         │
                         ↓
                       Router
                         │
       계획된 작업이 모두 종료되면 Integration Agent
                         │
                    통합 결과 → State
                         │
                         ↓
                       Router
             ┌───────────┴───────────┐
             ↓                       ↓
      충족/부분 결과 최종 반환     부족·보완 가능
             │                       │
             ↓                 한도 내 재계획
          Chat UI              → 필요한 작업만 배정

질문·초안 선택 대기: Router → State/PublicView → UI
추가 답변·발송 선택: UI → API 검증 → State → Router
```

화살표는 논리적 제어/데이터 흐름이다. Shared State가 Agent를 호출하는 실행 주체인 것은 아니다. 실행 주체는 Router의 검증된 LangGraph 경로다.

### 8. MVP 구현 범위

| 구분 | 내용 |
| --- | --- |
| 포함 | 원본 MVP와 최신 지시: 단일·복합 요청, 사용자 HTML 제공·Chroma 저장·RAG, 두 양식 PDF, 챗봇 초안, 확인 후 Gmail 송신, 세션 내 대기/재개, 통합/제한 재계획 |
| 제외 | 본문 5절의 제외 범위. 모든 Agent 강제 실행·Agent 간 직접 호출·역할 대행도 제외 |
| 조건부 보류 | 모델·차원·실행기·내부 위치·HTML 정답, Gmail 실제 계정·도구/권한·검색/본문 한도. 9단계·메일 범위·LLM 호출 역할·AI 외부 전송 금지는 확정 |

### 제한된 재시도와 실패 종료

| 항목 | 설계 |
| --- | --- |
| 상태 필드 | Task.attempt / retry_count / max_attempts / status, errors, completed_actions, Plan.replan_count / max_replans |
| 자동 재시도 | 사용자 지정 최대 3회 **추가**. attempt는 최초 포함 실제 실행 직전 증가: 최초 attempt=1, 마지막 attempt=4. max_attempts=4 |
| 재계획 | 최초 계획 이후 최대 3회. replan_count=0에서 시작, 실제 계획 변경 시 +1, max_replans=3 |
| 누락 정보 응답 | 질문 대기·답변만으로 재시도/재계획 횟수를 소진하지 않음. 실제 재실행·계획 변경이 있을 때 해당 카운터 반영 |
| 카운터 우회 방지 | 같은 목적·같은 입력의 실패 작업은 새 task_id로 재계획해도 시도 이력 승계. 입력/산출물 버전이 바뀐 새 작업은 새 이력으로 기록하되 요청 전체 기한·재계획 한도 적용 |
| 허용 재시도 | 응답 생성/검색/파일 생성의 일시 오류 등 안전 작업. 입력/인증/권한·근거 부족은 수정/질문·재계획 대상이며 동일 입력 무의미 반복 금지 |
| Gmail 예외 | pending을 먼저 기록하고 호출. succeeded는 재실행 금지. 호출 후 타임아웃·응답 유실·기록 불일치는 unknown으로 중단. 조회 도구 없이 사용자 직접 확인 안내 |
| 확실한 송신 미수행 | 연결 전 실패 등 외부 송신이 시작되지 않았음이 실제 도구 계약으로 증명되는 경우에만 한도 내 안전 재시도 후보. 증명 불가면 unknown |
| 중복 방지 범위 | 같은 세션에서 action_id·초안 버전·내용 digest로 실행 직전 검사, 중복/진행 중 승인 요청 배제. 도구의 멱등성 지원은 미확인이고 외부 송신+State 갱신의 원자성을 가정하지 않음 |
| 재계획의 결과 변경 | 상위 근거/보고서가 바뀌면 해당 의존 산출물의 옛 버전을 후행에서 사용하지 않음. 초안/첨부 변경은 기존 승인 무효화·새 표시·새 선택 필요 |
| 발송 후 부족 발견 | 통합 이슈가 발생해도 이미 보낸 메일 수정/자동 재발송 없음. 보완 파일/안내만 별도로 제공하고 추가 발송은 새 사용자 요청·새 승인 필요 |
| 한도·기한 도달 | 실패/부분 결과로 종료, 완료 산출물·중단 사유 제공. 대기 상태를 성공으로 표시하지 않음 |

### 보관·자원·세션 운영 기준

아래 기존 운영 제안값은 MVP 계획 단계에서 사용자가 ‘기존 운영 제안값을 확정’으로 선택하여 기준으로 반영했다. 정량 성능/정확도 합격선은 원본대로 고정 사례 측정 후 협의한다. 운영 제한값 확정이 성능 보장이나 실제 측정을 뜻하지 않는다. 구현 후보와 감지 한계는 표에서 별도로 구분한다.

| 항목 | 운영 기준 | 한계·확인/검증 |
| --- | --- | --- |
| 세션 종료 | 사용자 확정: 종료 버튼·탭/브라우저 닫기는 종료, 새로고침·일시 단절은 60초 유예. 종료 API·연결 생존 신호·세션 식별자를 조합하는 구현 후보 | 닫기 신호 전달·즉시 감지를 보장하지 않으므로 신호 유실 시 최대 60초 뒤 종료 판정. 유예 중 회복은 메모리의 같은 세션으로 연결하며 종료된 세션·서버 재시작 복구는 지원하지 않음 |
| 종료 중 작업 | 신규 작업은 중단, 진행 중 결과는 성공을 증명할 때만 기록. 진행 중 송신은 반환 가능성이 정리될 때까지 최소 외부 작업 메타정보를 유지한 뒤 정리 | 세션 종료가 이미 전달된 메일의 취소를 뜻하지 않음. 미확인 송신은 unknown, 새 세션에서 자동 복구/재발송 없음 |
| PDF | 세션 동안만 제공, 종료 시 삭제. 종료 정리 실패 잔여 파일은 생성 후 24시간 이내 정리 | 사용자가 다운로드한 파일은 앱 삭제 대상 아님. 서버 정리 성공 여부 확인 필요 |
| Chroma 인덱스 | 사용자 제공 HTML의 로컬 인덱스는 세션별로 구분해 보관, 원문/모델·차원 변경 시 버전 재생성, 자료 교체·실습 종료 시 수동 삭제 | 대화 State 영구 저장과 별개. 종료된 세션의 인덱스를 새 세션에 자동 연결하지 않음. 원문 청크/메타정보가 디스크에 남음을 명시 |
| 로그 | 작업 ID·상태·오류 코드·횟수·소요시간·사용량만 로컬 24시간 보관 후 삭제. 원문·보고서값·메일 주소/본문·키/토큰은 제외 | 검증은 합성 사례·가린 자료 사용. 상세 개인정보 로그를 기능으로 추가하지 않음 |
| 실행 시간 | 요청당 실제 처리 누적 300초, 개별 외부 호출 60초, Gmail 송신 응답 대기 30초. 더 짧은 전체 잔여 기한 우선 | 사용자 입력/승인 대기 시간은 처리 누적에서 제외. 송신 시간 초과는 unknown, 자동 재시도 금지 |
| 입력·파일 크기 | 사용자 텍스트 4,000자, HTML 한 파일 5MB, 생성 PDF/첨부 합계 10MB | 실제 MCP/서비스 제한이 더 작으면 그 제한 우선. 초과 시 분할/축소 안내, 임의 잘라서 송신하지 않음 |
| RAG 초기 조정 | 청크 최대 120자·중첩 없음·검색 후보 최대 5개. PDF 페이지 경계를 우선 보존 | 사용자가 청크 상한을 120자로 지정함. 거리 점수만으로 정답 판단하지 않고 T-05 검색/근거 답변을 각각 평가. 재순위화 기능 자동 추가 없음 |

## 확인 필요 사항과 단계 판정

질문은 이번 대화에서 사용자에게 전달했으며 아래에 답변과 잔여 범위를 기록했다. ‘추후 선택’은 현재 승인으로 간주하지 않는다. 새로운 기술 제품·버전은 강사 결정 전 임의 확정하지 않는다.

| 미정 사항 | 담당·확인 방법·시점 | 영향·진행 가능 범위 |
| --- | --- | --- |
| Q-02 / 보고서 필드·배치 | **항목 확정**: 사용자 ‘제안한 항목으로 확정’ 답변 반영. 배치는 제목·인적정보·기간·본문·선택 항목 순의 후보 | 확정 필수/선택 항목으로 F-12·T-02~T-04 계약 정의. 실제 PDF 시각 검증은 구현 후 |
| Q-04 / HTML 제공·내용·정답 | **형식/제공 방식 확정**: 사용자가 프로그램에 HTML 제공, F-30에서 접수·식별. 기존 로컬 경로는 필요 없음. 사용자: 실행/평가 때 자료와 고정 질문/정답 준비 | 접수·추출·인덱싱 분해 완료. 실제 근거·담당자 기재 여부는 제공된 내용으로 판정하고 규정을 만들어내지 않음 |
| Q-07 / 보관 정책 | **확정**: MVP 계획 단계에서 기존 보관 제안값 승인. 개발자: 실제 구현 시 정리/종료 검증 | 디스크 보관은 세션 State와 별개. 표의 보관 기준 적용 |
| Q-08·Q-13 / AI 설정 | Router만 OpenAI API·로컬 임베딩·업무/Integration LLM 미사용 확정. 키/Chroma 경로 등록 완료, 모델·실제 자료 전송 범위·로컬 임베딩 모델/실행기는 연결 전 확인 | 실제 API 호출/DB 연결은 미실행. 키 등록을 실연결 성공으로 간주하지 않음 |
| Q-10 / 한도·정량 검증 | **확정**: 추가 재시도 3회·재계획 3회 및 MVP 계획 단계에서 승인한 시간·크기·RAG 초기값. 개발자: 고정 사례 측정 후 사용자와 품질 목표 협의 | 운영 제한은 위 표 적용. 정확도 등 정량 품질 목표는 모델/자료 확인 후 |
| Q-12 / 실제 Gmail | Google OAuth·검색 목록/선택 본문/승인 송신 확정. 계정은 사용자 추후 준비. 개발자/강사: 실제 검색/본문/송신 스키마·최소 권한·첨부 송신/응답, 사용자: 테스트 대상/내용 확인 | 준비 전 모의 검증. 검색 조건·결과 수·본문 크기 한도는 확인 필요, 임의 수치 없음 |
| Q-14 / 종료 세부 의미 | **확정**: 탭 닫기도 종료, 새로고침·일시 단절은 60초 유예. 개발자: 닫기/새로고침 구분·신호 유실·유예 내 재연결·종료 후 차단을 구현 단계에서 검증 | 메모리 세션의 유예 내 연결만 허용. 닫기 즉시 감지의 한계는 운영 계약에 명시하고 T-23에서 확인 |
| Q-15 / 메일 검색·조회 한도 | 사용자: 목록·선택 본문 범위 확정. 개발자: 실제 MCP 지원 조건/페이지·본문 응답 확인 후 사용자와 한도 결정, 실제 검색 구현 전 | 임의 검색 조건 키·결과 수·본문 크기 상한을 확정하지 않음 |

- 판정: **확인 필요**.
- 근거: 사용자 9단계·내부 AI·메일 검색 목록/선택 본문 조회를 반영하고 F-31/F-32·T-24를 추가했다. R-07/T-07·R-16/T-16 의미를 최신 범위로 갱신하고 R/F/T 추적·상태·책임·실패 계약을 유지했다. 모델/실행기·실제 Gmail 스키마/한도·계정은 확인 필요다.
- 문서 검토 범위: 필수 템플릿 항목과 추적·타입·쓰기 경계·제한 반복의 일관성을 검토한다. 양식 항목은 사용자 확정을 반영했으며 실제 외부 도구 스키마·실행 품질 확인을 대신하지 않는다.
- 문서 구조 검사: 갱신 후 F-01~F-33의 기능표/상세 계약·R-01~R-17·T-01~T-25·S-01~S-09 연결과 표/링크를 검사한다. 기존 30개 기능 기준의 검사 결과를 갱신 문서의 통과로 재사용하지 않는다.
- 실행 검증: 문서 갱신 자체는 서비스 실행 검증이 아니다. 단계별 실제 결과는 테스트 기록에 별도 기재하며 안내만 한 경우 미실행으로 둔다.
- 비적용: 병렬 Agent·영구 세션 복구·업무 Agent 생성 LLM·미승인 자료 전송·자동 답장·첨부 다운로드·Gmail 초안 저장은 현 범위 제외.
- 다음 권장 작업: 사용자 답변으로 남은 문서 계약을 보완한다. 별도 요청 없이 MVP 설계·구조 생성·구현으로 진행하지 않는다.
