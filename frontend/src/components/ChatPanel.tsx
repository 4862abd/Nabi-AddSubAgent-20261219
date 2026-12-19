import { useEffect, useMemo, useRef, useState } from "react";
import type { KeyboardEvent } from "react";

import { getChatHistory, getChatSessions, saveChatHistoryMessage, sendChatMessage, uploadPolicyDocument } from "../services/api";
import type { ChatAction } from "../services/api";
import type { ChatHistorySession } from "../types/api";
import type { MailDraftData } from "../services/gmail";
import { decideWorkflowMail } from "../services/workflow";
import type { ChatMessageResponse } from "../types/api";
import { ReportPanel } from "./ReportPanel";
import { WorkflowResult } from "./WorkflowPanel";
import "./ChatPanel.css";

type Message = {
  id: string;
  role: "user" | "assistant";
  content: string;
  response?: ChatMessageResponse;
};

const examples = [
  { label: "규정 검색", prompt: "연차 사용 규정을 찾아줘" },
  { label: "보고서 작성", prompt: "보고서 양식 선택" },
  { label: "메일 확인", prompt: "최근 받은 메일을 보여줘" },
];

export function ChatPanel() {
  const [sessionId, setSessionId] = useState(() => crypto.randomUUID());
  const [historyOwnerId] = useState(() => {
    const key = "nabi-chat-history-owner";
    const existing = sessionStorage.getItem(key);
    if (existing) return existing;
    const created = crypto.randomUUID();
    sessionStorage.setItem(key, created);
    return created;
  });
  const [messages, setMessages] = useState<Message[]>([]);
  const [historySessions, setHistorySessions] = useState<ChatHistorySession[]>([]);
  const [readOnly, setReadOnly] = useState(false);
  const [draft, setDraft] = useState("");
  const [policy, setPolicy] = useState("");
  const [busyText, setBusyText] = useState("");
  const [error, setError] = useState("");
  const [activeId, setActiveId] = useState("");
  const [draftKey, setDraftKey] = useState<string>();
  const log = useRef<HTMLDivElement>(null);
  const input = useRef<HTMLTextAreaElement>(null);
  const picker = useRef<HTMLSelectElement>(null);
  const busy = Boolean(busyText);
  const active = messages.find((item) => item.response?.message_id === activeId)?.response;
  const leave = active?.tasks.find((task) => task.kind === "leave_recommend" && task.status === "needs_input");
  const pending = active?.tasks.find((task) => task.kind === "report_generate" && task.status === "needs_input");
  const templateId = typeof pending?.result.template_id === "string" ? pending.result.template_id : undefined;
  const field = typeof pending?.result.next_field === "string" ? pending.result.next_field : undefined;
  const reports = useMemo(() => {
    const files = new Map<string, string>();
    for (const message of messages) {
      for (const task of message.response?.tasks ?? []) {
        const id = task.result.artifact_id;
        if (task.kind === "report_generate" && task.status === "completed" && typeof id === "string" && !files.has(id)) {
          files.set(id, (files.size + 1) + ". " + String(task.result.filename || "report.pdf"));
        }
      }
    }
    return files;
  }, [messages]);

  async function refreshHistorySessions() {
    try {
      setHistorySessions(await getChatSessions(historyOwnerId));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "이전 대화 목록을 불러오지 못했습니다.");
    }
  }

  useEffect(() => { void refreshHistorySessions(); }, [historyOwnerId]);

  useEffect(() => {
    const list = log.current;
    const last = list?.lastElementChild;
    if (list && last instanceof HTMLElement) list.scrollTop = last.offsetTop - 12;
    if (!busyText && field) input.current?.focus();
  }, [messages, busyText, field]);

  function append(role: Message["role"], content: string, response?: ChatMessageResponse) {
    const item = { id: crypto.randomUUID(), role, content, response };
    setMessages((current) => [...current, item]);
  }

  async function recordHistoryText(role: "user" | "assistant", content: string) {
    try {
      await saveChatHistoryMessage(historyOwnerId, sessionId, role, content);
      return true;
    } catch {
      setError("대화 기록을 저장하지 못했습니다. PostgreSQL 연결을 확인해 주세요.");
      return false;
    }
  }

  function startNewChat() {
    if (busy) return;
    setSessionId(crypto.randomUUID());
    setMessages([]);
    setActiveId("");
    setDraftKey(undefined);
    setDraft("");
    setPolicy("");
    setReadOnly(false);
    setError("");
  }

  async function openHistory(item: ChatHistorySession) {
    if (busy) return;
    setBusyText("이전 대화를 불러오는 중입니다…");
    setError("");
    try {
      const history = await getChatHistory(historyOwnerId, item.session_id);
      setSessionId(item.session_id);
      setMessages(history.map((message) => ({
        id: message.message_id,
        role: message.role,
        content: message.content,
      })));
      setActiveId("");
      setDraftKey(undefined);
      setDraft("");
      setReadOnly(true);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "이전 대화를 불러오지 못했습니다.");
    } finally {
      setBusyText("");
    }
  }

  async function run(progress: string, action: () => Promise<void>) {
    if (busy) return;
    setBusyText(progress);
    setError("");
    try { await action(); }
    catch (reason) { setError(reason instanceof Error ? reason.message : "처리에 실패했습니다. 다시 시도해 주세요."); }
    finally { setBusyText(""); }
  }

  function send(text: string, action?: ChatAction, selectedId = templateId) {
    const message = text.trim();
    if (!message || busy) return;
    const reply = action ?? (pending && field ? {
      reply_to: pending.task_id, answers: { [field]: message },
    } : leave ? { reply_to: leave.task_id } : undefined);
    if (!action || action.report_action) setDraft("");
    append("user", message);
    void run(action?.leave_action === "recommend" || action?.leave_action === "another"
      ? "달력에서 휴가 날짜를 찾고 있습니다…" : "요청을 처리하고 있습니다…", async () => {
      const result = await sendChatMessage(message, sessionId, selectedId, reply, historyOwnerId).catch((reason) => {
        if (!action) setDraft((current) => current || message);
        throw reason;
      });
      if (result.tasks.length || reply?.reply_to) setActiveId(result.message_id);
      if (result.status === "failed" && !reply) setDraft((current) => current || message);
      const waiting = result.tasks.find((step) => step.status === "waiting_approval");
      if (waiting) setDraftKey(String(waiting.result.draft_id) + "/" + String(waiting.result.version));
      // Keep prior search results on their original turn during the interview.
      const question = result.tasks.find((step) => step.kind === "report_generate" && step.status === "needs_input");
      append("assistant", result.content, pending && question ? { ...result, tasks: [question] } : result);
      if (result.history_saved === false) setError("요청은 처리됐지만 대화 기록을 저장하지 못했습니다.");
      void refreshHistorySessions();
    });
  }

  function decide(mail: MailDraftData, choice: "send" | "cancel") {
    void run("메일 처리 중…", async () => {
      const userText = choice === "send" ? "확인한 내용으로 발송" : "발송 취소";
      append("user", userText);
      await recordHistoryText("user", userText);
      const result = await decideWorkflowMail(sessionId, mail, choice);
      if (result.decision.status !== "sending") setDraftKey(undefined);
      const assistantText = result.summary || result.decision.message;
      append("assistant", assistantText);
      await recordHistoryText("assistant", assistantText);
      void refreshHistorySessions();
    });
  }

  function uploadPolicy(file: File) {
    void run("규정 PDF를 색인하고 있습니다…", async () => {
      const result = await uploadPolicyDocument(file, sessionId);
      setPolicy(file.name);
      const assistantText = file.name + " · " + result.page_count + "페이지를 검색할 수 있습니다.";
      append("assistant", assistantText);
      await recordHistoryText("assistant", assistantText);
      void refreshHistorySessions();
    });
  }

  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      send(draft);
    }
  }

  return <div className="chat-layout">
    <aside className="chat-history" aria-label="이전 대화">
      <div className="chat-history__heading">
        <h2>대화</h2>
        <button type="button" onClick={startNewChat} disabled={busy}>새 채팅</button>
      </div>
      <p className="chat-history__note">이 브라우저 탭에서 진행한 대화</p>
      <nav className="chat-history__list" aria-label="저장된 대화 목록">
        {historySessions.map((item) => <button
          type="button"
          className="chat-history__item"
          key={item.session_id}
          title={item.title}
          aria-current={readOnly && sessionId === item.session_id ? "page" : undefined}
          disabled={busy}
          onClick={() => void openHistory(item)}
        >
          <span>{item.title}</span>
          <small>{new Date(item.updated_at).toLocaleString("ko-KR", { dateStyle: "short", timeStyle: "short" })}</small>
        </button>)}
        {!historySessions.length && <p className="chat-history__empty">저장된 대화가 없습니다.</p>}
      </nav>
    </aside>
    <section className="chat-panel" aria-label="나비 업무 채팅">
    {readOnly && <p className="chat-history__readonly" role="status">
      이전 대화는 텍스트만 확인할 수 있습니다. 계속 대화하려면 새 채팅을 시작해 주세요.
    </p>}
    <div ref={log} className="chat-messages" role="log" aria-live="polite" aria-label="대화 내역">
      {!messages.length && !busy && <div className="chat-welcome">
        <h1>어떤 업무를 도와드릴까요?</h1>
        <p>규정 검색부터 보고서 작성, Gmail 발송까지 한 번에 요청할 수 있어요.</p>
        <div className="chat-buttons">{examples.map((example) =>
          <button className="secondary" key={example.label} onClick={() => {
            if (example.prompt === "보고서 양식 선택") {
              const select = picker.current;
              if (select && !select.disabled) {
                select.focus();
                select.showPicker?.();
              }
            } else { setDraft(example.prompt); input.current?.focus(); }
          }}>{example.label}</button>
        )}</div>
      </div>}
      {messages.map((item) => <article className={"chat-message chat-message--" + item.role} key={item.id}>
        <span className="chat-message__role">{item.role === "user" ? "나" : "나비"}</span>
        {item.response ? <WorkflowResult response={item.response} active={item.response.message_id === activeId}
          busy={busy} reports={reports} draftKey={draftKey} send={send} decide={decide} /> : <p>{item.content}</p>}
      </article>)}
      {busy && <p role="status">{busyText}</p>}
    </div>
    {!readOnly && <form className="chat-composer" onSubmit={(event) => { event.preventDefault(); send(draft); }}>
      <div className="chat-tools">
        <button type="button" className="secondary" disabled={busy || active?.tasks.some((step) => step.status === "needs_input")}
          onClick={() => send("휴가 추천", { leave_action: "recommend" })}>휴가 추천</button>
        <label>＋ 규정 PDF<input type="file" disabled={busy} accept=".pdf,application/pdf" onChange={(event) => {
          const file = event.target.files?.[0];
          if (file) uploadPolicy(file);
          event.target.value = "";
        }} /></label>
        <ReportPanel picker={picker} sessionId={sessionId} busy={busy} selectedId={templateId}
          onSelect={(item) => send(item.title + " 작성", { report_action: "select", reply_to: pending?.task_id }, item.template_id)}
          onCancel={pending ? () => send("보고서 작성 취소", { report_action: "cancel", reply_to: pending.task_id }) : undefined} />
        {policy && <span>{policy}</span>}
      </div>
      <textarea id="chat-input" aria-label="업무 요청" ref={input} value={draft} maxLength={4000} rows={3}
        onKeyDown={onKeyDown} onChange={(event) => setDraft(event.target.value)}
        placeholder={field ? "답변을 입력해 주세요 · " + field.replace("근무내역1_", "근무 ") : "업무를 요청하거나 위에서 보고서 양식을 선택해 주세요."} />
      <div className="chat-composer__footer">
        <span>{draft.length}/4000 · Enter 전송, Shift+Enter 줄바꿈</span>
        <button type="submit" disabled={busy || !draft.trim()}>전송</button>
      </div>
      {error && <p className="chat-panel__error" role="alert">{error}</p>}
    </form>}
    </section>
  </div>;
}
