import Head from "next/head";
import Link from "next/link";
import { FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/router";
import { Icon } from "@/components/Icons";
import { apiRequest } from "@/lib/api";

type QuickCheckResult = {
  repository: { name: string; url: string; commit_sha: string };
  scores: { contribution: number; code_quality: number; security: number; final: number; risk_level: string };
  findings: { category: string; severity: string; title: string; recommendation: string }[];
  limitations: string[];
};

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
      <section className="quick-benefits"><header><h2>What happens next</h2><span>3 transparent scores</span></header><div><article><Icon name="activity" size={17} /><h3>Contribution</h3><p>Commit consistency, pull-request activity, and maintainer health.</p></article><article><Icon name="code" size={17} /><h3>Code quality</h3><p>Project structure, CI checks, and test coverage signals.</p></article><article><Icon name="shield" size={17} /><h3>Security</h3><p>Dependency hygiene, lockfiles, and public risk checks.</p></article></div></section>
      <p className="quick-privacy"><Icon name="shield" size={14} /> Public GitHub evidence only. Nothing is saved unless you create an account.<span>~15 sec scan</span></p>
      {busy && <div className="loading-card"><span className="spinner" />Collecting public GitHub evidence and calculating scores…</div>}
      {message && <div className="alert error">{message}</div>}
      {result && <div className="quick-result"><header><div><p className="eyebrow">Quick check result</p><h2>{result.repository.name}</h2><a href={result.repository.url} target="_blank" rel="noreferrer">{result.repository.url}</a></div><strong>{result.scores.final.toFixed(2)}<small>/100</small><em>{result.scores.risk_level} risk</em></strong></header><div className="quick-score-grid"><article><span>Contribution</span><b>{result.scores.contribution.toFixed(2)}</b></article><article><span>Code quality</span><b>{result.scores.code_quality.toFixed(2)}</b></article><article><span>Security</span><b>{result.scores.security.toFixed(2)}</b></article></div><section><h2>Findings and recommendations</h2>{result.findings.length ? result.findings.slice(0, 6).map((finding, index) => <p key={`${finding.title}-${index}`} className="quick-finding"><b>{finding.severity} · {finding.category.replaceAll("_", " ")}:</b> {finding.title}<br /><span>{finding.recommendation}</span></p>) : <p className="subtle">No findings were returned for this repository.</p>}</section><p className="quick-save-note">Create a common Inspectra account to save reports, add repositories, and apply for opportunities.</p></div>}
    </section>
  </main></>;
}
