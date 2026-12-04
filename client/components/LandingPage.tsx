import Head from "next/head";
import Link from "next/link";
import { FormEvent, useState } from "react";
import { Icon } from "@/components/Icons";
import { apiRequest } from "@/lib/api";

type QuickCheckResult = {
  repository: { name: string; url: string; commit_sha: string };
  scores: { contribution: number; code_quality: number; security: number; final: number; risk_level: string };
  findings: { category: string; severity: string; title: string; recommendation: string }[];
  limitations: string[];
};

export function LandingPage() {
  const [githubUrl, setGithubUrl] = useState("");
  const [result, setResult] = useState<QuickCheckResult | null>(null);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  async function runQuickCheck(event: FormEvent) {
    event.preventDefault();
    if (!githubUrl.trim()) return;
    setBusy(true); setMessage(""); setResult(null);
    try {
      setResult(await apiRequest<QuickCheckResult>("/public/quick-check", { method: "POST", body: JSON.stringify({ github_url: githubUrl.trim() }) }));
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "The repository could not be checked.");
    } finally { setBusy(false); }
  }

  return <><Head><title>Inspectra | Repository verification</title></Head><main className="landing-page">
    <nav className="landing-nav"><Link href="/" className="brand"><span className="brand-mark"><Icon name="shield" size={22} /></span><span>Inspectra</span></Link><div className="landing-links"><a href="#quick-check">Repository Check</a><Link href="/opportunities">Opportunities</Link><Link href="/hr">For Recruiters</Link></div><div className="landing-auth"><Link className="secondary-button" href="/auth">Sign in</Link><Link className="primary-button" href="/auth">Create account</Link></div></nav>
    <section className="landing-hero"><div><p className="eyebrow">Evidence-first project verification</p><h1>Know what a GitHub project can prove.</h1><p>Inspectra turns public repository evidence into transparent contribution, code-quality, and security signals for students, developers, lecturers, and recruiters.</p><div className="landing-hero-actions"><a className="primary-button" href="#quick-check">Check a repository <Icon name="arrow" size={17} /></a><Link className="secondary-button" href="/auth">Save your reports</Link></div></div><aside><span className="landing-shield"><Icon name="shield" size={42} /></span><strong>Evidence, not assumptions</strong><p>Every saved analysis is tied to an exact GitHub commit.</p><div><span>30%</span><span>Contribution</span><span>40%</span><span>Code quality</span><span>30%</span><span>Security</span></div></aside></section>
    <section id="quick-check" className="quick-check"><div><p className="eyebrow">No account required</p><h2>Quick Repository Check</h2><p className="subtle">Paste a public GitHub repository URL. Results are temporary and are not stored.</p></div><form onSubmit={runQuickCheck}><input type="url" value={githubUrl} onChange={(event) => setGithubUrl(event.target.value)} placeholder="https://github.com/owner/repository" required /><button className="primary-button" disabled={busy}>{busy ? "Checking repository…" : "Run free check"}</button></form>{message && <div className="alert error">{message}</div>}
      {result && <div className="quick-result"><header><div><p className="eyebrow">Quick check result</p><h3>{result.repository.name}</h3><a href={result.repository.url} target="_blank" rel="noreferrer">{result.repository.url}</a></div><strong>{result.scores.final.toFixed(2)}<small>/100</small><em>{result.scores.risk_level} risk</em></strong></header><div className="quick-score-grid"><article><span>Contribution</span><b>{result.scores.contribution.toFixed(2)}</b></article><article><span>Code quality</span><b>{result.scores.code_quality.toFixed(2)}</b></article><article><span>Security</span><b>{result.scores.security.toFixed(2)}</b></article></div>{result.findings.slice(0, 4).map((finding, index) => <p key={`${finding.title}-${index}`} className="quick-finding"><b>{finding.severity} · {finding.category.replaceAll("_", " ")}:</b> {finding.title}</p>)}<p className="quick-save-note">Create a common Inspectra account to save reports, add repositories, and apply for opportunities.</p></div>}
    </section>
    <section id="opportunities" className="landing-section"><p className="eyebrow">Opportunities</p><h2>Use verified project evidence where it matters.</h2><div className="landing-cards"><article><Icon name="code" size={23} /><h3>Students & developers</h3><p>Analyse your work, retain evidence-bound reports, and apply to recruiter opportunities with selected repositories.</p></article><article><Icon name="check" size={23} /><h3>Lecturers</h3><p>Use consistent repository evidence and transparent analysis results when reviewing project work.</p></article><article><Icon name="shield" size={23} /><h3>Recruiters</h3><p>Request HR access, publish opportunities, and review candidate CVs, portfolios, repositories, and scores.</p><Link href="/hr">Request HR access →</Link></article></div></section>
  </main></>;
}
