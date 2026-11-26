import Head from "next/head";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { Icon } from "@/components/Icons";
import { useAuth } from "@/context/AuthContext";
import { apiRequest } from "@/lib/api";
import type { Repository, RepositoryList } from "@/lib/types";

export default function ExternalEvaluationsPage() {
  const { accessToken, loading, user } = useAuth();
  const [repositories, setRepositories] = useState<Repository[]>([]);
  const [githubUrl, setGithubUrl] = useState("");
  const [busyId, setBusyId] = useState<string | null>(null);
  const [message, setMessage] = useState("");

  const loadRepositories = useCallback(async () => {
    if (!accessToken) return;
    const response = await apiRequest<RepositoryList>("/repositories?page_size=100&sort=updated_at&order=desc", {}, accessToken);
    setRepositories(response.items);
  }, [accessToken]);

  useEffect(() => {
    void loadRepositories().catch((error) => setMessage(error instanceof Error ? error.message : "External evaluations could not be loaded."));
  }, [loadRepositories]);

  async function addExternalRepository(event: React.FormEvent) {
    event.preventDefault();
    if (!accessToken || !githubUrl.trim()) return;
    setBusyId("new");
    setMessage("");
    try {
      const repository = await apiRequest<Repository>("/repositories", {
        method: "POST",
        body: JSON.stringify({ github_url: githubUrl.trim() }),
      }, accessToken);
      await apiRequest(`/repositories/${repository.repository_id}/sync`, {
        method: "POST",
        headers: { "Idempotency-Key": `hr-${repository.repository_id}` },
      }, accessToken);
      setGithubUrl("");
      setMessage("Repository added. Evidence collection has started; refresh this page after it completes.");
      await loadRepositories();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "The repository could not be submitted.");
    } finally {
      setBusyId(null);
    }
  }

  async function synchronize(repository: Repository) {
    if (!accessToken) return;
    setBusyId(repository.repository_id);
    setMessage("");
    try {
      await apiRequest(`/repositories/${repository.repository_id}/sync`, {
        method: "POST",
        headers: { "Idempotency-Key": `hr-resync-${repository.repository_id}` },
      }, accessToken);
      setMessage("Evidence collection has started. Refresh after the worker completes it.");
      await loadRepositories();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Synchronization could not be started.");
    } finally {
      setBusyId(null);
    }
  }

  if (loading) return <main className="boot-screen"><span className="spinner" />Loading external evaluation workspace…</main>;
  if (user?.role !== "reviewer") return <main className="boot-screen">This workspace is available to HR reviewers only.</main>;

  return <><Head><title>External evaluation | Inspectra</title></Head><main className="external-page">
    <header className="analysis-header"><div><Link href="/" className="back-button">← Back to dashboard</Link><p className="eyebrow">HR evaluation workspace</p><h1>Evaluate an external repository</h1><p className="subtle">Add a public GitHub repository on behalf of a candidate, collect evidence, then run the same evidence-based analysis.</p></div><Icon name="repository" size={34} /></header>
    <section className="analysis-panel external-intake"><h2>Submit candidate repository</h2><form onSubmit={addExternalRepository}><label>Public GitHub repository URL<input value={githubUrl} onChange={(event) => setGithubUrl(event.target.value)} placeholder="https://github.com/owner/repository" type="url" required /></label><button className="primary-button" disabled={busyId !== null}>{busyId === "new" ? "Starting collection…" : "Add and collect evidence"}</button></form><p className="subtle">Only public GitHub repositories can be evaluated. The repository stays in your HR workspace and is not sent to another reviewer.</p></section>
    {message && <div className={message.startsWith("Repository added") || message.startsWith("Evidence collection") ? "alert success" : "alert error"}>{message}</div>}
    <section className="analysis-panel"><div className="panel-header"><div><h2>My external evaluations</h2><p className="subtle">Repository evidence belongs to your reviewer account.</p></div><button className="secondary-button" onClick={() => void loadRepositories()}>Refresh status</button></div>
      {!repositories.length ? <div className="empty-state"><h3>No external repositories yet</h3><p>Add a candidate’s public GitHub URL above to begin.</p></div> : <div className="external-list">{repositories.map((repository) => <article key={repository.repository_id}><div><strong>{repository.owner_name}/{repository.repository_name}</strong><a href={repository.repository_url} target="_blank" rel="noreferrer">{repository.repository_url}</a><span className={`status ${["ready", "completed"].includes(repository.status) ? "positive" : repository.status.includes("failed") ? "negative" : "active"}`}>{repository.status.replaceAll("_", " ")}</span></div><div className="external-actions">{["ready", "completed"].includes(repository.status) ? <><Link className="secondary-button" href="/analyses">Run analysis</Link><Link className="primary-button" href="/reports">Generate report</Link></> : <button className="primary-button" disabled={busyId !== null || repository.status === "collecting"} onClick={() => void synchronize(repository)}>{busyId === repository.repository_id ? "Starting…" : repository.status === "collecting" ? "Collecting evidence…" : "Synchronize"}</button>}</div></article>)}</div>}
    </section>
  </main></>;
}
