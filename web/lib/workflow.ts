export interface WorkflowRun {
  id: number;
  name: string;
  status: string;
  conclusion: string | null;
  html_url: string;
  created_at: string;
  updated_at: string;
  run_number: number;
  event: string;
  head_branch: string;
  display_title?: string;
}

export interface WorkflowResponse {
  repository: string;
  workflow: string;
  cron: string;
  run: WorkflowRun | null;
  error?: string;
}

export const PIPELINE_CRON = "0 0 * * *";
export const WORKFLOW_FILE = "render.yml";
