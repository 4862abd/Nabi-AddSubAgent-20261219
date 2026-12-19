from argparse import ArgumentParser
from contextlib import contextmanager
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from google.auth.transport.requests import AuthorizedSession
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow


SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.send",
]
GMAIL_BASE = "https://gmail.googleapis.com/gmail/v1/users/me"
TOKEN_PATH = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".config") / "NabiChatbot" / "gmail-oauth.json"


def _verify_account(session: AuthorizedSession, account: str) -> None:
    response = session.get(f"{GMAIL_BASE}/profile", timeout=10, allow_redirects=False)
    response.raise_for_status()
    if response.json().get("emailAddress", "").casefold() != account.casefold():
        raise ValueError("Google OAuth에서 선택한 계정이 지정한 계정과 다릅니다.")


def registered_account() -> str:
    data = json.loads(TOKEN_PATH.read_text(encoding="utf-8"))
    account = data["account"]
    if not isinstance(account, str) or not account.strip():
        raise ValueError("등록된 Gmail 계정이 없습니다.")
    return account


@contextmanager
def gmail_session(expected_account: str):
    data = json.loads(TOKEN_PATH.read_text(encoding="utf-8"))
    if data["account"].casefold() != expected_account.casefold():
        raise ValueError("등록된 Gmail 계정이 변경되었습니다.")
    credentials = Credentials.from_authorized_user_info(data["credentials"], scopes=SCOPES)
    with AuthorizedSession(credentials, max_refresh_attempts=0, refresh_timeout=10) as session:
        _verify_account(session, data["account"])
        yield session, data["account"]


def enroll(client_json: Path, account: str) -> None:
    flow = InstalledAppFlow.from_client_secrets_file(
        str(client_json), SCOPES, autogenerate_code_verifier=True,
    )
    credentials = flow.run_local_server(
        host="127.0.0.1", port=0, prompt="consent", login_hint=account,
    )
    if not credentials.refresh_token or not set(SCOPES).issubset(credentials.granted_scopes or credentials.scopes or []):
        raise ValueError("메일 읽기·발송 권한과 갱신 토큰이 필요합니다.")
    with AuthorizedSession(credentials, max_refresh_attempts=0, refresh_timeout=10) as session:
        _verify_account(session, account)

    TOKEN_PATH.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = None
    try:
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=TOKEN_PATH.parent, delete=False,
        ) as temporary:
            temporary_path = Path(temporary.name)
            json.dump({"account": account, "credentials": json.loads(credentials.to_json())}, temporary)
        temporary_path.replace(TOKEN_PATH)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


if __name__ == "__main__":
    parser = ArgumentParser(description="Nabi에서 사용할 Gmail 계정을 Google OAuth로 연결합니다.")
    parser.add_argument("--client-json", required=True, type=Path)
    parser.add_argument("--account", required=True)
    options = parser.parse_args()
    try:
        enroll(options.client_json, options.account)
    except Exception as error:
        parser.exit(1, f"Google OAuth 연결 실패 ({type(error).__name__}). 데스크톱 OAuth 설정, 승인 범위와 계정을 확인하세요.\n")
    print("Google OAuth 연결 정보를 저장했습니다.")
