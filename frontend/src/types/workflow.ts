export type WorkflowTaskView = {
  task_id: string;
  kind: string;
  arguments: Record<string, unknown>;
  depends_on: number[];
};

export type WorkflowStep = {
  task_id: string;
  kind: string;
  status: "completed" | "needs_input" | "waiting_approval" | "failed" | "blocked";
  result: Record<string, unknown>;
  message: string;
};

export type WorkflowResponse = {
  session_id: string;
  request_id: string;
  status: "completed" | "partial" | "needs_input" | "waiting_approval" | "failed";
  plan: WorkflowTaskView[];
  tasks: WorkflowStep[];
  summary: string;
  issues: string[];
};
