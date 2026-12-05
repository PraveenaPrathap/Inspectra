import Head from "next/head";
import Link from "next/link";
import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import { Icon } from "@/components/Icons";
import { useAuth } from "@/context/AuthContext";
import { apiRequest } from "@/lib/api";
import type { Evidence, Job, Repository, RepositoryList, Snapshot } from "@/lib/types";

const formatDate = (value: string | null) => value ? new Intl.DateTimeFormat("en", { dateStyle: "medium", timeStyle: "short" }).format(new Date(value)) : "Not yet";
const label = (value: string) => value.replaceAll("_", " ");
const readable = (value: unknown) => value == null || value === "" ? "—" : typeof value === "boolean" ? (value ? "Yes" : "No") : typeof value === "object" ? JSON.stringify(value) : String(value);

function Status({ value }: { value: string }) {
  const tone = ["ready", "completed"].includes(value) ? "positive" : ["collecting", "queued", "running", "analyzing"].includes(value) ? "active" : value.includes("failed") ? "negative" : "neutral";
  return <span className={`status ${tone}`}><span />{label(value)}</span>;
}

function AddRepository({ onClose, onCreated }: { onClose: () => void; onCreated: (repo: Repository) => void }) {
  const { accessToken } = useAuth();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError("");
    try {
      const githubUrl = String(new FormData(event.currentTarget).get("github_url"));
      onCreated(await apiRequest<Repository>("/repositories", { method: "POST", body: JSON.stringify({ github_url: githubUrl }) }, accessToken));
    } catch (caught) { setError(caught instanceof Error ? caught.message : "Repository could not be added"); }
    finally { setBusy(false); }
  }
  return <div className="modal-backdrop" onMouseDown={onClose}><section className="modal" role="dialog" aria-modal="true" aria-labelledby="add-title" onMouseDown={(e) => e.stopPropagation()}><button className="close-button" onClick={onClose} aria-label="Close">×</button><p className="eyebrow">New evidence source</p><h2 id="add-title">Add a GitHub repository</h2><p className="subtle">Inspectra currently collects evidence from public repositories. Private repositories are intentionally excluded.</p><form className="stack-form" onSubmit={submit}><label>GitHub repository URL<input name="github_url" type="url" placeholder="https://github.com/owner/repository" required autoFocus /></label><div className="info-note"><Icon name="shield" size={18} /><p><strong>Evidence boundary</strong>Only information required for project evaluation is stored.</p></div>{error && <div className="alert error">{error}</div>}<div className="modal-actions"><button type="button" className="secondary-button" onClick={onClose}>Cancel</button><button className="primary-button" disabled={busy}>{busy ? "Adding…" : "Add repository"}<Icon name="arrow" size={18} /></button></div></form></section></div>;
}

function RepositoryTable({ repositories, onSelect }: { repositories: Repository[]; onSelect: (repo: Repository) => void }) {
  return <div className="repo-table">{repositories.map((repo) => <button key={repo.repository_id} className="repo-row" onClick={() => onSelect(repo)}><span className="repo-main"><span className="repo-icon"><Icon name="repository" size={18} /></span><span><strong>{repo.owner_name}/{repo.repository_name}</strong><small>{repo.primary_language ?? "Language pending"} · {repo.default_branch ?? "Branch pending"}</small></span></span><Status value={repo.status} /><span className="repo-date">{formatDate(repo.last_synchronized_at)}</span><Icon name="arrow" size={18} /></button>)}</div>;
}

function EvidenceTabs({ evidence }: { evidence: Evidence }) {
  const [tab, setTab] = useState("overview");
  const tabs = [["overview", "Overview"], ["commits", `Commits ${evidence.commits.length}`], ["contributors", `Contributors ${evidence.contributors.length}`], ["branches", `Branches ${evidence.branches.length}`], ["pulls", `Pull requests ${evidence.pullRequests.length}`], ["files", `Files ${evidence.files.length}`], ["readme", "README"]];
  const collection = tab === "commits" ? evidence.commits : tab === "contributors" ? evidence.contributors : tab === "branches" ? evidence.branches : tab === "pulls" ? evidence.pullRequests : evidence.files;
  return <section className="evidence-section"><div className="tab-strip" role="tablist">{tabs.map(([key, text]) => <button key={key} className={tab === key ? "active" : ""} onClick={() => setTab(key)}>{text}</button>)}</div>
    {tab === "overview" && <div className="evidence-overview"><div className="metric-grid"><article><span>Commit SHA</span><strong className="mono">{evidence.snapshot.commit_sha.slice(0, 10)}</strong></article><article><span>Default branch</span><strong>{evidence.snapshot.default_branch}</strong></article><article><span>Collected</span><strong>{formatDate(evidence.snapshot.collected_at)}</strong></article><article><span>Collector</span><strong>{evidence.snapshot.collector_version}</strong></article></div><div className="split-grid"><article className="data-card"><h3>Language composition</h3>{Object.entries(evidence.languages).length ? Object.entries(evidence.languages).sort((a, b) => b[1] - a[1]).map(([name, bytes]) => <div className="language-row" key={name}><span><i />{name}</span><strong>{bytes.toLocaleString()} bytes</strong></div>) : <p className="subtle">No language evidence returned.</p>}</article><article className="data-card"><h3>Collection coverage</h3>{Object.entries(evidence.snapshot.coverage).map(([key, value]) => <div className="key-row" key={key}><span>{label(key)}</span><strong>{readable(value)}</strong></div>)}</article></div></div>}
    {["commits", "contributors", "branches", "pulls", "files"].includes(tab) && <div className="evidence-list">{collection.length ? collection.map((item, index) => <article key={String(item.sha ?? item.id ?? item.path ?? item.login ?? index)}>{Object.entries(item).filter(([, value]) => typeof value !== "object").slice(0, 7).map(([key, value]) => <div key={key}><span>{label(key)}</span><strong className={key.includes("sha") ? "mono" : ""}>{readable(value)}</strong></div>)}</article>) : <div className="small-empty">No {tab} evidence was returned.</div>}</div>}
    {tab === "readme" && <pre className="readme-view">{evidence.readme || "No README was found in this snapshot."}</pre>}
  </section>;
}

function RepositoryDetail({ repository, onChanged, onDelete }: { repository: Repository; onChanged: () => void; onDelete: () => void }) {
  const { accessToken } = useAuth();
  const [job, setJob] = useState<Job | null>(null);
  const [evidence, setEvidence] = useState<Evidence | null>(null);
  const [busy, setBusy] = useState(false);
  const [loadingEvidence, setLoadingEvidence] = useState(false);
  const [error, setError] = useState("");

  const loadEvidence = useCallback(async () => {
    setLoadingEvidence(true); setError("");
    try {
      const base = `/repositories/${repository.repository_id}/github`;
      const [snapshot, commits, contributors, branches, languages, pulls, files, readme] = await Promise.all([
        apiRequest<Snapshot>(base, {}, accessToken), apiRequest<{ items: Record<string, unknown>[] }>(`${base}/commits`, {}, accessToken), apiRequest<{ items: Record<string, unknown>[] }>(`${base}/contributors`, {}, accessToken), apiRequest<{ items: Record<string, unknown>[] }>(`${base}/branches`, {}, accessToken), apiRequest<{ languages: Record<string, number> }>(`${base}/languages`, {}, accessToken), apiRequest<{ items: Record<string, unknown>[]; reviews: Record<string, unknown>[] }>(`${base}/pull-requests`, {}, accessToken), apiRequest<Record<string, unknown>[]>(`${base}/files`, {}, accessToken), apiRequest<{ readme_text: string }>(`${base}/readme`, {}, accessToken),
      ]);
      setEvidence({ snapshot, commits: commits.items, contributors: contributors.items, branches: branches.items, languages: languages.languages, pullRequests: pulls.items, reviews: pulls.reviews, files, readme: readme.readme_text });
    } catch (caught) { setError(caught instanceof Error ? caught.message : "Evidence could not be loaded"); }
    finally { setLoadingEvidence(false); }
  }, [accessToken, repository.repository_id]);

  useEffect(() => {
    if (!["ready", "completed"].includes(repository.status)) return;
    const timer = window.setTimeout(() => void loadEvidence(), 0);
    return () => window.clearTimeout(timer);
  }, [loadEvidence, repository.status]);
  useEffect(() => {
    if (!job || !["queued", "running"].includes(job.status)) return;
    const timer = window.setInterval(async () => {
      try {
        const current = await apiRequest<Job>(`/jobs/${job.job_id}`, {}, accessToken); setJob(current);
        if (current.status === "completed") { window.clearInterval(timer); onChanged(); await loadEvidence(); }
        else if (current.status === "failed") { window.clearInterval(timer); setError(current.error_message ?? "Synchronization failed"); onChanged(); }
      } catch (caught) { window.clearInterval(timer); setError(caught instanceof Error ? caught.message : "Job status could not be loaded"); }
    }, 1800);
    return () => window.clearInterval(timer);
  }, [accessToken, job, loadEvidence, onChanged]);

  async function synchronize() { setBusy(true); setError(""); try { setJob(await apiRequest<Job>(`/repositories/${repository.repository_id}/sync`, { method: "POST", headers: { "Idempotency-Key": crypto.randomUUID() } }, accessToken)); onChanged(); } catch (caught) { setError(caught instanceof Error ? caught.message : "Synchronization could not start"); } finally { setBusy(false); } }
  async function remove() { if (!window.confirm(`Remove ${repository.owner_name}/${repository.repository_name} from Inspectra?`)) return; try { await apiRequest<void>(`/repositories/${repository.repository_id}`, { method: "DELETE" }, accessToken); onDelete(); } catch (caught) { setError(caught instanceof Error ? caught.message : "Repository could not be removed"); } }

  return <div className="detail-view"><header className="detail-header"><div><p className="eyebrow">Repository workspace</p><h2>{repository.owner_name}<span>/</span>{repository.repository_name}</h2><a href={repository.repository_url} target="_blank" rel="noreferrer">{repository.repository_url}</a></div><div className="detail-actions"><button className="danger-button" onClick={remove} title="Remove repository"><Icon name="trash" size={17} /></button><button className="primary-button" onClick={synchronize} disabled={busy || Boolean(job && ["queued", "running"].includes(job.status))}><Icon name="refresh" size={17} />{busy ? "Starting…" : repository.last_synchronized_at ? "Synchronize again" : "Collect evidence"}</button></div></header><div className="repository-facts"><div><span>Status</span><Status value={repository.status} /></div><div><span>Visibility</span><strong>{repository.visibility}</strong></div><div><span>Primary language</span><strong>{repository.primary_language ?? "Pending"}</strong></div><div><span>Last synchronized</span><strong>{formatDate(repository.last_synchronized_at)}</strong></div></div>
    {job && ["queued", "running"].includes(job.status) && <div className="job-panel"><div><span className="spinner" /><div><strong>Collecting repository evidence</strong><p>{job.stage ? label(job.stage) : "Waiting for worker"} · Attempt {job.attempt_count}</p></div><b>{job.progress_percent}%</b></div><div className="progress-track"><i style={{ width: `${job.progress_percent}%` }} /></div></div>}
    {error && <div className="alert error">{error}</div>}{loadingEvidence && <div className="loading-card"><span className="spinner" />Loading repository evidence…</div>}{!loadingEvidence && evidence && <EvidenceTabs evidence={evidence} />}{!loadingEvidence && !evidence && !job && <div className="collection-callout"><div><Icon name="github" size={30} /></div><section><h3>Repository evidence has not been collected</h3><p>Collect commits, contributors, branches, languages, pull requests, files, and README data from GitHub.</p></section><button className="primary-button" onClick={synchronize}>Collect now<Icon name="arrow" size={18} /></button></div>}</div>;
}

export function Dashboard() {
  const { user, accessToken, logout } = useAuth();
  const [repositories, setRepositories] = useState<Repository[]>([]);
  const [selected, setSelected] = useState<Repository | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [showAdd, setShowAdd] = useState(false);
  const loadRepositories = useCallback(async () => { try { const result = await apiRequest<RepositoryList>("/repositories?page_size=100&sort=updated_at&order=desc", {}, accessToken); setRepositories(result.items); setSelected((current) => current ? result.items.find((item) => item.repository_id === current.repository_id) ?? null : null); setError(""); } catch (caught) { setError(caught instanceof Error ? caught.message : "Repositories could not be loaded"); } finally { setLoading(false); } }, [accessToken]);
  useEffect(() => {
    const timer = window.setTimeout(() => void loadRepositories(), 0);
    return () => window.clearTimeout(timer);
  }, [loadRepositories]);
  const filtered = useMemo(() => repositories.filter((repo) => `${repo.owner_name}/${repo.repository_name}`.toLowerCase().includes(search.toLowerCase())), [repositories, search]);
  const readyCount = repositories.filter((repo) => ["ready", "completed"].includes(repo.status)).length;
  const activeCount = repositories.filter((repo) => ["collecting", "analyzing"].includes(repo.status)).length;
  return <><Head><title>Repository workspace | Inspectra</title></Head><div className="app-shell"><aside className="sidebar"><div className="brand"><span className="brand-mark"><Icon name="shield" size={22} /></span><span>Inspectra</span></div><nav><p>Workspace</p><button className="active"><Icon name="repository" />Repositories<span>{repositories.length}</span></button><Link href="/analyses" className="sidebar-link"><Icon name="activity" />Analyses<small>Scores &amp; findings</small></Link><Link href="/reports" className="sidebar-link"><Icon name="shield" />Reports<small>Project reports</small></Link><p>Career</p><Link href="/opportunities" className="sidebar-link"><Icon name="users" />Job opportunities<small>Browse and apply</small></Link><Link href="/notifications" className="sidebar-link"><Icon name="check" />Notifications<small>Application updates</small></Link></nav><div className="sidebar-note"><Icon name="check" size={17} /><p><strong>Evidence-first</strong>Every collection is tied to an exact commit.</p></div><div className="profile"><span>{user?.name.slice(0, 1).toUpperCase()}</span><p><strong>{user?.name}</strong><small>{user?.role}</small></p><div className="profile-actions"><Link href="/account" className="secondary-button"><Icon name="shield" size={18} />Account</Link><button onClick={() => void logout()} title="Sign out"><Icon name="logout" size={18} /></button></div></div></aside><main className="workspace"><header className="topbar"><div><p className="breadcrumb">Workspace <span>/</span> Repositories</p><h1>Repository verification</h1></div><button className="primary-button" onClick={() => setShowAdd(true)}><Icon name="plus" size={18} />Add repository</button></header><div className="content"><section className="summary-grid"><article><div className="summary-icon navy"><Icon name="repository" /></div><p><span>Total repositories</span><strong>{repositories.length}</strong><small>Registered evidence sources</small></p></article><article><div className="summary-icon green"><Icon name="check" /></div><p><span>Evidence ready</span><strong>{readyCount}</strong><small>Snapshots available</small></p></article><article><div className="summary-icon amber"><Icon name="activity" /></div><p><span>In progress</span><strong>{activeCount}</strong><small>Background collections</small></p></article></section>{!selected ? <section className="panel"><div className="panel-header"><div><h2>Your repositories</h2><p>Public GitHub projects registered for verification</p></div><label className="search"><Icon name="search" size={17} /><input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search repositories" /></label></div>{error && <div className="alert error">{error}</div>}{loading ? <div className="loading-card"><span className="spinner" />Loading repositories…</div> : repositories.length === 0 ? <div className="empty-state"><div className="empty-icon"><Icon name="repository" size={28} /></div><h3>No repositories yet</h3><p>Add a public GitHub repository to collect an immutable evidence snapshot.</p><button className="primary-button" onClick={() => setShowAdd(true)}><Icon name="plus" size={18} />Add first repository</button></div> : <RepositoryTable repositories={filtered} onSelect={setSelected} />}</section> : <><button className="back-button" onClick={() => setSelected(null)}>← Back to repositories</button><RepositoryDetail key={selected.repository_id} repository={selected} onChanged={loadRepositories} onDelete={() => { setSelected(null); void loadRepositories(); }} /></>}</div></main></div>{showAdd && <AddRepository onClose={() => setShowAdd(false)} onCreated={(repo) => { setShowAdd(false); setRepositories((items) => [repo, ...items]); setSelected(repo); }} />}</>;
}
