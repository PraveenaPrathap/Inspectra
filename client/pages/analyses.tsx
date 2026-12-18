import Head from "next/head";
import Link from "next/link";
import { useRouter } from "next/router";
import { useCallback, useEffect, useMemo, useState } from "react";
import { Icon } from "@/components/Icons";
import { DeveloperSidebar } from "@/components/DeveloperSidebar";
import { useAuth } from "@/context/AuthContext";
import { apiRequest, ApiError } from "@/lib/api";
import type { AIInsight, AnalysisResult, ExplanationComparison, Repository, RepositoryList } from "@/lib/types";

const score = (value: number | null) => value == null ? "—" : `${value.toFixed(2)}/100`;
type CandidateApplication = {
  application_id: string;
  applicant: { name: string };
  job: { title: string };
  status: "submitted" | "under_review" | "interview_invited" | "rejected";
};

export default function AnalysesPage() {
  const router = useRouter();
  const { user, accessToken, loading } = useAuth();
  const [repositories, setRepositories] = useState<Repository[]>([]);
  const [selectedId, setSelectedId] = useState("");
  const [result, setResult] = useState<AnalysisResult | null>(null);
  const [history, setHistory] = useState<AnalysisResult[]>([]);
  const [explanation, setExplanation] = useState("");
  const [comparison, setComparison] = useState<ExplanationComparison | null>(null);
  const [aiInsight, setAiInsight] = useState<AIInsight | null>(null);
  const [aiBusy, setAiBusy] = useState(false);
  const [candidateApplication, setCandidateApplication] = useState<CandidateApplication | null>(null);
  const [decisionBusy, setDecisionBusy] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const applicationId = typeof router.query.applicationId === "string" ? router.query.applicationId : "";
  const candidateReview = user?.role === "reviewer" && Boolean(applicationId);

  const selected = useMemo(() => repositories.find((item) => item.repository_id === selectedId) ?? null, [repositories, selectedId]);
  const limitations = useMemo(() => result ? [
    ...(result.contribution?.limitations ?? []),
    ...(result.code_quality?.limitations ?? []),
    ...(result.security?.limitations ?? []),
  ] : [], [result]);
  const load = useCallback(async () => {
    if (!accessToken) return;
    const response = candidateReview
      ? await apiRequest<{ items: Repository[] }>(`/opportunities/applications/${applicationId}/repositories`, {}, accessToken)
      : await apiRequest<RepositoryList>("/repositories?page_size=100&sort=updated_at&order=desc", {}, accessToken);
    const selectable = candidateReview ? response.items : response.items.filter((item) => ["ready", "completed"].includes(item.status));
    setRepositories(selectable);
    setSelectedId((current) => selectable.some((item) => item.repository_id === current) ? current : selectable[0]?.repository_id || "");
  }, [accessToken, applicationId, candidateReview]);

  const loadResult = useCallback(async (repositoryId: string) => {
    if (!accessToken || !repositoryId) return;
    try { setResult(await apiRequest<AnalysisResult>(`/analysis/${repositoryId}/result`, {}, accessToken)); }
    catch (error) { if (error instanceof ApiError && error.status === 404) setResult(null); else setMessage(error instanceof Error ? error.message : "Analysis could not be loaded"); }
  }, [accessToken]);
  const loadHistory = useCallback(async (repositoryId: string) => {
    if (!accessToken || !repositoryId) return;
    try {
      const response = await apiRequest<{ items: AnalysisResult[] }>(`/analysis/${repositoryId}/history`, {}, accessToken);
      setHistory(response.items);
    } catch { setHistory([]); }
  }, [accessToken]);

  useEffect(() => { void load().catch((error) => setMessage(error instanceof Error ? error.message : "Repositories could not be loaded")); }, [load]);
  useEffect(() => { setMessage(""); setAiInsight(null); void loadResult(selectedId); void loadHistory(selectedId); }, [selectedId, loadResult, loadHistory]);
  useEffect(() => {
    if (!candidateReview || !accessToken) { setCandidateApplication(null); return; }
    void apiRequest<{ items: CandidateApplication[] }>("/opportunities/applications", {}, accessToken)
      .then((response) => setCandidateApplication(response.items.find((item) => item.application_id === applicationId) ?? null))
      .catch((error) => setMessage(error instanceof Error ? error.message : "Candidate details could not be loaded"));
  }, [accessToken, applicationId, candidateReview]);

  async function runAnalysis() {
    if (!selected || !accessToken) return;
    setBusy(true); setMessage("");
    try {
      const response = await apiRequest<AnalysisResult>(`/analysis/${selected.repository_id}/start`, { method: "POST" }, accessToken);
      setResult(response);
      await loadHistory(selected.repository_id);
    } catch (error) { setMessage(error instanceof Error ? error.message : "Analysis could not be started"); }
    finally { setBusy(false); }
  }
  async function compareExplanation() {
    if (!selected || !accessToken || explanation.trim().length < 20) return;
    setBusy(true); setMessage("");
    try { setComparison(await apiRequest<ExplanationComparison>(`/analysis/${selected.repository_id}/explanation`, { method: "POST", body: JSON.stringify({ explanation }) }, accessToken)); }
    catch (error) { setMessage(error instanceof Error ? error.message : "Explanation comparison could not be started"); }
    finally { setBusy(false); }
  }
  async function generateAiInsight() {
    if (!selected || !accessToken || !result) return;
    setAiBusy(true); setMessage("");
    try {
      const response = await apiRequest<{ insight: AIInsight }>(`/analysis/${selected.repository_id}/ai-insight`, { method: "POST" }, accessToken);
      setAiInsight(response.insight);
    } catch (error) { setMessage(error instanceof Error ? error.message : "AI insight could not be generated"); }
    finally { setAiBusy(false); }
  }
  async function decideCandidate(decision: "interview_invited" | "rejected") {
    if (!accessToken || !candidateApplication || candidateApplication.status !== "submitted") return;
    setDecisionBusy(true); setMessage("");
    try {
      await apiRequest(`/opportunities/applications/${candidateApplication.application_id}/decision`, { method: "POST", body: JSON.stringify({ decision }) }, accessToken);
      setCandidateApplication((current) => current ? { ...current, status: decision } : null);
      setMessage(decision === "interview_invited" ? "Interview invitation sent to the candidate." : "Candidate was notified of the decision.");
    } catch (error) { setMessage(error instanceof Error ? error.message : "Candidate decision could not be saved."); }
    finally { setDecisionBusy(false); }
  }

  if (loading) return <main className="boot-screen"><span className="spinner" />Loading analysis workspace…</main>;

  const analysisWorkspace = <main className="analysis-page">
    <header className="analysis-header"><div><Link href={candidateReview ? "/candidates" : "/"} className="back-button">← Back to {candidateReview ? "candidates" : "repositories"}</Link><p className="eyebrow">{candidateReview ? "Candidate evidence review" : "Analysis workspace"}</p><h1>{candidateReview ? "Candidate repository evidence" : "Repository analysis"}</h1><p className="subtle">{candidateReview ? "Only repositories submitted with this candidate application are available below." : "Scores are evidence-based indicators, not conclusive authorship or security judgments."}</p></div><Icon name="activity" size={34} /></header>
    {candidateReview && candidateApplication && <section className="evidence-decision-bar"><div><span>Reviewing {candidateApplication.applicant.name}</span><p>Application for {candidateApplication.job.title}</p></div><div><span className={`application-status ${candidateApplication.status}`}>{candidateApplication.status.replaceAll("_", " ")}</span><button className="secondary-button" disabled={decisionBusy || candidateApplication.status !== "submitted"} onClick={() => void decideCandidate("rejected")}>Reject candidate</button><button className="primary-button" disabled={decisionBusy || candidateApplication.status !== "submitted"} onClick={() => void decideCandidate("interview_invited")}>{decisionBusy ? "Saving…" : "Invite to interview"}</button></div></section>}
    <section className="analysis-controls"><label>{candidateReview ? "Candidate repository" : "Ready repository"}<select value={selectedId} onChange={(event) => setSelectedId(event.target.value)}><option value="">Select a repository</option>{repositories.map((repository) => <option key={repository.repository_id} value={repository.repository_id}>{repository.owner_name}/{repository.repository_name}</option>)}</select></label><button className="primary-button" disabled={!selected || busy} onClick={() => void runAnalysis()}>{busy ? "Running analysis…" : result ? "View saved analysis" : "Run analysis"}</button></section>
    {message && <div className="alert error">{message}</div>}
    {!selected && <section className="empty-state"><h3>{candidateReview ? "No repository was attached" : "No ready repositories"}</h3><p>{candidateReview ? "This candidate did not attach a repository to their application." : "Collect repository evidence first, then return here to run analysis."}</p></section>}
    {selected && !result && !busy && <section className="empty-state"><h3>Analysis has not run yet</h3><p>Select Run analysis to calculate contribution, code-quality, and security scores for the current snapshot.</p></section>}
    {result && <><section className="analysis-score-grid"><article className="final-score"><span>Final score</span><strong>{score(result.final_score)}</strong><b className={`risk-${(result.risk_level || "").toLowerCase()}`}>{result.risk_level}</b></article><article><span>Contribution · 30%</span><strong>{score(result.contribution_score)}</strong></article><article><span>Code quality · 40%</span><strong>{score(result.code_quality_score)}</strong></article><article><span>Security · 30%</span><strong>{score(result.security_score)}</strong></article></section>
      <p className="analysis-snapshot">Analysed snapshot: <strong>{result.commit_sha ? result.commit_sha.slice(0, 10) : "Legacy analysis"}</strong></p>
      {history.length > 1 && <section className="analysis-panel history-panel"><h2>Analysis history</h2><div>{history.map((item) => <button key={item.analysis_id} className={item.analysis_id === result.analysis_id ? "active" : ""} onClick={() => setResult(item)}><strong>{item.commit_sha?.slice(0, 10) ?? "Legacy"}</strong><span>{score(item.final_score)} · {item.risk_level}</span></button>)}</div></section>}
      {result.scoring?.critical_security_override && <div className="alert error">Critical-security override is active: the risk level is Critical regardless of the numeric final score.</div>}
      {limitations.length > 0 && <section className="analysis-panel limitations-panel"><h2>Coverage and limitations</h2><ul>{limitations.map((item, index) => <li key={`${item}-${index}`}>{item}</li>)}</ul></section>}
      <section className="analysis-panel"><h2>Findings and recommendations</h2>{result.findings.length ? <div className="finding-list">{result.findings.map((finding) => <article key={finding.finding_id}><span className={`severity ${finding.severity}`}>{finding.severity}</span><div><small>{finding.category?.replaceAll("_", " ")}</small><h3>{finding.title}</h3><p>{finding.description}</p><strong>Recommendation: </strong><p className="recommendation">{finding.recommendation}</p></div></article>)}</div> : <p className="subtle">No findings were recorded for this analysis.</p>}</section>
      <section className="analysis-panel ai-insight-panel"><div className="ai-insight-heading"><div><p className="eyebrow">AI-assisted advisory insight</p><h2>Evidence summary</h2><p className="subtle">Uses only the calculated scores, findings, and selected public metadata. It never changes your score.</p></div><button className="primary-button" disabled={aiBusy} onClick={() => void generateAiInsight()}>{aiBusy ? "Generating insight…" : aiInsight ? "Generate again" : "Generate AI insight"}</button></div>{aiInsight && <div className="ai-insight-content"><article className="ai-summary-card"><span className="ai-summary-icon" aria-hidden="true">✦</span><div><span className="ai-card-label">Assessment overview</span><p className="ai-summary">{aiInsight.summary}</p></div></article><div className="ai-insight-grid"><article className="ai-insight-card strength-card"><header><span aria-hidden="true">✓</span><h3>Strengths</h3></header>{aiInsight.strengths.length ? <ul>{aiInsight.strengths.map((item, index) => <li key={`strength-${index}`}>{item}</li>)}</ul> : <p>No strengths were identified from the available evidence.</p>}</article><article className="ai-insight-card risk-card"><header><span aria-hidden="true">!</span><h3>Risks to review</h3></header>{aiInsight.risks.length ? <ul>{aiInsight.risks.map((item, index) => <li key={`risk-${index}`}>{item}</li>)}</ul> : <p>No additional risks were identified from the available evidence.</p>}</article><article className="ai-insight-card next-card"><header><span aria-hidden="true">→</span><h3>Suggested next steps</h3></header>{aiInsight.next_steps.length ? <ul>{aiInsight.next_steps.map((item, index) => <li key={`next-${index}`}>{item}</li>)}</ul> : <p>Review the findings and recommendations above.</p>}</article></div><p className="ai-disclaimer"><span aria-hidden="true">ⓘ</span>{aiInsight.disclaimer}</p></div>}</section>
      <section className="analysis-panel explanation-panel"><h2>Project explanation comparison</h2><p className="subtle">Describe what the project does. Inspectra compares statements with this exact repository snapshot; it is advisory only.</p><textarea value={explanation} onChange={(event) => setExplanation(event.target.value)} placeholder="Describe the technologies, features, and structure of this project…" /><button className="secondary-button" disabled={busy || explanation.trim().length < 20} onClick={() => void compareExplanation()}>Compare explanation</button>{comparison && <div className="comparison-list">{comparison.results.map((item, index) => <article key={`${item.statement}-${index}`}><span className={`comparison-${item.status}`}>{item.status.replaceAll("_", " ")}</span><strong>{item.statement}</strong><p>{item.evidence}</p></article>)}</div>}</section>
    </>}
  </main>;

  // Candidate evidence review intentionally remains inside the recruiter flow.
  if (candidateReview || user?.role !== "developer") {
    return <><Head><title>Analyses | Inspectra</title></Head>{analysisWorkspace}</>;
  }

  return <><Head><title>Analyses | Inspectra</title></Head><div className="app-shell">
    <DeveloperSidebar active="analyses" />
    <div className="workspace">{analysisWorkspace}</div>
  </div></>;
}
