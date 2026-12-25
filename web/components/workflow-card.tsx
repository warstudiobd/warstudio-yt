import { formatDateTime, safeExternalUrl } from "@/lib/videos";
import type { WorkflowResponse } from "@/lib/workflow";
import { CheckIcon, ClockIcon, GithubIcon, RefreshIcon, SpinnerIcon, XIcon } from "./icons";

function runTone(run: WorkflowResponse["run"]): "success" | "danger" | "pending" | "neutral" {
  if (!run) return "neutral";
  if (run.conclusion === "success") return "success";
  if (run.conclusion === "failure" || run.conclusion === "cancelled" || run.conclusion === "timed_out") return "danger";
  if (run.status === "in_progress" || run.status === "queued" || run.status === "waiting") return "pending";
  return "neutral";
}

export function WorkflowCard({
  data,
  loading,
  error,
  onRetry,
}: {
  data: WorkflowResponse | null;
  loading: boolean;
  error: string | null;
  onRetry: () => void;
}) {
  const run = data?.run ?? null;
  const tone = runTone(run);
  const runUrl = safeExternalUrl(run?.html_url ?? null);
  const label = run?.conclusion ?? run?.status ?? "No runs yet";
  return (
    <article className="workflow-card">
      <div className="workflow-header">
        <div className="workflow-title"><GithubIcon /><div><span className="eyebrow">Automation</span><h2>GitHub Actions</h2></div></div>
        <button className="icon-button" type="button" onClick={onRetry} aria-label="Refresh GitHub Actions status" title="Refresh status">
          {loading ? <SpinnerIcon className="spin" /> : <RefreshIcon />}
        </button>
      </div>
      <div className="workflow-body">
        {error ? (
          <div className="workflow-unavailable">
            <span className="workflow-status-icon neutral"><XIcon /></span>
            <div><strong>Actions status unavailable</strong><p>{error}</p></div>
          </div>
        ) : loading ? (
          <div className="workflow-unavailable"><SpinnerIcon className="spin workflow-spinner" /><div><strong>Checking the latest run…</strong><p>Connecting to the pipeline monitor.</p></div></div>
        ) : run ? (
          <>
            <div className="workflow-run-row">
              <span className={`workflow-status-icon ${tone}`}>{tone === "success" ? <CheckIcon /> : tone === "pending" ? <SpinnerIcon className="spin" /> : <XIcon />}</span>
              <div><span className="workflow-run-label">Last run · #{run.run_number}</span><strong className="workflow-run-status">{label}</strong></div>
              {runUrl ? <a className="workflow-link" href={runUrl} target="_blank" rel="noreferrer noopener" aria-label="Open GitHub Actions run">↗</a> : null}
            </div>
            <dl className="workflow-facts">
              <div><dt>Updated</dt><dd>{formatDateTime(run.updated_at)}</dd></div>
              <div><dt>Branch</dt><dd className="truncate" title={run.head_branch}>{run.head_branch || "—"}</dd></div>
              <div><dt>Trigger</dt><dd>{run.event}</dd></div>
            </dl>
          </>
        ) : (
          <div className="workflow-unavailable"><span className="workflow-status-icon neutral"><GithubIcon /></span><div><strong>এখনো কোনো run নেই</strong><p>প্রথম workflow run শেষ হলে এখানে সময় ও status দেখা যাবে।</p></div></div>
        )}
      </div>
      <div className="workflow-schedule"><ClockIcon /><span><strong>Daily schedule</strong><span>00:00 UTC · <code>{data?.cron ?? "0 0 * * *"}</code></span></span><span className="schedule-badge">cron</span></div>
    </article>
  );
}
