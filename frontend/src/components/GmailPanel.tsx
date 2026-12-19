import { useEffect, useState } from "react";
import type { FormEvent } from "react";

import { decideGmail, getGmailStatus, prepareGmail, readGmail, searchGmail } from "../services/gmail";
import type { ComposeFields, MailDecision, MailDetail, MailDraftData, MailSearch } from "../services/gmail";
import { MailDraft } from "./MailDraft";
import "./GmailPanel.css";

const emptyFields: ComposeFields = { to: "", subject: "", body: "" };

function errorMessage(error: unknown) {
  return error instanceof Error ? error.message : "Gmail 요청을 처리하지 못했습니다.";
}

export function GmailPanel({ sessionId, reportArtifactId }: { sessionId: string; reportArtifactId?: string }) {
  const [configured, setConfigured] = useState<boolean>();
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<MailSearch>();
  const [selected, setSelected] = useState<MailDetail>();
  const [mailBusy, setMailBusy] = useState(false);
  const [mailError, setMailError] = useState("");
  const [fields, setFields] = useState(emptyFields);
  const [includeReport, setIncludeReport] = useState(false);
  const [draft, setDraft] = useState<MailDraftData>();
  const [editing, setEditing] = useState(false);
  const [result, setResult] = useState<MailDecision>();
  const [draftBusy, setDraftBusy] = useState(false);
  const [draftError, setDraftError] = useState("");

  async function refreshStatus() {
    try {
      setConfigured((await getGmailStatus()).oauth_configured);
    } catch {
      setConfigured(undefined);
    }
  }

  useEffect(() => { void refreshStatus(); }, []);

  async function search(event: FormEvent) {
    event.preventDefault();
    setMailError("");
    setMailBusy(true);
    setResults(undefined);
    setSelected(undefined);
    try {
      setResults(await searchGmail(sessionId, query.trim()));
    } catch (error) {
      setMailError(errorMessage(error));
    } finally {
      setMailBusy(false);
    }
  }

  async function openMessage(messageId: string) {
    if (!results || mailBusy) return;
    setMailError("");
    setSelected(undefined);
    setMailBusy(true);
    try {
      setSelected(await readGmail(sessionId, results.search_id, messageId));
    } catch (error) {
      setMailError(errorMessage(error));
    } finally {
      setMailBusy(false);
    }
  }

  async function saveDraft(event: FormEvent) {
    event.preventDefault();
    setDraftBusy(true);
    setDraftError("");
    try {
      setDraft(await prepareGmail(sessionId, fields, includeReport ? reportArtifactId : undefined, draft));
      setEditing(false);
    } catch (error) {
      setDraftError(errorMessage(error));
    } finally {
      setDraftBusy(false);
    }
  }

  async function decide(decision: "send" | "cancel") {
    if (!draft || draftBusy) return;
    setDraftBusy(true);
    setDraftError("");
    try {
      setResult(await decideGmail(sessionId, draft, decision));
    } catch (error) {
      setDraftError(errorMessage(error));
    } finally {
      setDraftBusy(false);
    }
  }

  function editDraft() {
    if (!draft) return;
    setFields({ to: draft.to, subject: draft.subject, body: draft.body });
    setIncludeReport(Boolean(draft.attachment));
    setDraftError("");
    setEditing(true);
  }

  function startDraft() {
    setDraft(undefined);
    setResult(undefined);
    setFields(emptyFields);
    setIncludeReport(false);
    setDraftError("");
  }

  return (
    <section className="gmail-panel" aria-labelledby="gmail-title">
      <h2 id="gmail-title">Gmail</h2>
      <div className="gmail-actions">
        <span role="status">{configured === true ? "Google OAuth 등록됨"
          : configured === false ? "Google OAuth 연결이 필요합니다." : "Google OAuth 등록 상태를 확인할 수 없습니다."}</span>
        <button type="button" onClick={() => void refreshStatus()}>등록 상태 확인</button>
      </div>
      <section className="gmail-section" aria-labelledby="gmail-search-title">
        <h3 id="gmail-search-title">메일 검색</h3>
        <form className="gmail-actions" onSubmit={search}>
          <label>검색어 <input value={query} onChange={(event) => setQuery(event.target.value)} maxLength={500} required /></label>
          <button disabled={mailBusy || configured !== true || !query.trim()}>검색</button>
        </form>
        {mailBusy && <p role="status">Gmail에 요청 중입니다.</p>}
        {mailError && <p role="alert">{mailError}</p>}
        {results && results.items.length === 0 && <p>검색 결과가 없습니다.</p>}
        {results && results.items.length > 0 && <ul className="gmail-results">
          {results.items.map((item) => <li key={item.message_id}>
            <button type="button" disabled={mailBusy} onClick={() => void openMessage(item.message_id)}>
              {item.subject || "(제목 없음)"}
            </button>
            <small>{[item.sender, item.received_at].filter(Boolean).join(" · ")}</small>
            {item.snippet && <span>{item.snippet}</span>}
          </li>)}
        </ul>}
        {selected && <article className="gmail-draft" aria-label="선택한 메일">
          <h4>{selected.subject || "(제목 없음)"}</h4>
          <p>{selected.sender}</p>
          <p className="gmail-message-body">{selected.body || "표시할 본문 텍스트가 없습니다."}</p>
        </article>}
      </section>
      <section className="gmail-section" aria-labelledby="gmail-compose-title">
        <h3 id="gmail-compose-title">메일 작성</h3>
        {(!draft || editing) && <form className="gmail-compose" onSubmit={saveDraft}>
          <label>수신자 <input type="email" value={fields.to} onChange={(event) => setFields({ ...fields, to: event.target.value })} required /></label>
          <label>제목 <input value={fields.subject} onChange={(event) => setFields({ ...fields, subject: event.target.value })} maxLength={200} required /></label>
          <label>본문 <textarea rows={5} value={fields.body} onChange={(event) => setFields({ ...fields, body: event.target.value })} maxLength={4000} required /></label>
          {reportArtifactId && <label className="gmail-checkbox">
            <input type="checkbox" checked={includeReport} onChange={(event) => setIncludeReport(event.target.checked)} />
            이 화면에서 마지막으로 만든 보고서 PDF 첨부
          </label>}
          <div className="gmail-actions">
            <button disabled={draftBusy || configured !== true}>초안 확인</button>
            {editing && <button type="button" disabled={draftBusy} onClick={() => { setEditing(false); setDraftError(""); }}>수정 취소</button>}
          </div>
        </form>}
        {draft && !editing && <>
          <MailDraft draft={draft} sessionId={sessionId} />
          <div className="gmail-actions">
            {(!result || result.status === "sending") ? <>
              <button type="button" disabled={draftBusy || configured !== true}
                onClick={() => void decide("send")}>{result?.status === "sending" ? "발송 결과 확인" : "확인 후 Gmail 발송"}</button>
              <button type="button" disabled={draftBusy || Boolean(result)} onClick={editDraft}>수정</button>
              <button type="button" disabled={draftBusy || Boolean(result)} onClick={() => void decide("cancel")}>발송 취소</button>
            </> : <button type="button" onClick={startDraft}>새 메일 작성</button>}
          </div>
        </>}
        {draftBusy && <p role="status">메일 요청을 처리하는 중입니다.</p>}
        {result && <p role="status">{result.message} {result.message_id && `메시지 ID ${result.message_id}`}</p>}
        {draftError && <p role="alert">{draftError}</p>}
      </section>
    </section>
  );
}
