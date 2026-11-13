import Head from "next/head";
import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import { Icon } from "@/components/Icons";
import { useAuth } from "@/context/AuthContext";
import { apiRequest, ApiError } from "@/lib/api";
import type { ProjectReport, Repository, RepositoryList, ReviewerOption } from "@/lib/types";

const score = (value: number | null) => value == null ? "—" : `${value.toFixed(2)}/100`;

export default function ReportsPage() {
  const { accessToken, loading, user } = useAuth();
  const [repositories, setRepositories] = useState<Repository[]>([]);
  const [selectedId, setSelectedId] = useState("");
  const [report, setReport] = useState<ProjectReport | null>(null);
  const [reviewers, setReviewers] = useState<ReviewerOption[]>([]);
  const [reviewerId, setReviewerId] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const selected = useMemo(() => repositories.find((item) => item.repository_id === selectedId) ?? null, [repositories, selectedId]);

  const loadRepositories = useCallback(async () => {
    if (!accessToken) return;
    const response = await apiRequest<RepositoryList>("/repositories?page_size=100&sort=updated_at&order=desc", {}, accessToken);
    const ready = response.items.filter((item) => ["ready", "completed"].includes(item.status));
    setRepositories(ready);
    setSelectedId((current) => current || ready[0]?.repository_id || "");
  }, [accessToken]);
  const loadReport = useCallback(async (repositoryId: string) => {
    if (!accessToken || !repositoryId) return;
    try { setReport(await apiRequest<ProjectReport>(`/reports/${repositoryId}`, {}, accessToken)); }
    catch (error) { if (error instanceof ApiError && error.status === 404) setReport(null); else setMessage(error instanceof Error ? error.message : "Report could not be loaded"); }
  }, [accessToken]);
  useEffect(() => { void loadRepositories().catch((error) => setMessage(error instanceof Error ? error.message : "Repositories could not be loaded")); }, [loadRepositories]);
  useEffect(() => { setMessage(""); setReport(null); void loadReport(selectedId); }, [selectedId, loadReport]);
  useEffect(() => {
    if (!accessToken || user?.role !== "developer") return;
    void apiRequest<{ items: ReviewerOption[] }>("/reviews/reviewers", {}, accessToken)
      .then((response) => { setReviewers(response.items); setReviewerId((current) => current || response.items[0]?.user_id || ""); })
      .catch((error) => setMessage(error instanceof Error ? error.message : "HR reviewers could not be loaded"));
  }, [accessToken, user?.role]);

  async function generate() {
    if (!selected || !accessToken || !reviewerId) return;
    setBusy(true); setMessage("");
    try { setReport(await apiRequest<ProjectReport>(`/reports/${selected.repository_id}/generate`, { method: "POST" }, accessToken)); }
    catch (error) { setMessage(error instanceof Error ? error.message : "Report could not be generated"); }
    finally { setBusy(false); }
  }
  async function submitForReview() {
    if (!selected || !accessToken) return;
    setBusy(true); setMessage("");
    try { setReport(await apiRequest<ProjectReport>(`/reports/${selected.repository_id}/submit`, { method: "POST", body: JSON.stringify({ reviewer_id: reviewerId }) }, accessToken)); }
    catch (error) { setMessage(error instanceof Error ? error.message : "Report could not be submitted for review"); }
    finally { setBusy(false); }
  }
  if (loading) return <main className="boot-screen"><span className="spinner" />Loading reports…</main>;
  return <><Head><title>Reports | Inspectra</title></Head><main className="report-page">
    <header className="analysis-header no-print"><div><Link href="/" className="back-button">← Back to repositories</Link><p className="eyebrow">Project report</p><h1>Evidence-bound project report</h1><p className="subtle">Generate a review-ready report from one saved analysis and its repository snapshot.</p></div><Icon name="shield" size={34} /></header>
    <section className="analysis-controls no-print"><label>Ready repository<select value={selectedId} onChange={(event) => setSelectedId(event.target.value)}><option value="">Select a repository</option>{repositories.map((repository) => <option key={repository.repository_id} value={repository.repository_id}>{repository.owner_name}/{repository.repository_name}</option>)}</select></label><button className="primary-button" disabled={!selected || busy} onClick={() => void generate()}>{busy ? "Generating…" : report ? "Generate new report" : "Generate report"}</button></section>
    {message && <div className="alert error">{message}</div>}
    {!selected && <section className="empty-state"><h3>No ready repositories</h3><p>Collect evidence and run an analysis before generating a report.</p></section>}
    {selected && !report && !busy && <section className="empty-state"><h3>No report yet</h3><p>Generate a report after the repository has an analysis.</p></section>}
    {report && <article className="project-report"><header><div><p className="eyebrow">Inspectra verification report</p><h2>{report.content.evidence.owner_name}/{report.content.evidence.repository_name}</h2><p>{report.summary}</p></div><div className="report-actions no-print"><span className={`report-status ${report.status}`}>{report.status.replaceAll("_", " ")}</span>{user?.role === "developer" && (["draft", "changes_requested"].includes(report.status) || (report.status === "submitted" && !report.assigned_reviewer)) && <><label className="reviewer-select">Send to HR reviewer<select value={reviewerId} onChange={(event) => setReviewerId(event.target.value)}><option value="">Select HR reviewer</option>{reviewers.map((reviewer) => <option key={reviewer.user_id} value={reviewer.user_id}>{reviewer.name} ({reviewer.email})</option>)}</select></label><button className="primary-button" disabled={busy || !reviewerId} onClick={() => void submitForReview()}>{report.status === "submitted" ? "Assign HR reviewer" : "Submit for HR review"}</button></>}{report.assigned_reviewer && <span className="assigned-reviewer">Assigned to: {report.assigned_reviewer}</span>}<button className="secondary-button" onClick={() => window.print()}>Print / Save PDF</button></div></header>
      {report.review_comment && <div className="review-comment"><strong>{report.status === "changes_requested" ? "Changes requested" : `Review by ${report.reviewed_by ?? "reviewer"}`}</strong><p>{report.review_comment}</p></div>}
      <section className="report-evidence"><div><span>Commit evidence</span><strong>{report.content.evidence.commit_sha?.slice(0, 12) ?? "Unavailable"}</strong></div><div><span>Default branch</span><strong>{report.content.evidence.default_branch ?? "Unavailable"}</strong></div><div><span>Risk level</span><strong>{report.content.scores.risk_level ?? "Unavailable"}</strong></div><div><span>Generated</span><strong>{report.generated_date ? new Date(report.generated_date).toLocaleDateString() : "Now"}</strong></div></section>
      <section><h3>Evaluation scores</h3><div className="report-score-grid"><div><span>Final</span><strong>{score(report.content.scores.final)}</strong></div><div><span>Contribution · 30%</span><strong>{score(report.content.scores.contribution)}</strong></div><div><span>Code quality · 40%</span><strong>{score(report.content.scores.code_quality)}</strong></div><div><span>Security · 30%</span><strong>{score(report.content.scores.security)}</strong></div></div></section>
      <section><h3>Findings and recommendations</h3>{report.content.findings.length ? <div className="report-findings">{report.content.findings.map((finding, index) => <article key={`${finding.title}-${index}`}><span className={`severity ${finding.severity}`}>{finding.severity}</span><div><strong>{finding.title}</strong><p>{finding.description}</p><p><b>Recommendation:</b> {finding.recommendation}</p></div></article>)}</div> : <p>No findings were recorded.</p>}</section>
      {report.content.explanation_comparison && <section><h3>Project explanation validation</h3><p className="report-quote">{report.content.explanation_comparison.explanation}</p>{report.content.explanation_comparison.results.map((item, index) => <p className="report-validation" key={`${item.statement}-${index}`}><b>{item.status.replaceAll("_", " ")}:</b> {item.statement} — {item.evidence}</p>)}</section>}
      <section><h3>Limitations</h3><ul>{report.content.limitations.map((item, index) => <li key={`${item}-${index}`}>{item}</li>)}</ul></section>
    </article>}
  </main></>;
}
