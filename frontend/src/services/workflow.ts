import type { WorkflowResponse } from "../types/workflow";
import type { MailDraftData } from "./gmail";

export type WorkflowApprovalResponse = {
  decision: {
    status: "sending" | "sent" | "cancelled" | "failed" | "unknown";
    message: string;
    message_id: string | null;
  };
  summary: string;
  status: "completed" | "partial" | "cancelled" | "unknown";
  issues: string[];
};

export async function submitWorkflowRequest(sessionId: string, text: string, templateId?: string): Promise<WorkflowResponse> {
  const response = await fetch("/api/workflow/requests", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ session_id: sessionId, text, template_id: templateId }),
  });
  const payload = await response.json().catch(() => null);
  if (!response.ok) {
    throw new Error(typeof payload?.detail === "string" ? payload.detail : `업무 요청 실패 (HTTP ${response.status})`);
  }
  return payload as WorkflowResponse;
}

export async function decideWorkflowMail(
  sessionId: string,
  draft: MailDraftData,
  decision: "send" | "cancel",
): Promise<WorkflowApprovalResponse> {
  const response = await fetch("/api/workflow/approvals", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      session_id: sessionId,
      draft_id: draft.draft_id,
      version: draft.version,
      expected_artifact_id: draft.attachment?.artifact_id ?? null,
      decision,
    }),
  });
  const payload = await response.json().catch(() => null);
  if (!response.ok) {
    throw new Error(typeof payload?.detail === "string" ? payload.detail : `메일 승인 실패 (HTTP ${response.status})`);
  }
  return payload as WorkflowApprovalResponse;
}
