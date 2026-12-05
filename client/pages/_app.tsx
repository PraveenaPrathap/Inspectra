import "@/styles/globals.css";
import type { AppProps } from "next/app";
import { useEffect, useState } from "react";
import { useRouter } from "next/router";
import { AuthProvider, useAuth } from "@/context/AuthContext";
import { ToastProvider } from "@/context/ToastContext";

type Theme = "light" | "dark";

function ThemeToggle() {
  const router = useRouter();
  const { user } = useAuth();
  const [theme, setTheme] = useState<Theme>("light");

  useEffect(() => {
    const savedTheme = window.localStorage.getItem("inspectra-theme");
    const nextTheme: Theme = savedTheme === "dark" ? "dark" : "light";
    setTheme(nextTheme);
    document.documentElement.dataset.theme = nextTheme;
  }, []);

  function toggleTheme() {
    const nextTheme: Theme = theme === "light" ? "dark" : "light";
    setTheme(nextTheme);
    document.documentElement.dataset.theme = nextTheme;
    window.localStorage.setItem("inspectra-theme", nextTheme);
  }

  const recruiterWorkspace = user?.role === "reviewer" && ["/", "/recruiter", "/opportunities", "/notifications", "/external-evaluations"].includes(router.pathname);
  return <button className={`theme-toggle${recruiterWorkspace ? " recruiter-theme-toggle" : ""}`} type="button" onClick={toggleTheme} aria-label={`Switch to ${theme === "light" ? "dark" : "light"} theme`} title="Change colour theme">
    <span aria-hidden="true">{theme === "light" ? "☾" : "☀"}</span>
    {theme === "light" ? "Dark mode" : "Light mode"}
  </button>;
}

export default function App({ Component, pageProps }: AppProps) {
  return (
    <ToastProvider>
      <AuthProvider>
        <Component {...pageProps} />
        <ThemeToggle />
      </AuthProvider>
    </ToastProvider>
  );
}
