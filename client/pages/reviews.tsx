import Head from "next/head";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { Icon } from "@/components/Icons";
import { useAuth } from "@/context/AuthContext";
import { apiRequest } from "@/lib/api";
import type { ReviewReport } from "@/lib/types";

const score = (value: number | null) => value == null ? "—" : `${value.toFixed(2)}/100`;

export default function ReviewsPage() {
  const { accessToken, loading, user } = useAuth();
  const [queue, setQueue] = useState<ReviewReport[]>([]);
  const [selected, setSelected] = useState<ReviewReport | null>(null);
  const [comment, setComment] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const loadQueue = useCallback(async () => {
    if (!accessToken) return;
    const response = await apiRequest<{ items: ReviewReport[] }>("/reviews/queue", {}, accessToken);
    setQueue(response.items);
    setSelected((current) => current ? response.items.find((item) => item.report_id === current.report_id) ?? null : response.items[0] ?? null);
  }, [accessToken]);
  useEffect(() => { void loadQueue().catch((error) => setMessage(error instanceof Error ? error.message : "Review queue could not be loaded")); }, [loadQueue]);
  async function decide(decision: "approved" | "rejected" | "changes_requested") {
    if (!selected || !accessToken || ((decision === "rejected" || decision === "changes_requested") && !comment.trim())) return;
    setBusy(true); setMessage("");
    try { await apiRequest<ReviewReport>(`/reviews/${selected.report_id}/decision`, { method: "POST", body: JSON.stringify({ decision, comment }) }, accessToken); setComment(""); await loadQueue(); }
    catch (error) { setMessage(error instanceof Error ? error.message : "Review decision could not be saved"); }
    finally { setBusy(false); }
  }
  if (loading) return <main className="boot-screen"><span className="spinner" />Loading review workspace…</main>;
  if (user?.role !== "reviewer" && user?.role !== "administrator") return <main className="boot-screen">This workspace is available to HR reviewers and administrators only.</main>;
  return <><Head><title>Review Queue | Inspectra</title></Head><main className="review-page"><header className="analysis-header"><div><Link href="/" className="back-button">← Back to dashboard</Link><p className="eyebrow">HR review workspace</p><h1>Submitted project reports</h1><p className="subtle">Review evidence-bound reports. A decision is final for this report version.</p></div><Icon name="check" size={34} /></header>
    {message && <div className="alert error">{message}</div>}
    {!queue.length && !message && <section className="empty-state"><h3>No reports awaiting review</h3><p>Submitted developer reports will appear here.</p></section>}
    {queue.length > 0 && <div className="review-layout"><aside className="review-queue"><h2>Queue ({queue.length})</h2>{queue.map((item) => <button className={selected?.report_id === item.report_id ? "active" : ""} key={item.report_id} onClick={() => setSelected(item)}><strong>{item.owner_name}/{item.repository_name}</strong><span>{item.developer_name} · {score(item.content.scores.final)}</span></button>)}</aside>
      {selected && <article className="project-report"><header><div><p className="eyebrow">Submitted report</p><h2>{selected.owner_name}/{selected.repository_name}</h2><p>Submitted by {selected.developer_name}. Commit: {selected.content.evidence.commit_sha?.slice(0, 12) ?? "Unavailable"}</p></div><span className="report-status submitted">Submitted</span></header>
        <section><h3>Evaluation scores</h3><div className="report-score-grid"><div><span>Final</span><strong>{score(selected.content.scores.final)}</strong></div><div><span>Contribution</span><strong>{score(selected.content.scores.contribution)}</strong></div><div><span>Code quality</span><strong>{score(selected.content.scores.code_quality)}</strong></div><div><span>Security</span><strong>{score(selected.content.scores.security)}</strong></div></div></section>
        <section><h3>Findings</h3>{selected.content.findings.map((finding, index) => <p className="report-validation" key={`${finding.title}-${index}`}><b>{finding.severity}:</b> {finding.title} — {finding.recommendation}</p>)}</section>
        <section className="review-decision"><h3>Decision</h3><textarea value={comment} onChange={(event) => setComment(event.target.value)} placeholder="Optional for approval; required for rejection or requested changes." /><div><button className="primary-button" disabled={busy} onClick={() => void decide("approved")}>Approve</button><button className="secondary-button" disabled={busy || !comment.trim()} onClick={() => void decide("changes_requested")}>Request changes</button><button className="danger-button review-reject" disabled={busy || !comment.trim()} onClick={() => void decide("rejected")}>Reject</button></div></section>
      </article>}</div>}
  </main></>;
}
