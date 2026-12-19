from argparse import ArgumentParser
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from google.auth.transport.requests import AuthorizedSession
from google.auth.exceptions import GoogleAuthError
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from requests.exceptions import RequestException


TOKEN_PATH = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".config") / "NabiChatbot" / "calendar-oauth.json"
SCOPES = ["https://www.googleapis.com/auth/calendar.events.owned.readonly"]
EVENTS = "https://www.googleapis.com/calendar/v3/calendars/primary/events"
KST = timezone(timedelta(hours=9))


class CalendarUnavailable(Exception):
    """A calendar problem that can be explained without disclosing event data."""


def enroll(client_json: Path | None) -> None:
    if client_json:
        flow = InstalledAppFlow.from_client_secrets_file(
            str(client_json), SCOPES, autogenerate_code_verifier=True,
        )
    else:
        # Reuse the desktop client registration, never the Gmail access or refresh token.
        path = TOKEN_PATH.with_name("gmail-oauth.json")
        client = json.loads(path.read_text(encoding="utf-8"))["credentials"]
        config = {"installed": {
            "client_id": client["client_id"], "client_secret": client["client_secret"],
            "auth_uri": "https://accounts.google.com/o/oauth2/v2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": ["http://localhost"],
        }}
        flow = InstalledAppFlow.from_client_config(config, SCOPES, autogenerate_code_verifier=True)
    credentials = flow.run_local_server(
        host="127.0.0.1", port=0, prompt="select_account consent", timeout_seconds=180,
        authorization_prompt_message="브라우저에서 달력 계정을 선택하고 읽기 권한을 허용해 주세요.",
    )
    granted = credentials.granted_scopes or credentials.scopes or []
    if not credentials.refresh_token or not set(SCOPES).issubset(granted):
        raise CalendarUnavailable("Google Calendar 읽기 권한을 확인해 주세요.")
    with AuthorizedSession(credentials, max_refresh_attempts=0, refresh_timeout=10) as session:
        session.get(EVENTS, params={"fields": "kind", "maxResults": 1},
                    timeout=10, allow_redirects=False).raise_for_status()

    TOKEN_PATH.parent.mkdir(parents=True, exist_ok=True)
    path = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=TOKEN_PATH.parent, delete=False) as temp:
            path = Path(temp.name)
            temp.write(credentials.to_json())
        path.replace(TOKEN_PATH)
    finally:
        if path is not None:
            path.unlink(missing_ok=True)


def _instant(value: dict) -> datetime:
    if "date" in value:
        return datetime.combine(date.fromisoformat(value["date"]), time.min, KST)
    timestamp = datetime.fromisoformat(value["dateTime"].replace("Z", "+00:00"))
    if timestamp.tzinfo is None:
        raise ValueError("Calendar timestamp has no time zone")
    return timestamp.astimezone(KST)


@dataclass
class CalendarDay:
    """A key in the calendar denotes an occupied date, even if it has no leave."""
    full_leave: bool = False
    unspecified: float = 0
    morning: float = 0
    afternoon: float = 0

    def add_leave(self, kind: str | None, part: str | None) -> None:
        if kind == "휴가":
            self.full_leave = True
        elif kind in {"반차", "반반차"}:
            amount = 0.5 if kind == "반차" else 0.25
            if part == "오전":
                self.morning = max(self.morning, amount)
            elif part == "오후":
                self.afternoon = max(self.afternoon, amount)
            else:
                self.unspecified = max(self.unspecified, amount)


def _leave_kind(event: dict) -> tuple[str | None, str | None]:
    title = event.get("summary") or ""
    # 반반차 also contains 반차. Match the most specific term first.
    kind = next((name for name in ("반반차", "반차", "휴가") if name in title), None)
    parts = [name for name in ("오전", "오후") if name in title]
    return kind, parts[0] if len(parts) == 1 else None


def calendar_days(start: date, end: date) -> dict[date, CalendarDay]:
    """Classify events in [start, end) without passing their titles to the workflow."""
    if not TOKEN_PATH.is_file():
        raise CalendarUnavailable("Google Calendar 연결이 필요합니다. README의 ‘휴가 추천’에서 읽기 권한을 등록해 주세요.")
    lower = datetime.combine(start, time.min, KST)
    upper = datetime.combine(end, time.min, KST)
    params = {
        "timeMin": lower.isoformat(), "timeMax": upper.isoformat(),
        "timeZone": "Asia/Seoul", "singleEvents": "true", "showDeleted": "false",
        "fields": "kind,nextPageToken,items(status,start,end,summary)", "maxResults": 2500,
    }
    occupied: dict[date, CalendarDay] = {}
    try:
        credentials = Credentials.from_authorized_user_file(str(TOKEN_PATH), scopes=SCOPES)
        with AuthorizedSession(credentials, max_refresh_attempts=0, refresh_timeout=10) as session:
            for _ in range(20):
                response = session.get(EVENTS, params=params, timeout=10, allow_redirects=False)
                if response.status_code in (401, 403):
                    raise CalendarUnavailable("Google Calendar API 사용 설정과 달력 읽기 권한을 확인해 주세요.")
                response.raise_for_status()
                data = response.json()
                if data.get("kind") != "calendar#events":
                    raise CalendarUnavailable("Google Calendar 응답을 확인할 수 없습니다.")
                for event in data.get("items", []):
                    if event.get("status") == "cancelled":
                        continue
                    begin, finish = _instant(event["start"]), _instant(event["end"])
                    kind, part = _leave_kind(event)
                    # The end of a timed or all-day Google event is exclusive.
                    day = max(start, begin.date())
                    stop = finish.date() if finish.time() == time.min else finish.date() + timedelta(days=1)
                    if begin == finish and lower <= begin < upper:
                        stop = begin.date() + timedelta(days=1)
                    while day < min(end, stop):
                        occupied.setdefault(day, CalendarDay()).add_leave(kind, part)
                        day += timedelta(days=1)
                if not data.get("nextPageToken"):
                    return occupied
                params["pageToken"] = data["nextPageToken"]
            raise CalendarUnavailable("일정이 너무 많아 90일 전체를 확인하지 못했습니다.")
    except (GoogleAuthError, RequestException, OSError, ValueError, TypeError, KeyError, AttributeError):
        raise CalendarUnavailable("Google Calendar를 조회하지 못했습니다. 연결 상태와 읽기 권한을 확인해 주세요.") from None


if __name__ == "__main__":
    parser = ArgumentParser(description="나비에서 사용할 Google Calendar를 읽기 전용으로 연결합니다.")
    parser.add_argument("--client-json", type=Path, help="생략하면 나비 Gmail에 등록한 데스크톱 앱을 사용합니다.")
    options = parser.parse_args()
    try:
        enroll(options.client_json)
    except Exception as error:
        parser.exit(1, f"달력 연결 실패 ({type(error).__name__}). Calendar API와 데스크톱 OAuth 설정을 확인하세요.\n")
    print("Google Calendar 읽기 권한을 확인하고 저장했습니다.")
