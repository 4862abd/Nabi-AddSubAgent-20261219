from base64 import b64decode, urlsafe_b64decode, urlsafe_b64encode
from contextlib import ExitStack
from datetime import datetime, timezone
from email.message import EmailMessage
from email.policy import SMTP
from hashlib import sha256
from html.parser import HTMLParser
from typing import Literal
from urllib.parse import quote

from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel

from app.integrations.oauth import GMAIL_BASE, gmail_session


class OutgoingAttachment(BaseModel):
    filename: str
    size_bytes: int
    sha256: str
    data_base64: str


class SendResult(BaseModel):
    status: Literal["sent", "rejected", "unavailable", "unknown"]
    message_id: str | None = None


server = FastMCP("Nabi Gmail OAuth 서버")
SUMMARY_FIELDS = "id,internalDate,snippet,payload(headers)"


def _get(session, path: str, params: dict) -> dict:
    response = session.get(f"{GMAIL_BASE}/{path}", params=params, timeout=10, allow_redirects=False)
    response.raise_for_status()
    return response.json()


def _summary(mail: dict) -> dict[str, str]:
    headers = {item["name"].lower(): item["value"] for item in mail.get("payload", {}).get("headers", [])}
    date_ms = mail.get("internalDate")
    received_at = datetime.fromtimestamp(int(date_ms) / 1000, tz=timezone.utc).isoformat() if date_ms else ""
    return {
        "message_id": mail["id"],
        "subject": headers.get("subject", ""),
        "sender": headers.get("from", ""),
        "received_at": received_at,
        "snippet": mail.get("snippet", ""),
    }


class _BodyText(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self.hidden: str | None = None

    def handle_starttag(self, tag, attrs) -> None:
        if tag in {"script", "style", "head"} and self.hidden is None:
            self.hidden = tag
        if tag == "br" and self.hidden is None:
            self.parts.append("\n")

    def handle_endtag(self, tag) -> None:
        if self.hidden == tag:
            self.hidden = None
        if tag in {"p", "div", "li", "tr"} and self.hidden is None:
            self.parts.append("\n")

    def handle_data(self, data) -> None:
        if self.hidden is None:
            self.parts.append(data)


def _read_text_parts(part: dict, plain: list[str], html: list[str], attachments: list[str]) -> None:
    headers = {item["name"].lower(): item["value"] for item in part.get("headers", [])}
    disposition = headers.get("content-disposition", "").lower()
    if part.get("filename") or disposition.startswith("attachment"):
        if not disposition.startswith("inline"):
            attachments.append(part.get("filename") or "이름 없는 첨부 파일")
        return
    mime = part.get("mimeType", "")
    data = part.get("body", {}).get("data")
    if data and mime in {"text/plain", "text/html"}:
        header = EmailMessage()
        header["Content-Type"] = headers.get("content-type", mime)
        raw = urlsafe_b64decode(data + "=" * (-len(data) % 4))
        try:
            content = raw.decode(header.get_content_charset() or "utf-8", errors="replace")
        except LookupError:
            content = raw.decode("utf-8", errors="replace")
        (plain if mime == "text/plain" else html).append(content)
    for child in part.get("parts", []):
        _read_text_parts(child, plain, html, attachments)


@server.tool()
def search_mail(query: str, expected_account: str) -> dict[str, list[dict[str, str]]]:
    try:
        with gmail_session(expected_account) as (session, _):
            result = _get(session, "messages", {"q": query, "maxResults": 10})
            items = [
                _summary(_get(session, f"messages/{quote(item['id'], safe='')}", {
                    "format": "metadata",
                    "metadataHeaders": ["From", "Subject"],
                    "fields": SUMMARY_FIELDS,
                }))
                for item in result.get("messages", [])
            ]
            return {"items": items}
    except Exception:
        raise RuntimeError("Google OAuth 또는 Gmail 검색 처리에 실패했습니다.") from None


@server.tool()
def read_mail(message_id: str, expected_account: str) -> dict[str, str | list[str]]:
    try:
        with gmail_session(expected_account) as (session, _):
            mail = _get(session, f"messages/{quote(message_id, safe='')}", {"format": "full"})
        plain: list[str] = []
        html: list[str] = []
        attachments: list[str] = []
        _read_text_parts(mail.get("payload", {}), plain, html, attachments)
        parser = _BodyText()
        if not plain:
            parser.feed("\n".join(html))
            parser.close()
        return {**_summary(mail), "attachment_names": attachments, "body": "\n".join(plain) if plain else "".join(parser.parts).strip()}
    except Exception:
        raise RuntimeError("Google OAuth 또는 Gmail 본문 조회에 실패했습니다.") from None


@server.tool()
def send_mail(
    to: str, subject: str, body: str, expected_account: str, attachment: OutgoingAttachment | None = None,
) -> SendResult:
    with ExitStack() as stack:
        try:
            session, account = stack.enter_context(gmail_session(expected_account))
            mail = EmailMessage(policy=SMTP)
            mail["From"] = account
            mail["To"] = to
            mail["Subject"] = subject
            mail.set_content(body)
            if attachment is not None:
                pdf = b64decode(attachment.data_base64, validate=True)
                if len(pdf) != attachment.size_bytes or sha256(pdf).hexdigest() != attachment.sha256:
                    return SendResult(status="rejected")
                mail.add_attachment(pdf, maintype="application", subtype="pdf", filename=attachment.filename)
            raw = urlsafe_b64encode(mail.as_bytes()).decode("ascii")
        except Exception:
            return SendResult(status="unavailable")

        try:
            response = session.post(
                f"{GMAIL_BASE}/messages/send", json={"raw": raw}, timeout=20, allow_redirects=False,
            )
            if response.status_code in {400, 401, 403, 404, 413, 429}:
                return SendResult(status="rejected")
            if response.ok and response.status_code < 300:
                message_id = response.json().get("id")
                if isinstance(message_id, str) and message_id:
                    return SendResult(status="sent", message_id=message_id)
        except Exception:
            return SendResult(status="unknown")
    return SendResult(status="unknown")


if __name__ == "__main__":
    server.run(transport="stdio")
