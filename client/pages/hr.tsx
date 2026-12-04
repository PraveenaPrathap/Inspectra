import Head from "next/head";
import Link from "next/link";
import { FormEvent, useState } from "react";
import { Icon } from "@/components/Icons";
import { apiRequest } from "@/lib/api";

export default function HRAccessPage() {
  const [form, setForm] = useState({ name: "", email: "", password: "", password_confirmation: "" });
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function submit(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError(""); setMessage("");
    try { const response = await apiRequest<{ message: string }>("/auth/hr-request", { method: "POST", body: JSON.stringify(form) }); setMessage(response.message); }
    catch (caught) { setError(caught instanceof Error ? caught.message : "HR access request could not be sent."); }
    finally { setBusy(false); }
  }
  const update = (key: keyof typeof form) => (event: React.ChangeEvent<HTMLInputElement>) => setForm((current) => ({ ...current, [key]: event.target.value }));
  return <><Head><title>Recruiter access | Inspectra</title></Head><main className="hr-access-page"><Link href="/" className="brand"><span className="brand-mark"><Icon name="shield" size={22} /></span><span>Inspectra</span></Link><section><p className="eyebrow">Recruiter portal</p><h1>Request HR access</h1><p className="subtle">HR accounts are reviewed by an Inspectra administrator before recruiter tools and job posting access are enabled.</p>{message ? <div className="alert success">{message} You can sign in after approval.</div> : <form className="stack-form" onSubmit={submit}><label>Full name<input value={form.name} onChange={update("name")} required minLength={2} /></label><label>Work email<input type="email" value={form.email} onChange={update("email")} required /></label><label>Password<input type="password" value={form.password} onChange={update("password")} required minLength={12} /></label><label>Confirm password<input type="password" value={form.password_confirmation} onChange={update("password_confirmation")} required minLength={12} /></label>{error && <div className="alert error">{error}</div>}<button className="primary-button full" disabled={busy}>{busy ? "Sending request…" : "Request HR access"}</button></form>}<p className="subtle">Already an approved HR user? <Link href="/auth">Sign in</Link></p></section></main></>;
}
