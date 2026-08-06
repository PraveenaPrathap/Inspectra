import { FormEvent, useState } from "react";
import Head from "next/head";
import { useRouter } from "next/router";
import { useAuth } from "@/context/AuthContext";
import { Icon } from "@/components/Icons";

export function AuthScreen() {
  const { login, register } = useAuth();
  const router = useRouter();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    const form = new FormData(event.currentTarget);
    try {
      const email = String(form.get("email"));
      const password = String(form.get("password"));
      if (mode === "login") {
        await login(email, password);
      } else {
        const passwordConfirmation = String(form.get("password_confirmation"));
        if (password !== passwordConfirmation) {
          throw new Error("Passwords do not match");
        }
        await register({
          name: String(form.get("name")),
          email,
          password,
          password_confirmation: passwordConfirmation,
        });
      }
      // Navigate to home which will render the role dashboard
      router.push("/");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Unable to continue");
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <Head><title>Sign in | Inspectra</title></Head>
      <main className="auth-page">
        <section className="auth-story">
          <div className="brand brand-light"><span className="brand-mark"><Icon name="shield" size={24} /></span><span>Inspectra</span></div>
          <div className="story-copy">
            <p className="eyebrow light">Repository intelligence</p>
            <h1>Evidence you can trace.<br />Evaluation you can trust.</h1>
            <p>Turn public GitHub activity into structured, reviewable project evidence—without confusing automated signals with proof.</p>
          </div>
          <div className="story-steps">
            <div><span>01</span><p><strong>Collect</strong>Immutable GitHub evidence</p></div>
            <div><span>02</span><p><strong>Evaluate</strong>Transparent project signals</p></div>
            <div><span>03</span><p><strong>Review</strong>Reproducible results</p></div>
          </div>
        </section>

        <section className="auth-panel">
          <div className="auth-card">
            <p className="eyebrow">Secure workspace</p>
            <h2>{mode === "login" ? "Welcome back" : "Create your account"}</h2>
            <p className="subtle">{mode === "login" ? "Continue to your repository verification workspace." : "Start collecting verifiable repository evidence."}</p>
            <div className="auth-tabs" role="tablist">
              <button className={mode === "login" ? "active" : ""} onClick={() => { setMode("login"); setError(""); }}>Sign in</button>
              <button className={mode === "register" ? "active" : ""} onClick={() => { setMode("register"); setError(""); }}>Register</button>
            </div>
            <form onSubmit={submit} className="stack-form">
              {mode === "register" && <label>Full name<input name="name" minLength={2} maxLength={100} placeholder="Your name" required /></label>}
              <label>Email address<input type="email" name="email" placeholder="you@example.com" autoComplete="email" required /></label>
              <label>Password<input type="password" name="password" minLength={12} maxLength={128} placeholder="At least 12 characters" autoComplete={mode === "login" ? "current-password" : "new-password"} required /></label>
              {mode === "register" && <label>Confirm password<input type="password" name="password_confirmation" minLength={12} maxLength={128} placeholder="Repeat your password" autoComplete="new-password" required /></label>}
              {error && <div className="alert error" role="alert">{error}</div>}
              <button className="primary-button full" disabled={busy}>{busy ? "Please wait…" : mode === "login" ? "Sign in to Inspectra" : "Create account"}<Icon name="arrow" size={18} /></button>
            </form>
          </div>
        </section>
      </main>
    </>
  );
}
