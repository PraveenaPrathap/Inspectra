import Head from "next/head";
import Link from "next/link";
import { FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/router";
import { Icon } from "@/components/Icons";
import { apiRequest } from "@/lib/api";

type QuickCheckResult = {
  repository: { name: string; url: string; commit_sha: string; default_branch: string; collected_at: string };
  evidence: {
    status: string; visibility: string; primary_language: string | null; collector: string;
    languages: Record<string, number>; coverage: Record<string, string | number | boolean>;
    commits: { sha?: string; author_login?: string | null; author_name?: string | null; authored_at?: string | null; message?: string }[];
    contributors: { login?: string | null; contributions?: number; type?: string | null }[];
    branches: { name?: string; commit_sha?: string; protected?: boolean }[];
    pull_requests: { number?: number; title?: string; state?: string; author?: string | null; merged_at?: string | null }[];
    files: { path?: string; type?: string; size?: number | null }[]; readme: string | null;
  };
  scores: { contribution: number; code_quality: number; security: number; final: number; risk_level: string };
  findings: { category: string; severity: string; title: string; recommendation: string }[];
  limitations: string[];
};

const readable = (value: string | number | boolean | null | undefined) => value == null || value === "" ? "—" : typeof value === "boolean" ? (value ? "Yes" : "No") : String(value);
const titleCase = (value: string) => value.replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase());

function QuickEvidence({ result }: { result: QuickCheckResult }) {
  const [tab, setTab] = useState("overview");
  const { evidence, repository } = result;
  const tabs = [["overview", "Overview"], ["commits", `Commits ${evidence.commits.length}`], ["contributors", `Contributors ${evidence.contributors.length}`], ["branches", `Branches ${evidence.branches.length}`], ["pulls", `Pull requests ${evidence.pull_requests.length}`], ["files", `Files ${evidence.files.length}`], ["readme", "README"]] as const;
  return <section className="quick-evidence"><header><div><p className="eyebrow">Temporary repository evidence</p><h2>{repository.name}</h2><p className="subtle">Collected directly from this public repository. It is shown for this session only.</p></div><span className="status positive"><i />Ready</span></header><div className="quick-repository-facts"><div><span>Visibility</span><b>{titleCase(evidence.visibility)}</b></div><div><span>Primary language</span><b>{evidence.primary_language ?? "Not detected"}</b></div><div><span>Collected</span><b>{new Date(repository.collected_at).toLocaleString()}</b></div><div><span>Collector</span><b>{evidence.collector}</b></div></div><div className="quick-tab-strip" role="tablist">{tabs.map(([key, text]) => <button type="button" key={key} className={tab === key ? "active" : ""} onClick={() => setTab(key)}>{text}</button>)}</div>{tab === "overview" && <div className="quick-evidence-overview"><div className="quick-evidence-grid"><div><span>Commit SHA</span><b>{repository.commit_sha.slice(0, 10)}</b></div><div><span>Default branch</span><b>{repository.default_branch}</b></div><div><span>Collected</span><b>{new Date(repository.collected_at).toLocaleDateString()}</b></div><div><span>Evidence status</span><b>Ready</b></div></div><div className="quick-evidence-split"><article><h3>Language composition</h3>{Object.keys(evidence.languages).length ? Object.entries(evidence.languages).sort((a, b) => b[1] - a[1]).map(([name, bytes]) => <p key={name}><span><i />{name}</span><b>{bytes.toLocaleString()} bytes</b></p>) : <p className="subtle">No language evidence was returned.</p>}</article><article><h3>Collection coverage</h3>{Object.entries(evidence.coverage).map(([key, value]) => <p key={key}><span>{titleCase(key)}</span><b>{readable(value)}</b></p>)}</article></div></div>}{tab === "commits" && <div className="quick-evidence-list">{evidence.commits.length ? evidence.commits.map((item, index) => <article key={item.sha ?? index}><b>{item.sha?.slice(0, 10)}</b><span>{item.message}</span><small>{item.author_login ?? item.author_name ?? "Unknown author"} · {item.authored_at ? new Date(item.authored_at).toLocaleDateString() : "Date unavailable"}</small></article>) : <p className="subtle">No commits were returned.</p>}</div>}{tab === "contributors" && <div className="quick-evidence-list">{evidence.contributors.length ? evidence.contributors.map((item, index) => <article key={`${item.login}-${index}`}><b>{item.login ?? "Anonymous contributor"}</b><span>{item.contributions ?? 0} contributions</span><small>{item.type ?? "Contributor"}</small></article>) : <p className="subtle">No contributors were returned.</p>}</div>}{tab === "branches" && <div className="quick-evidence-list">{evidence.branches.length ? evidence.branches.map((item, index) => <article key={item.name ?? index}><b>{item.name}</b><span>{item.protected ? "Protected branch" : "Unprotected branch"}</span><small>{item.commit_sha?.slice(0, 10)}</small></article>) : <p className="subtle">No branches were returned.</p>}</div>}{tab === "pulls" && <div className="quick-evidence-list">{evidence.pull_requests.length ? evidence.pull_requests.map((item, index) => <article key={item.number ?? index}><b>#{item.number} · {item.title}</b><span>{item.state}</span><small>{item.author ?? "Unknown author"}{item.merged_at ? " · merged" : ""}</small></article>) : <p className="subtle">No pull requests were returned.</p>}</div>}{tab === "files" && <div className="quick-evidence-list">{evidence.files.length ? evidence.files.map((item, index) => <article key={`${item.path}-${index}`}><b>{item.path}</b><span>{item.type ?? "file"}</span><small>{item.size?.toLocaleString() ?? "—"} bytes</small></article>) : <p className="subtle">No files were returned.</p>}</div>}{tab === "readme" && <pre className="quick-readme">{evidence.readme ?? "No README was found in this repository."}</pre>}</section>;
}

export default function QuickCheckPage() {
  const router = useRouter();
  const initialUrl = typeof router.query.github_url === "string" ? router.query.github_url : "";
  const [githubUrl, setGithubUrl] = useState("");
  const [result, setResult] = useState<QuickCheckResult | null>(null);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  async function check(url: string) {
    if (!url.trim()) return;
    setBusy(true); setMessage(""); setResult(null);
    try { setResult(await apiRequest<QuickCheckResult>("/public/quick-check", { method: "POST", body: JSON.stringify({ github_url: url.trim() }) })); }
    catch (error) { setMessage(error instanceof Error ? error.message : "The repository could not be checked."); }
    finally { setBusy(false); }
  }

  useEffect(() => {
    if (!router.isReady || !initialUrl || githubUrl) return;
    setGithubUrl(initialUrl);
    void check(initialUrl);
  }, [router.isReady, initialUrl, githubUrl]);

  async function submit(event: FormEvent) {
    event.preventDefault();
    await check(githubUrl);
  }

  return <><Head><title>Quick Repository Check | Inspectra</title></Head><main className="landing-page">
    <nav className="landing-nav"><Link href="/" className="brand"><span className="brand-mark"><Icon name="shield" size={22} /></span><span>Inspectra</span></Link><div className="landing-links"><Link href="/quick-check">Repository Check</Link><Link href="/opportunities">Opportunities</Link><Link href="/hr">For Recruiters</Link></div><div className="landing-auth"><Link className="secondary-button" href="/auth">Sign in</Link><Link className="primary-button" href="/auth">Create account</Link></div></nav>
    <section className="quick-check quick-check-page">
      <div className="quick-check-topline"><Link href="/" className="back-button">← Back to home</Link><span><Icon name="shield" size={13} /> No account required</span></div>
      <header className="quick-check-intro"><p className="eyebrow">Repository intelligence</p><h1>Check a public GitHub repository</h1><p>Paste any public GitHub URL to inspect contribution patterns, code quality, and security posture. The result is temporary and transparent.</p></header>
      <form className="quick-check-form" onSubmit={submit}><div className="quick-check-input-row"><label>Public GitHub repository URL<input type="url" value={githubUrl} onChange={(event) => setGithubUrl(event.target.value)} placeholder="https://github.com/owner/repository" required autoFocus /></label><button className="primary-button" disabled={busy}>{busy ? "Checking…" : "Run free check"}<Icon name="arrow" size={17} /></button></div><div className="quick-check-support"><small>Works with full GitHub URLs or shorthand like <b>owner/repository</b>.</small><div className="quick-examples"><span>Try an example:</span>{["vercel/next.js", "facebook/react", "tailwindlabs/tailwindcss"].map((example) => <button type="button" key={example} onClick={() => setGithubUrl(`https://github.com/${example}`)}>{example}</button>)}</div></div></form>
      <p className="quick-privacy"><Icon name="shield" size={14} /> Public GitHub evidence only. Nothing is saved unless you create an account.<span>~15 sec scan</span></p>
      {busy && <div className="loading-card"><span className="spinner" />Collecting public GitHub evidence and calculating scores…</div>}
      {message && <div className="alert error">{message}</div>}
      {result && <><QuickEvidence result={result} /><article className="quick-result detailed-result"><header><div><p className="eyebrow">Inspectra quick verification</p><h2>{result.repository.name}</h2><a href={result.repository.url} target="_blank" rel="noreferrer">{result.repository.url}</a><p className="subtle">Evidence collected from the latest public commit. Create an account to retain this result as a full report.</p></div><strong>{result.scores.final.toFixed(2)}<small>/100</small><em>{result.scores.risk_level} risk</em></strong></header><div className="quick-evidence-grid"><div><span>Commit evidence</span><b>{result.repository.commit_sha.slice(0, 10)}</b></div><div><span>Default branch</span><b>{result.repository.default_branch}</b></div><div><span>Risk level</span><b className={`risk-${result.scores.risk_level.toLowerCase()}`}>{result.scores.risk_level}</b></div><div><span>Generated</span><b>{new Date(result.repository.collected_at).toLocaleDateString()}</b></div></div><section className="quick-evaluation"><h2>Evaluation scores</h2><div className="quick-score-grid"><article><span>Final score</span><b>{result.scores.final.toFixed(2)}/100</b></article><article><span>Contribution · 30%</span><b>{result.scores.contribution.toFixed(2)}/100</b></article><article><span>Code quality · 40%</span><b>{result.scores.code_quality.toFixed(2)}/100</b></article><article><span>Security · 30%</span><b>{result.scores.security.toFixed(2)}/100</b></article></div></section><section className="quick-findings"><h2>Findings and recommendations</h2>{result.findings.length ? result.findings.map((finding, index) => <article key={`${finding.title}-${index}`}><span className={`severity ${finding.severity.toLowerCase()}`}>{finding.severity}</span><div><strong>{finding.category.replaceAll("_", " ")} · {finding.title}</strong><p>{finding.recommendation}</p></div></article>) : <p className="subtle">No findings were returned for this repository.</p>}</section><section className="quick-limitations"><h2>Limitations</h2><ul>{result.limitations.map((limitation, index) => <li key={`${limitation}-${index}`}>{limitation}</li>)}</ul></section><p className="quick-save-note">Create a common Inspectra account to save reports, add repositories, and apply for opportunities.</p></article></>}
    </section>
  </main></>;
}
