import { createContext, useCallback, useContext, useState } from "react";

type ToastValue = {
  show: (message: string) => void;
};

const ToastContext = createContext<ToastValue | null>(null);

export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [toasts, setToasts] = useState<string[]>([]);

  const show = useCallback((message: string) => {
    setToasts((t) => [...t, message]);
    // auto-dismiss after 4s
    setTimeout(() => setToasts((t) => t.slice(1)), 4000);
  }, []);

  return (
    <ToastContext.Provider value={{ show }}>
      {children}
      <div style={{ position: "fixed", right: 16, top: 16, zIndex: 9999 }}>
        {toasts.map((m, i) => (
          <div key={i} style={{ marginBottom: 8, background: "#111827", color: "#fff", padding: "8px 12px", borderRadius: 6, boxShadow: "0 2px 8px rgba(0,0,0,0.12)" }}>
            {m}
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast() {
  const ctx = useContext(ToastContext);
  if (!ctx) throw new Error("useToast must be used inside ToastProvider");
  return ctx;
}

export default ToastContext;
