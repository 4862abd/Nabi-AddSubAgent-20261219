# 4단계 보고서 작성 Agent

## 대화형 서식 작성 API

R-02~R-04 → F-06·F-11~F-14·F-24 → M-04 → S-04 → T-02~T-04·T-10

| API | 입력 | 성공 응답 (200) |
| --- | --- | --- |
| GET /api/reports/templates | 쿼리 session_id | templates 배열에 서식 ID, 제목, 파일명, 항목과 기본 필수 항목 |
| POST /api/chat/messages | session_id(UUID), message, report_action=select, template_id | 선택한 서식의 첫 질문 또는 PDF |
| POST /api/chat/messages | 같은 session_id, message에 답변, reply_to에 대기 중인 task_id | 다음 한 가지 질문 또는 완료된 PDF. report_action=cancel이면 작성 종료 |
| POST /api/reports/generate | session_id, template_id, values(항목명과 문자열 값) | needs_input과 보완 질문 또는 ready와 다운로드 주소 |
| GET /api/reports/{session_id}/artifacts/{artifact_id} | 생성 결과의 경로 | 해당 세션 PDF |

목록 조회의 session_id는 선택이다. 서식 원본은 서버의 `docs/한결테크_서식템플릿_10종`에서 읽는다. GET 응답의 template_id는 파일명과 같다. 과거의 HTML 업로드 경로 POST /api/reports/templates는 405를 반환한다. 규정 PDF 접수 API는 유지한다.

### Swagger 확인

[Swagger UI](http://127.0.0.1:8000/docs)에서 POST /api/chat/messages에 다음 예시를 입력한다.

```json
{
  "session_id": "c5701910-6e93-4603-9665-43d962aa2951",
  "message": "연차휴가 신청서 작성",
  "report_action": "select",
  "template_id": "HG-HR-01_연차휴가신청서.html"
}
```

첫 응답은 `status=needs_input`이고 `content`에 성함 질문이 나온다. `tasks[0].result.next_field`는 성명이다. 다음 요청에서는 같은 session_id와 message에 김나비를 넣고 reply_to에 직전 task_id를 쓴다. 브라우저는 현재 항목을 키로 한 answers도 보낸다. 보기가 있으면 choices로 표시한다. 마지막 답변 후 완료 작업의 result에 artifact_id, filename, download_url이 생긴다.

| 상황 | 응답과 조치 |
| --- | --- |
| 서식 미선택, 알 수 없는 파일명 | 직접 생성은 200 not_ready, 채팅은 needs_input으로 목록 선택 안내 |
| 필수값 누락, 날짜 역전, 잘못된 보기 | 200 needs_input으로 해당 항목만 다시 질문 |
| 공백 메시지, 잘못된 UUID | 422 detail |
| 동시 요청, 다른 세션의 파일 | 각각 409, 404 |
| PDF 생성 오류 | 채팅 작업은 failed, 직접 생성은 500. 백엔드 터미널에서 Chromium 설치와 저장 경로를 확인한다. |

라우터와 스키마는 backend/app/api 아래 routes 및 schemas의 reports.py와 chat.py에 있다. services/reports.py가 항목 검증과 PDF 생성을 연결한다. 외부 제공자 호출과 파일 업로드는 단독 서식 작성에 해당하지 않는다.

## 필수값 기준

원본에는 필수 표시가 없다. 아래는 이번 구현의 기본값이며 공식 제출 규정은 아니다. 운영 전 서식 담당자가 각 원본과 대조해 조정할 수 있다. 질문 대상은 `backend/app/reporting/templates.py`의 COMMON, FORM_FIELDS, required에 모았다.

모든 서식에서 성명, 소속, 사번, 직급을 확인한다. 작성일은 한국 날짜로, 서명자 이름은 성명으로 채운다. 전자서명이나 결재 처리는 하지 않는다. 제공되지 않은 선택 항목, 문서번호, 추가 내역 행과 결재란은 빈칸으로 둔다.

모든 보고서의 날짜 질문에는 `YYYY-MM-DD` 외에 `오늘`, `내일`, `모레`, `글피`, `어제`, `그제`, `15일 후` 또는 `3일 전` 같은 상대 날짜를 사용할 수 있다. 상대 날짜는 한국 시간의 오늘을 기준으로 달력 날짜로 변환해 PDF에 기록한다. `이번 주 금요일`처럼 추가 해석이 필요한 표현은 지원하지 않으므로 정확한 날짜로 입력한다.

모든 보고서의 시간 질문에는 `오후 두 시`, `오전 아홉 시 반`, `오후 두 시 삼십 분` 또는 `14:00`처럼 입력할 수 있다. 한글 시각은 `HH:MM`으로 변환한다. `두 시`처럼 오전·오후가 빠져 모호한 입력에는 오전과 오후 보기를 제시해 다시 선택받는다.

직급 선택지는 사원, 대리, 과장, 차장, 부장, 팀장 순서로 제공한다. 기존 `G1`~`G5` 값은 사원, 대리, 과장, 차장, 부장으로 변환해 처리한다. 조직별 실제 직급 체계가 이 기준과 다르면 `backend/app/agents/report.py`의 `JOB_GRADE_CHOICES`를 조직 기준에 맞게 수정한다.

| 서식 | 추가 질문 | 조건에 맞을 때만 묻는 내용 |
| --- | --- | --- |
| 연차휴가 | 사용 단위, 시작일, 종료일, 사용 일수 | 반차·반반차 시작 시각 |
| 경조휴가 | 구분, 대상, 경조 발생일, 시작일, 종료일, 휴가 일수 | — |
| 유연·재택근무 | 유형, 적용 시작일·종료일, 사유 | 재택 요일·장소 또는 시차 출퇴근 시각 |
| 시간외근무 | 신청 시점, 보상 방식, 첫 근무일·구분·시작·종료·시간, 수행 업무 | 사후 신청 긴급 사유 |
| 휴직 | 종류, 시작일·종료일, 연장 여부, 사유 | — |
| 출장 | 구분, 출장지, 출발일·복귀일, 목적, 교통수단 | 해외 지역 등급 |
| 출장비 정산 | 출장 신청 문서번호, 구분, 출장지, 실제 기간, 주요 성과, 총 청구액 | — |
| 경조금 | 구분, 대상, 대상자 성명, 경조 발생일, 신청 금액 | — |
| 교육비 지원 | 지원 유형, 교육명·기관·기간, 직무 연관성, 총액, 신청 금액 | — |
| 보안사고 | 연락처, 신분, 사고 유형, 발생·인지 일시, 개인정보 포함 여부, 영향 범위, 경위, 즉시 조치 | — |

## 대화와 검증 흐름

1. React에서 서식을 고르면 LangGraph의 router가 report_generate 작업을 시작하거나 복합 요청에서 대기 중인 보고서 작업을 재개한다. 다른 서식으로 변경하면 이전 입력값을 비운다.
2. execute에서 보고서 Agent가 선택한 원본의 항목과 기존 답변을 대조한다. 미입력 또는 오류가 있으면 integrate를 거쳐 한 가지 질문으로 종료한다. 세션의 plan, pending_index, template_id가 다음 요청을 연결한다.
3. 답변이 모두 유효하면 HTML 특수문자를 이스케이프하고 원본에 채운다. Playwright Chromium으로 인쇄해 세션별 PDF를 저장한다. 완료 후에만 미리보기와 다운로드를 제공한다. 후속 메일 초안이 계획돼 있으면 해당 단계를 진행하며 발송은 별도 승인한다.

PDF 생성은 최초 한 번만 시도한다(attempt=1, max_attempts=1). 실패 시 오류를 안내하고 중단한다. 사용자 보완 답변은 자동 재시도 횟수에 포함되지 않는다. 완료한 선행 작업은 session.task_results에서 재사용한다. 작성 취소 시 다음 단계도 실행하지 않는다. 새로고침 또는 서버 재시작 후에는 새 대화를 시작한다.

## 실행과 확인

[README의 설치 및 두 터미널 실행 방법](../README.md)을 따른다. 브라우저에서 연차휴가 신청서를 선택해 김나비, 개발팀, A001, 대리, 연차(1일), 2026-12-14, 2026-12-15, 2 순으로 답한다. 마지막 답변 뒤 PDF에서 성명, 직급과 날짜를 확인한다. 오류 발생 시 브라우저 Network에서 /api/reports/templates와 /api/chat/messages의 상태 코드, 백엔드 터미널의 오류 종류를 확인한다. 실제 응답 본문과 개인정보는 공유하지 않는다.

```powershell
npm.cmd --prefix frontend run build
Set-Location backend
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## 검증 기록

2026-12-13 · 나비 S-04 · Codex · Windows, 프로젝트 가상환경, FastAPI TestClient, Chromium, React 프로덕션 빌드. 합성 입력과 임시 PDF 저장소를 사용했다.

| 추적 | 방식 및 입력 | 기대 결과 | 실행 결과 및 판정 |
| --- | --- | --- | --- |
| T-02·T-04 / R-02·R-04 / F-11·F-14·F-24 | 자동, GET /api/reports/templates 후 10종 각각 POST /api/chat/messages 진행 | 10종만 조회, 마지막 답변 후 PDF 다운로드 | 목록·대화·파일 200, 10종 모두 PDF에서 이름·소속·서식번호 확인, 타 세션 404. 통과 |
| T-03 / R-03 / F-06·F-12 | 자동, POST /api/reports/generate에 2월 30일, 역전된 기간, 반차 입력 | 오류 항목과 시작 시각만 차례로 재질문 | 200 needs_input, 생성 전 artifact_id 없음. 통과 |
| T-04 / R-04 / F-13 | 자동, 조건부 질문 키와 원본 비교, 특수문자·줄바꿈 치환 | 원본 항목과 일치하고 HTML에 안전하게 표시 | 성명과 서명자 두 곳에 이스케이프 적용, 줄바꿈 변환 확인. 통과 |
| T-03·T-10 / R-03 / F-06 | 자동, 연차에서 출장으로 전환·취소·지연 답변, 공백 메시지, HTML 업로드 | 답변 초기화와 잘못된 요청 거절 | 이전 이름 미사용, 취소 후 재개 차단, 공백 422, 업로드 405. 통과 |
| T-03 / R-03 / F-06·F-12 | 자동, 모의 Router로 신청자와 메일 후속 단계 제공 | 기입된 성명 생략, 후속 계획 보존 | 소속을 질문하고 초안 단계 유지. 통과 |
| T-02~T-04 / R-02~R-04 / F-11~F-14 | 자동, 임시 로컬 서버와 Chromium으로 연차 입력·종료일 정정·다운로드, 390px에서 서식 전환과 취소 | 전체 입력 폼 없이 한 가지씩 질문, 유효한 PDF | 선택지 클릭, 날짜 재질문, PDF 헤더, 모바일 가로 폭 확인. 통과 |

문서 검토 및 요청 범위 실행은 통과했다. 백엔드 테스트 5개 중 5개 통과, 프런트엔드 빌드와 별도 브라우저 검증도 통과했다. 재실행 가능한 백엔드 검증 코드는 `backend/tests/test_reports.py`에 있다. 단독 작성 경로에서는 생성 모델을 호출하지 않아 모델 품질 평가는 적용하지 않았다. 실제 외부 모델·Gmail 발송·DB 연결은 이번 검증 범위에서 제외했다. 전체 서식의 인쇄 배치는 육안 검수하지 않았다.
