export interface HealthResponse {
  status: 'ok';
  service: string;
  stage: 1;
}

export type DatabaseStatusCode =
  | 'connected'
  | 'not_configured'
  | 'configuration_error'
  | 'not_initialized'
  | 'unavailable';

export interface DatabaseStatus {
  status: DatabaseStatusCode;
  message: string;
}

export interface DatabaseCheckResponse {
  status: 'ok' | 'degraded';
  postgresql: DatabaseStatus;
  chromadb: DatabaseStatus;
}
export type ChatMessageResponse = import("./workflow").WorkflowResponse & {
  message_id: string;
  session_id: string;
  role: "assistant";
  content: string;
  created_at: string;
  stage: "workflow";
  citations: { source_name: string; title: string; heading: string; excerpt: string }[];
  history_saved?: boolean | null;
};

export interface ChatHistorySession {
  session_id: string;
  title: string;
  created_at: string;
  updated_at: string;
  message_count: number;
}

export interface ChatHistoryMessage {
  message_id: string;
  role: "user" | "assistant";
  content: string;
  created_at: string;
}

export interface PolicyDocumentResponse {
  session_id: string;
  document_id: string;
  title: string;
  chunk_count: number;
  page_count: number;
}

export interface ReportTemplateItem {
  template_id: string;
  filename: string;
  title: string;
  fields: string[];
  required_fields: string[];
}
export interface ReportTemplateListResponse {
  session_id: string;
  templates: ReportTemplateItem[];
}
export interface GenerateReportResponse {
  status: "ready" | "not_ready" | "needs_input";
  message: string;
  missing_fields: string[];
  artifact_id?: string | null;
  download_url?: string | null;
}
