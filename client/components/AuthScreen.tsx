import { FormEvent, useMemo, useState } from "react";
import Head from "next/head";
import { useRouter } from "next/router";
import { useAuth } from "@/context/AuthContext";
import { Icon } from "@/components/Icons";

type RegistrationRole = "developer" | "reviewer";

const initialState: { name: string; email: string; password: string; passwordConfirmation: string; role: RegistrationRole } = {
  name: "",
  email: "",
  password: "",
  passwordConfirmation: "",
  role: "developer",
};

export function AuthScreen() {
  const { login, register } = useAuth();
  const router = useRouter();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [formState, setFormState] = useState(initialState);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});

  const showPasswordConfirmation = mode === "register";
  const formIsValid = useMemo(() => {
    if (!formState.email || !formState.password) return false;
    if (showPasswordConfirmation) {
      if (!formState.name || !formState.passwordConfirmation) return false;
      if (formState.password !== formState.passwordConfirmation) return false;
      if (formState.password.length < 12) return false;
    }
    return true;
  }, [formState, showPasswordConfirmation]);

  function resetForm(nextMode: "login" | "register") {
    setMode(nextMode);
    setError("");
    setFieldErrors({});
    setFormState(initialState);
  }

  function handleChange(event: React.ChangeEvent<HTMLInputElement>) {
    const { name, value } = event.target;
    setFormState((current) => ({ ...current, [name]: value }));
    setFieldErrors((current) => ({ ...current, [name]: "" }));
    setError("");
  }

  function validateFields() {
    const errors: Record<string, string> = {};
    if (!formState.email.trim()) {
      errors.email = "Email is required.";
    }
    if (!formState.password) {
      errors.password = "Password is required.";
    } else if (mode === "register" && formState.password.length < 12) {
      errors.password = "Password must be at least 12 characters.";
    }
    if (mode === "register") {
      if (!formState.name.trim()) {
        errors.name = "Full name is required.";
      }
      if (!formState.passwordConfirmation) {
        errors.passwordConfirmation = "Please confirm your password.";
      } else if (formState.password !== formState.passwordConfirmation) {
        errors.passwordConfirmation = "Passwords do not match.";
      }
    }
    setFieldErrors(errors);
    return Object.keys(errors).length === 0;
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!validateFields()) return;
    setBusy(true);
    setError("");

    try {
      if (mode === "login") {
        await login(formState.email, formState.password);
      } else {
        await register({
          name: formState.name,
          email: formState.email,
          password: formState.password,
          password_confirmation: formState.passwordConfirmation,
          role: formState.role,
        });
      }
      router.push("/");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Unable to continue");
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <Head><title>{mode === "login" ? "Sign in" : "Register"} | Inspectra</title></Head>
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
              <button type="button" className={mode === "login" ? "active" : ""} onClick={() => resetForm("login")} role="tab" aria-selected={mode === "login"} aria-controls="auth-form">Sign in</button>
              <button type="button" className={mode === "register" ? "active" : ""} onClick={() => resetForm("register")} role="tab" aria-selected={mode === "register"} aria-controls="auth-form">Register</button>
            </div>
            <form id="auth-form" onSubmit={submit} className="stack-form" noValidate>
              {mode === "register" && (
                <><fieldset className="role-choice"><legend>Choose your workspace</legend><button type="button" className={formState.role === "developer" ? "active" : ""} onClick={() => setFormState((current) => ({ ...current, role: "developer" }))}><Icon name="code" size={18} /><span><strong>Developer</strong><small>Submit repositories, run analysis, and create reports.</small></span></button><button type="button" className={formState.role === "reviewer" ? "active" : ""} onClick={() => setFormState((current) => ({ ...current, role: "reviewer" }))}><Icon name="check" size={18} /><span><strong>HR reviewer</strong><small>Review submitted reports and record decisions.</small></span></button></fieldset><p className="role-note"><Icon name="shield" size={15} />Administrator access is assigned by an existing administrator to keep the system secure.</p><label htmlFor="name">Full name
                  <input id="name" name="name" value={formState.name} onChange={handleChange} minLength={2} maxLength={100} placeholder="Your name" autoComplete="name" required aria-required="true" aria-invalid={!!fieldErrors.name} aria-describedby={fieldErrors.name ? "name-error" : undefined} />
                  {fieldErrors.name && <span className="field-error" id="name-error">{fieldErrors.name}</span>}
                </label></>
              )}
              <label htmlFor="email">Email address
                <input id="email" type="email" name="email" value={formState.email} onChange={handleChange} placeholder="you@example.com" autoComplete="email" required aria-required="true" aria-invalid={!!fieldErrors.email} aria-describedby={fieldErrors.email ? "email-error" : undefined} />
                {fieldErrors.email && <span className="field-error" id="email-error">{fieldErrors.email}</span>}
              </label>
              <label htmlFor="password">Password
                <input id="password" type="password" name="password" value={formState.password} onChange={handleChange} minLength={12} maxLength={128} placeholder="At least 12 characters" autoComplete={mode === "login" ? "current-password" : "new-password"} required aria-required="true" aria-invalid={!!fieldErrors.password} aria-describedby={fieldErrors.password ? "password-error" : "password-help"} />
                <span className="helper-text" id="password-help">Use 12 or more characters for a stronger password.</span>
                {fieldErrors.password && <span className="field-error" id="password-error">{fieldErrors.password}</span>}
              </label>
              {showPasswordConfirmation && (
                <label htmlFor="password_confirmation">Confirm password
                  <input id="password_confirmation" type="password" name="passwordConfirmation" value={formState.passwordConfirmation} onChange={handleChange} minLength={12} maxLength={128} placeholder="Repeat your password" autoComplete="new-password" required aria-required="true" aria-invalid={!!fieldErrors.passwordConfirmation} aria-describedby={fieldErrors.passwordConfirmation ? "password_confirmation-error" : undefined} />
                  {fieldErrors.passwordConfirmation && <span className="field-error" id="password_confirmation-error">{fieldErrors.passwordConfirmation}</span>}
                </label>
              )}
              {error && <div className="alert error" role="alert" aria-live="assertive">{error}</div>}
              <button className="primary-button full" disabled={busy || !formIsValid} type="submit">
                {busy ? "Please wait…" : mode === "login" ? "Sign in to Inspectra" : "Create account"}
                <Icon name="arrow" size={18} />
              </button>
            </form>
            {mode === "register" && <p className="subtle" style={{ marginTop: 12 }}>We will never share your email without your permission.</p>}
          </div>
        </section>
      </main>
    </>
  );
}
