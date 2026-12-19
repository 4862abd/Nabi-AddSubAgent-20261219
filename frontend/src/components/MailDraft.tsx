import type { MailDraftData } from "../services/gmail";

export function MailDraft({ draft, sessionId }: { draft: MailDraftData; sessionId: string }) {
  const attachment = draft.attachment;
  return (
    <div className="gmail-draft">
      <h3>발송 내용 확인</h3>
      <dl>
        <dt>발신자</dt><dd>{draft.sender}</dd>
        <dt>수신자</dt><dd>{draft.to}</dd>
        <dt>제목</dt><dd>{draft.subject}</dd>
        <dt>첨부</dt>
        <dd>{attachment
          ? <a href={`/api/reports/${sessionId}/artifacts/${attachment.artifact_id}`} target="_blank" rel="noreferrer">
              {attachment.filename} ({attachment.size_bytes.toLocaleString()}바이트)
            </a>
          : "없음"}</dd>
      </dl>
      <p className="gmail-message-body">{draft.body}</p>
    </div>
  );
}
