"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import { API_BASE } from "@/services/api";

const DEMO_ACCOUNTS = [
  { label: "Operations Manager", username: "demo_manager", role: "Full dispatch & AI" },
  { label: "Driver", username: "demo_driver", role: "Route & telemetry" },
  { label: "Client", username: "demo_client", role: "Read-only tracking" },
] as const;

const DEMO_PASSWORD =
  process.env.NEXT_PUBLIC_DEMO_PASSWORD || "JaviatorDemo2026!";

export default function LoginPage() {
  const router = useRouter();

  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [backendState, setBackendState] = useState<
    "checking" | "online" | "waking"
  >("checking");

  useEffect(() => {
    let cancelled = false;

    const pingHealth = async () => {
      try {
        const res = await fetch(`${API_BASE}/healthz/`);
        if (!cancelled) {
          setBackendState(res.ok ? "online" : "waking");
        }
      } catch {
        if (!cancelled) {
          setBackendState("waking");
        }
      }
    };

    void pingHealth();
    return () => {
      cancelled = true;
    };
  }, []);

  const performLogin = async (loginUsername: string, loginPassword: string) => {
    try {
      setLoading(true);
      setError("");

      const response = await fetch(`${API_BASE}/api/users/login/`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          username: loginUsername,
          password: loginPassword,
        }),
      });

      const data = await response.json();

      if (!response.ok) {
        setError(data.error || "Invalid credentials");
        return;
      }

      localStorage.setItem("access", data.access);
      localStorage.setItem("refresh", data.refresh);
      localStorage.setItem("username", data.username);

      router.push("/");
    } catch (err: unknown) {
      setError(
        err instanceof Error
          ? `${err.message} (backend may still be waking up on free tier)`
          : "Login failed"
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen w-screen bg-[#050505] flex items-center justify-center px-4 py-8">
      <div className="w-full max-w-[440px] rounded-3xl border border-white/[0.06] bg-[#111111] p-8 sm:p-10 shadow-[0_32px_80px_rgba(0,0,0,0.55)]">
        {/* LOGO & STATUS */}
        <div className="flex items-center justify-between gap-4 mb-6">
          <div className="w-12 h-12 rounded-2xl bg-[#151515] border border-white/[0.06] flex items-center justify-center">
            <span className="text-white font-bold text-lg">J</span>
          </div>

          <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full bg-[#151515] border border-white/[0.06] text-[11px] text-[#A1A1AA]">
            <span
              className={`h-2 w-2 rounded-full ${
                backendState === "online"
                  ? "bg-emerald-500"
                  : "bg-amber-400 animate-pulse"
              }`}
            />
            {backendState === "online"
              ? "Control tower online"
              : backendState === "checking"
                ? "Checking backend..."
                : "Waking free-tier API (~30–50s)"}
          </div>
        </div>

        {/* TITLE */}
        <h1 className="text-3xl text-[#FAFAFA] font-bold tracking-tight">
          Javiator
        </h1>
        <p className="text-[#A1A1AA] mt-2 text-sm">
          AI-assisted logistics intelligence · interactive simulation demo
        </p>

        {/* FORM */}
        <div className="mt-7 space-y-4">
          <div>
            <label className="text-[11px] font-medium uppercase tracking-wider text-[#71717A]">
              Username
            </label>
            <input
              placeholder="demo_manager"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              onKeyDown={(e) =>
                e.key === "Enter" && void performLogin(username, password)
              }
              className="mt-1.5 w-full h-12 rounded-xl bg-[#0D0D0D] border border-white/[0.06] px-4 text-[#FAFAFA] outline-none focus:border-white/[0.12] transition-colors"
            />
          </div>

          <div>
            <label className="text-[11px] font-medium uppercase tracking-wider text-[#71717A]">
              Password
            </label>
            <input
              type="password"
              placeholder="••••••••"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              onKeyDown={(e) =>
                e.key === "Enter" && void performLogin(username, password)
              }
              className="mt-1.5 w-full h-12 rounded-xl bg-[#0D0D0D] border border-white/[0.06] px-4 text-[#FAFAFA] outline-none focus:border-white/[0.12] transition-colors"
            />
          </div>

          {error && <p className="text-red-400 text-sm">{error}</p>}

          <button
            type="button"
            onClick={() => void performLogin(username, password)}
            disabled={loading}
            className="w-full h-12 rounded-xl bg-[#FAFAFA] text-[#111111] font-semibold transition-all duration-200 hover:bg-white disabled:opacity-60"
          >
            {loading ? "Authenticating..." : "Sign in"}
          </button>
        </div>

        {/* ONE-CLICK DEMO ROLES */}
        <div className="mt-7 pt-6 border-t border-white/[0.06]">
          <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-[#71717A] mb-3">
            One-click demo roles (seeded portfolio accounts)
          </p>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
            {DEMO_ACCOUNTS.map((demo) => (
              <button
                key={demo.username}
                type="button"
                disabled={loading}
                onClick={() => {
                  setUsername(demo.username);
                  setPassword(DEMO_PASSWORD);
                  void performLogin(demo.username, DEMO_PASSWORD);
                }}
                className="rounded-xl border border-white/[0.08] bg-[#151515] hover:bg-[#1C1C1C] px-3 py-2.5 text-left transition-colors disabled:opacity-50"
              >
                <p className="text-xs font-semibold text-[#FAFAFA]">
                  {demo.label}
                </p>
                <p className="text-[10px] text-[#71717A] mt-0.5">{demo.role}</p>
              </button>
            ))}
          </div>
        </div>

        {/* FOOTER */}
        <p className="mt-7 text-center text-[11px] text-[#52525B]">
          ML ETA prediction · SciPy Hungarian dispatch · live telemetry simulation
        </p>
      </div>
    </div>
  );
}
