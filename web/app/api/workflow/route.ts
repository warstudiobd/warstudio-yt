import { NextResponse } from "next/server";
import { PIPELINE_CRON, WORKFLOW_FILE, type WorkflowResponse, type WorkflowRun } from "@/lib/workflow";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const REPOSITORY_PATTERN = /^[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+$/;
const DEFAULT_REPOSITORY = "warstudiobd/warstudio-yt";

function failure(repository: string, message: string, status = 502): NextResponse<WorkflowResponse> {
  return NextResponse.json(
    { repository, workflow: WORKFLOW_FILE, cron: PIPELINE_CRON, run: null, error: message },
    { status, headers: { "Cache-Control": "no-store" } },
  );
}

function isWorkflowRun(value: unknown): value is WorkflowRun {
  if (!value || typeof value !== "object") return false;
  const run = value as Record<string, unknown>;
  return (
    typeof run.id === "number" &&
    typeof run.status === "string" &&
    typeof run.html_url === "string" &&
    typeof run.created_at === "string" &&
    typeof run.updated_at === "string"
  );
}

export async function GET(): Promise<NextResponse<WorkflowResponse>> {
  const repository = process.env.GITHUB_REPOSITORY?.trim() || DEFAULT_REPOSITORY;
  if (!REPOSITORY_PATTERN.test(repository)) {
    return failure(repository, "GITHUB_REPOSITORY must use the owner/repository format.", 500);
  }

  const headers: HeadersInit = {
    Accept: "application/vnd.github+json",
    "User-Agent": "warstudio-yt-dashboard",
    "X-GitHub-Api-Version": "2022-11-28",
  };
  const token = process.env.GITHUB_TOKEN?.trim();
  if (token) headers.Authorization = `Bearer ${token}`;

  const endpoint = `https://api.github.com/repos/${repository}/actions/workflows/${WORKFLOW_FILE}/runs?per_page=1`;
  try {
    const response = await fetch(endpoint, {
      headers,
      cache: "no-store",
      signal: AbortSignal.timeout(8000),
    });
    const payload = (await response.json().catch(() => null)) as unknown;
    if (!response.ok) {
      const message = response.status === 404
        ? "Workflow not found. Check GITHUB_REPOSITORY, or add a server-only GITHUB_TOKEN for a private repository."
        : response.status === 403
          ? "GitHub API rate limit or access denied. Try again later or add a server-only GITHUB_TOKEN."
          : `GitHub Actions lookup failed (HTTP ${response.status}).`;
      return failure(repository, message, response.status === 404 ? 404 : 502);
    }
    const runs = payload && typeof payload === "object" && "workflow_runs" in payload
      ? (payload as { workflow_runs?: unknown }).workflow_runs
      : null;
    const run = Array.isArray(runs) && isWorkflowRun(runs[0]) ? runs[0] : null;
    return NextResponse.json(
      { repository, workflow: WORKFLOW_FILE, cron: PIPELINE_CRON, run },
      { headers: { "Cache-Control": "no-store" } },
    );
  } catch {
    return failure(repository, "GitHub Actions is unreachable right now. Check connectivity and try again.");
  }
}
