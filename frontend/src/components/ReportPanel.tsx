import { useEffect, useState, type Ref } from "react";

import { getReportTemplates } from "../services/api";
import type { ReportTemplateItem } from "../types/api";
import "./ReportPanel.css";

type ReportPanelProps = {
  picker: Ref<HTMLSelectElement>;
  sessionId: string;
  selectedId?: string;
  busy: boolean;
  onSelect: (template: ReportTemplateItem) => void;
  onCancel?: () => void;
};

export function ReportPanel({ picker, sessionId, selectedId, busy, onSelect, onCancel }: ReportPanelProps) {
  const [templates, setTemplates] = useState<ReportTemplateItem[]>();
  const [error, setError] = useState("");
  const [retry, setRetry] = useState(0);

  useEffect(() => {
    let active = true;
    setError("");
    getReportTemplates(sessionId).then((items) => {
      if (!active) return;
      if (items.length) setTemplates(items);
      else setError("사용할 보고서 양식이 없습니다.");
    }).catch(() => {
      if (active) setError("보고서 양식을 불러오지 못했습니다.");
    });
    return () => { active = false; };
  }, [sessionId, retry]);

  return <>
    {error ? <>
      <span role="alert" className="chat-panel__error">{error}</span>
      <button type="button" className="secondary" disabled={busy} onClick={() => setRetry(retry + 1)}>다시 불러오기</button>
    </> : <select ref={picker} id="template-choice" aria-label="보고서 양식 선택" disabled={busy || !templates}
      value={selectedId ?? ""} onChange={(event) => {
        const item = templates?.find((entry) => entry.template_id === event.target.value);
        if (item) onSelect(item);
      }}>
      <option value="" disabled>{templates ? "보고서 양식 선택" : "양식 불러오는 중…"}</option>
      {templates?.map((item) => <option key={item.template_id} value={item.template_id}>{item.title}</option>)}
    </select>}
    {onCancel && <button type="button" className="secondary" onClick={onCancel} disabled={busy}>작성 취소</button>}
  </>;
}
