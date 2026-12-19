export type MailSummary = {
  message_id: string;
  subject: string;
  sender: string;
  received_at: string;
  snippet: string;
};

export type MailDetail = MailSummary & { body: string; attachment_names: string[] };
export type MailSearch = { search_id: string; items: MailSummary[] };
export type ComposeFields = { to: string; subject: string; body: string };
export type MailDraftData = ComposeFields & {
  draft_id: string;
  version: number;
  sender: string;
  attachment: { artifact_id: string; filename: string; size_bytes: number } | null;
};

export type MailDecision = {
  status: "sending" | "sent" | "cancelled" | "failed" | "unknown";
  message: string;
  message_id: string | null;
};

async function request<T>(path: string, data?: object): Promise<T> {
  const response = await fetch(`/api/gmail/${path}`, data ? {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  } : undefined);
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    const fallback = response.status === 422
      ? "메일 주소, 제목과 본문을 확인해 주세요."
      : `Gmail 요청에 실패했습니다. (HTTP ${response.status})`;
    throw new Error(typeof body?.detail === "string" ? body.detail : fallback);
  }
  return response.json() as Promise<T>;
}

export const getGmailStatus = () => request<{ oauth_configured: boolean }>("status");
export const searchGmail = (session_id: string, query: string) =>
  request<MailSearch>("search", { session_id, query });
export const readGmail = (session_id: string, search_id: string, message_id: string) =>
  request<MailDetail>("read", { session_id, search_id, message_id });
export const prepareGmail = (session_id: string, fields: ComposeFields, artifact_id?: string, previous?: MailDraftData) =>
  request<MailDraftData>("drafts", {
    session_id, ...fields, artifact_id, draft_id: previous?.draft_id, version: previous?.version,
  });
export const decideGmail = (session_id: string, draft: MailDraftData, decision: "send" | "cancel") =>
  request<MailDecision>("decision", { session_id, draft_id: draft.draft_id, version: draft.version, decision });
