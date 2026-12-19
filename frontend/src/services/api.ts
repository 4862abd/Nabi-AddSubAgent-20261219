import type { DatabaseCheckResponse, DatabaseStatus, GenerateReportResponse, HealthResponse, PolicyDocumentResponse, ReportTemplateItem, ReportTemplateListResponse } from '../types/api';

export async function getHealth(): Promise<HealthResponse> {
  const response = await fetch('/api/health', {
    headers: { Accept: 'application/json' },
    signal: AbortSignal.timeout(5000),
  });

  if (!response.ok) {
    throw new Error(`서버 상태를 확인할 수 없습니다. (HTTP ${response.status})`);
  }

  const result: unknown = await response.json();
  if (
    typeof result !== 'object' || result === null ||
    !('status' in result) || result.status !== 'ok' ||
    !('service' in result) || typeof result.service !== 'string' ||
    !('stage' in result) || result.stage !== 1
  ) {
    throw new Error('서버 상태 응답 형식이 예상과 다릅니다.');
  }

  return { status: 'ok', service: result.service, stage: 1 };
}


function isDatabaseStatus(value: unknown): value is DatabaseStatus {
  if (typeof value !== 'object' || value === null) return false;
  if (!('message' in value) || typeof value.message !== 'string') return false;
  if (!('status' in value)) return false;
  return value.status === 'connected' || value.status === 'not_configured'
    || value.status === 'configuration_error' || value.status === 'not_initialized'
    || value.status === 'unavailable';
}

async function requestDatabaseStatus(): Promise<DatabaseCheckResponse> {
  const response = await fetch('/health/dbcheck', {
    headers: { Accept: 'application/json' },
    signal: AbortSignal.timeout(15000),
  });
  if (!response.ok) {
    throw new Error(`DB 상태 확인 API에 연결하지 못했습니다. (HTTP ${response.status})`);
  }
  const result: unknown = await response.json();
  if (
    typeof result !== 'object' || result === null ||
    !('status' in result) || (result.status !== 'ok' && result.status !== 'degraded') ||
    !('postgresql' in result) || !isDatabaseStatus(result.postgresql) ||
    !('chromadb' in result) || !isDatabaseStatus(result.chromadb)
  ) {
    throw new Error('DB 상태 응답 형식이 예상과 다릅니다.');
  }
  return { status: result.status, postgresql: result.postgresql, chromadb: result.chromadb };
}

// Share only an in-flight request, including React development remounts.
// Manual refresh after completion always starts a new request.
let databaseRequest: Promise<DatabaseCheckResponse> | undefined;

export function getDatabaseStatus(): Promise<DatabaseCheckResponse> {
  if (!databaseRequest) {
    databaseRequest = requestDatabaseStatus().finally(() => { databaseRequest = undefined; });
  }
  return databaseRequest;
}
export interface ChatAction {
  leave_action?: "recommend" | "accept" | "another" | "cancel";
  report_action?: "select" | "cancel";
  mail_pdf_id?: string | null;
  selection?: { search_id: string; message_id: string };
  reply_to?: string;
  answers?: Record<string, string>;
  revision?: { draft_id: string; version: number; to: string; subject: string; body: string; keep_attachment: boolean };
}

export async function sendChatMessage(
  message: string, sessionId: string, templateId?: string, action?: ChatAction, historyOwnerId?: string,
): Promise<import("../types/api").ChatMessageResponse> {
  const response = await fetch("/api/chat/messages", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      message, session_id: sessionId, template_id: templateId,
      history_owner_id: historyOwnerId, ...action,
    }),
  });
  const result = await response.json().catch(() => null);
  if (!response.ok || !result) {
    throw new Error(typeof result?.detail === "string" ? result.detail : "업무 요청을 처리하지 못했습니다. 서버 상태를 확인해 주세요.");
  }
  return result;
}

export async function getChatSessions(ownerId: string): Promise<import("../types/api").ChatHistorySession[]> {
  const response = await fetch(`/api/chat/sessions?owner_id=${encodeURIComponent(ownerId)}`);
  const result = await response.json().catch(() => null);
  if (!response.ok || !result) {
    throw new Error(typeof result?.detail === "string" ? result.detail : "이전 대화 목록을 불러오지 못했습니다.");
  }
  return result.sessions as import("../types/api").ChatHistorySession[];
}

export async function getChatHistory(
  ownerId: string, sessionId: string,
): Promise<import("../types/api").ChatHistoryMessage[]> {
  const response = await fetch(
    `/api/chat/sessions/${encodeURIComponent(sessionId)}/messages?owner_id=${encodeURIComponent(ownerId)}`,
  );
  const result = await response.json().catch(() => null);
  if (!response.ok || !result) {
    throw new Error(typeof result?.detail === "string" ? result.detail : "이전 대화를 불러오지 못했습니다.");
  }
  return result.messages as import("../types/api").ChatHistoryMessage[];
}

export async function saveChatHistoryMessage(
  ownerId: string, sessionId: string, role: "user" | "assistant", content: string,
): Promise<void> {
  const response = await fetch(`/api/chat/sessions/${encodeURIComponent(sessionId)}/messages`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ owner_id: ownerId, role, content }),
  });
  if (!response.ok) {
    const result = await response.json().catch(() => null);
    throw new Error(typeof result?.detail === "string" ? result.detail : "대화 기록을 저장하지 못했습니다.");
  }
}

export async function uploadPolicyDocument(file: File, sessionId: string): Promise<PolicyDocumentResponse> {
  const form = new FormData();
  form.append("session_id", sessionId);
  form.append("file", file);
  const response = await fetch("/api/policies/documents", { method: "POST", body: form });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(typeof body.detail === "string" ? body.detail : `규정 업로드 실패 (HTTP ${response.status})`);
  }
  return (await response.json()) as PolicyDocumentResponse;
}

export async function getReportTemplates(sessionId: string): Promise<ReportTemplateItem[]> {
  const response = await fetch(`/api/reports/templates?session_id=${encodeURIComponent(sessionId)}`);
  if (!response.ok) throw new Error(`템플릿 목록을 가져오지 못했습니다. (HTTP ${response.status})`);
  const result = (await response.json()) as ReportTemplateListResponse;
  return result.templates;
}

export async function generateReport(
  sessionId: string,
  values: Record<string, string>,
  templateId: string,
): Promise<GenerateReportResponse> {
  const response = await fetch("/api/reports/generate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ session_id: sessionId, template_id: templateId, values }),
  });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(typeof body.detail === "string" ? body.detail : `보고서 작성 실패 (HTTP ${response.status})`);
  }
  return (await response.json()) as GenerateReportResponse;
}
