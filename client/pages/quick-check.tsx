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
      <Link href="/" className="back-button">← Back to home</Link>
      <div><p className="eyebrow">No account required</p><h1>Check a public GitHub repository</h1><p className="subtle">Paste one public GitHub repository URL. Inspectra checks contribution, code quality, and security, then shows a temporary result.</p></div>
      <div className="info-note"><Icon name="shield" size={20} /><p><strong>What happens next</strong>We collect public GitHub evidence, calculate three transparent scores, and show recommendations. Nothing is saved unless you create an account.</p></div>
      <form onSubmit={submit}><input type="url" value={githubUrl} onChange={(event) => setGithubUrl(event.target.value)} placeholder="https://github.com/owner/repository" required autoFocus /><button className="primary-button" disabled={busy}>{busy ? "Checking repository…" : "Run free check"}<Icon name="arrow" size={17} /></button></form>
      {busy && <div className="loading-card"><span className="spinner" />Collecting public GitHub evidence and calculating scores…</div>}
      {message && <div className="alert error">{message}</div>}
      {result && <div className="quick-result"><header><div><p className="eyebrow">Quick check result</p><h2>{result.repository.name}</h2><a href={result.repository.url} target="_blank" rel="noreferrer">{result.repository.url}</a></div><strong>{result.scores.final.toFixed(2)}<small>/100</small><em>{result.scores.risk_level} risk</em></strong></header><div className="quick-score-grid"><article><span>Contribution</span><b>{result.scores.contribution.toFixed(2)}</b></article><article><span>Code quality</span><b>{result.scores.code_quality.toFixed(2)}</b></article><article><span>Security</span><b>{result.scores.security.toFixed(2)}</b></article></div><section><h2>Findings and recommendations</h2>{result.findings.length ? result.findings.slice(0, 6).map((finding, index) => <p key={`${finding.title}-${index}`} className="quick-finding"><b>{finding.severity} · {finding.category.replaceAll("_", " ")}:</b> {finding.title}<br /><span>{finding.recommendation}</span></p>) : <p className="subtle">No findings were returned for this repository.</p>}</section><p className="quick-save-note">Create a common Inspectra account to save reports, add repositories, and apply for opportunities.</p></div>}
    </section>
  </main></>;
}
