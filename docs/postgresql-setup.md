# PostgreSQL 연결 환경

작성일: 2026-12-13. 추적: **R-17 → F-33 → S-01/M-09 → T-25**.

사용자 결정은 기존 PostgreSQL 서버에 연결, 실제 주소/계정은 루트 .env에 직접 입력, 우선 연결 환경만 구성이다. 테이블과 저장 대상은 미정이다. ChromaDB는 기존 규정 벡터 검색 용도로 유지한다. 대화/Task의 영구 복구나 PostgreSQL 저장을 자동으로 범위에 추가하지 않는다.

## 구현 파일

| 파일 | 역할 |
| --- | --- |
| backend/app/core/config.py | PG 환경 변수 로딩·형식 검증·비밀번호 비밀 필드 |
| backend/app/db/postgres.py | 필요한 설정 확인 후 명시 호출 시 연결, 사용 후 종료 |
| backend/requirements.txt | psycopg[binary] 의존성 |
| .env.example | 실제 값 없는 등록 예시 |
| .env | 사용자 로컬 설정, Git 제외. 비밀값을 출력하지 않음 |

## 입력과 결과 계약

| 환경 변수 | 설정 타입 | 필수/기본값 | 설명 |
| --- | --- | --- | --- |
| PGHOST | string 또는 None | 실제 연결 전 필수, 기본 주소 없음 | 기존 서버 호스트/IP |
| PGPORT | int | 기본 5432, 1~65535 | 실제 서버 포트로 수정 가능 |
| PGDATABASE | string 또는 None | 실제 연결 전 필수 | 기존 DB 이름, 자동 생성하지 않음 |
| PGUSER | string 또는 None | 실제 연결 전 필수 | 기존 계정, 자동 생성하지 않음 |
| PGPASSWORD | SecretStr 또는 None | 비밀번호 인증 시 필요, 빈 값 허용 | 문자열 표현/직렬화 제외, 원문 기록 없음 |
| PGSSLMODE | enum 또는 None | 실제 연결 전 명시 지정 필수 | 서버 요구에 맞는 SSL 정책 |
| PGSSLROOTCERT | string 또는 None | 서버 요구 시 지정 | CA 파일 절대 경로 |
| PGCONNECT_TIMEOUT | int | 기본 60초, 1 이상 | 연결 수립 대기 시간 |

비밀 외 문자열의 공백만 있는 값은 미입력으로 취급하고 비밀번호 공백은 보존한다. PGSSLMODE는 공백·대소문자를 정규화한다. PostgreSQLSettings를 DB 사용 시 검증하도록 분리하여 포트/SSL/시간 형식 오류가 기본 서버 시작을 막지 않도록 수정했다. /health/dbcheck는 설정 오류를 안내하고 실제 잘못된 입력과 비밀은 반환하지 않는다.

SSL 선택지는 `disable/allow/prefer/require/verify-ca/verify-full`이다. 서버 요구를 확인하여 지정한다. 암호화만 요구하는 모드와 인증서/호스트까지 확인하는 모드는 다르며, 서버 인증 정책을 임의로 낮추지 않는다. 실제 서버의 인증 방식·CA·네트워크 접근 허용과 호환성은 미확인이다. [PostgreSQL 연결 설정](https://www.postgresql.org/docs/current/libpq-connect.html)

## 연결 수명과 실패

`postgres_connection()`은 컨텍스트 관리자다. 호출하여 컨텍스트에 진입할 때만 설정을 검사하고 `psycopg.connect()`를 호출한다. 키·계정·접속 문자열을 로그/HTTP 응답/Shared State에 넣지 않는다. 반환하는 연결 객체도 Shared State에 저장하지 않는다.

필수 설정 누락은 `PostgreSQLConfigurationError`로 누락된 변수 이름만 안내한다. 실제 연결 실패는 `PostgreSQLConnectionError`의 일반 안내로 바꾸며 원래 서버/인증 오류를 외부에 노출하지 않는다. 프로그래밍 오류나 후속 업무 SQL 오류를 임의로 모두 연결 실패로 덮지 않는다.

컨텍스트 종료 시 연결을 닫고 자동 커밋하지 않는다. 연결 모듈 자체는 SQL을 실행하지 않는다. 새 /health/dbcheck 서비스가 이 모듈로 SELECT 1을 수행하며 초기 화면이 API를 호출한다. 상태 확인에만 연결 최대 3초·질의 3초 제한을 적용한다. 그 외 업무 SQL·테이블·저장/복구 정책은 미구현이다.

드라이버 설치는 `backend/.venv`에서 성공했으며 설치 관측 버전은 psycopg/psycopg-binary 3.3.10이다. 이는 서버 연결이나 실행 테스트 통과를 뜻하지 않는다. 설치 방식과 연결 수명은 [Psycopg 설치](https://www.psycopg.org/psycopg3/docs/basic/install.html), [연결 API](https://www.psycopg.org/psycopg3/docs/api/connections.html)를 참고했다. 서버 버전을 추정하거나 변경하지 않았다.

## 사용자 등록 절차

1. 프로젝트 루트 .env에서 위 항목을 기존 서버 값으로 입력한다. 비밀번호를 문서·채팅·프런트 .env에 넣지 않는다.
2. 서버의 SSL 모드/인증서 요구를 확인해 PGSSLMODE와 필요한 CA 경로를 입력한다.
3. 백엔드를 재시작하여 설정을 다시 읽는다. 설정 캐시는 프로세스 안에 유지된다.
4. 초기 화면의 DB 카드·DB 상태 새로고침 또는 /health/dbcheck로 확인한다. 기존 웹 서버 버튼의 /api/health는 별도 생존 확인이다. 안내만 작성했으며 직접 실행하지 않았다.

실제 DB 주소/비밀번호·연결 로그·테이블 데이터는 읽거나 출력하지 않았다. .env의 기존 값은 덮어쓰지 않았고 새 등록 항목만 추가했다.

## T-25 검증 계획과 단계 판정

| 사례 | 방법 | 기대 결과 | 실제 결과/판정 |
| --- | --- | --- | --- |
| 필수값 미입력 | 모의 설정으로 명시 연결 호출 | 누락된 이름 안내, DB 접근 전 중단 | 미실행 |
| 정상 접속·종료 | 사용자 계정 준비 후 연결 컨텍스트 사용 | 연결/종료 성공, 자동 SQL·커밋·DDL 없음 | 미실행 |
| 인증/SSL/네트워크 오류 | 합의한 환경에서 실패 조건 | 비밀 없는 일반 연결 오류 | 미실행 |
| 비밀 비노출 | 합성 비밀번호의 설정 repr/model_dump 확인 | 실제 비밀번호 미노출 | 미실행 |

자동/수동 연결 확인과 테스트는 사용자 기존 지시에 따라 모두 미실행이다. 설치와 파일 읽기 검토를 연결 테스트로 보고하지 않는다.

- 판정: **확인 필요**. 설정·드라이버·연결 모듈은 작성했으며 실제 접속은 미검증이다.
- 미정: 서버 주소·DB·계정·인증/SSL/CA·서버 버전은 사용자가 준비, 저장 대상·테이블은 추후 결정.
- 비적용: DB/계정 생성, DDL, 데이터 읽기/쓰기, 영구 대화 복구, Docker 서버 생성.
- 다음 작업: 사용자가 .env를 준비한 뒤 별도 요청 범위에서 실제 연결 또는 저장 계약을 진행한다.
