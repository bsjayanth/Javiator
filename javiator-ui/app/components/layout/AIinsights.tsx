"use client";

import { useEffect, useState } from "react";
import {
  AlertTriangle,
  Brain,
  Fuel,
  Gauge,
  Route,
  Send,
  Sparkles,
} from "lucide-react";

import { apiFetch } from "@/services/api";

type InsightItem = {
  category: string;
  severity: "info" | "warning" | "critical";
  title: string;
  message: string;
};

type InsightsResponse = {
  insights: InsightItem[];
  copilot_mode: "gemini_grounded" | "telemetry_fallback";
  generated_at: string;
};

type CopilotResponse = {
  question: string;
  answer: string;
  mode: "gemini_grounded" | "telemetry_fallback";
  model: string;
  generated_at: string;
};

type Props = {
  darkMode: boolean;
};

const QUICK_PROMPTS = [
  "Which orders are at delay risk?",
  "Any low fuel alerts?",
  "Summarize optimizer savings",
];

function getInsightIcon(category: string) {
  switch (category) {
    case "fuel":
      return Fuel;
    case "delay_risk":
      return AlertTriangle;
    case "optimization":
    case "dispatch":
      return Route;
    case "utilization":
      return Gauge;
    default:
      return Brain;
  }
}

export default function AIinsights({ darkMode }: Props) {
  const [insights, setInsights] = useState<InsightItem[]>([]);
  const [copilotMode, setCopilotMode] = useState<
    "gemini_grounded" | "telemetry_fallback"
  >("telemetry_fallback");
  const [loadingInsights, setLoadingInsights] = useState(true);

  const [question, setQuestion] = useState("");
  const [asking, setAsking] = useState(false);
  const [copilotReply, setCopilotReply] = useState<CopilotResponse | null>(null);
  const [copilotError, setCopilotError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;

    const loadInsights = async () => {
      try {
        const data = (await apiFetch(
          "/api/analytics/insights/"
        )) as InsightsResponse;
        if (!cancelled) {
          setInsights(Array.isArray(data?.insights) ? data.insights : []);
          if (data?.copilot_mode) {
            setCopilotMode(data.copilot_mode);
          }
        }
      } catch (err) {
        console.error("Failed to fetch live insights:", err);
      } finally {
        if (!cancelled) {
          setLoadingInsights(false);
        }
      }
    };

    void loadInsights();
    const interval = setInterval(() => {
      void loadInsights();
    }, 15_000);

    return () => {
      cancelled = true;
      clearInterval(interval);
    };
  }, []);

  const submitQuestion = async (rawPrompt: string) => {
    const trimmed = rawPrompt.trim();
    if (!trimmed || asking) return;

    setAsking(true);
    setCopilotError(null);
    setQuestion(trimmed);

    try {
      const data = (await apiFetch("/api/analytics/copilot/", {
        method: "POST",
        body: JSON.stringify({ question: trimmed }),
      })) as CopilotResponse;
      setCopilotReply(data);
      setCopilotMode(data.mode);
    } catch (err) {
      setCopilotError(
        err instanceof Error ? err.message : "Unable to query copilot"
      );
    } finally {
      setAsking(false);
    }
  };

  const severityAccent = (severity: InsightItem["severity"]) => {
    if (severity === "critical") {
      return darkMode ? "text-rose-400" : "text-rose-600";
    }
    if (severity === "warning") {
      return darkMode ? "text-amber-400" : "text-amber-600";
    }
    return darkMode ? "text-[#A1A1AA]" : "text-[#6B7280]";
  };

  return (
    <div
      className={`rounded-3xl border p-5 transition-colors space-y-5 ${
        darkMode
          ? "bg-[#111111] border-white/[0.06]"
          : "bg-white border-[#E5E7EB]"
      }`}
    >
      {/* Header */}
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-center gap-3 min-w-0">
          <div
            className={`w-10 h-10 shrink-0 rounded-2xl border flex items-center justify-center ${
              darkMode
                ? "bg-[#171717] border-white/[0.06] text-[#D4D4D8]"
                : "bg-[#F8FAFC] border-[#E5E7EB] text-[#4B5563]"
            }`}
          >
            <Brain className="w-5 h-5" />
          </div>

          <div className="min-w-0">
            <h3
              className={`text-lg font-semibold tracking-tight ${
                darkMode ? "text-[#F5F5F5]" : "text-[#111827]"
              }`}
            >
              Operations Copilot
            </h3>
            <p
              className={`text-xs mt-0.5 ${
                darkMode ? "text-[#A1A1AA]" : "text-[#6B7280]"
              }`}
            >
              Live DB-grounded intelligence
            </p>
          </div>
        </div>

        <span
          className={`shrink-0 px-2.5 py-1 rounded-full text-[10px] font-semibold uppercase tracking-wider border ${
            copilotMode === "gemini_grounded"
              ? darkMode
                ? "bg-emerald-500/15 text-emerald-300 border-emerald-500/25"
                : "bg-emerald-50 text-emerald-700 border-emerald-200"
              : darkMode
                ? "bg-[#171717] text-[#A1A1AA] border-white/[0.08]"
                : "bg-[#F8FAFC] text-[#4B5563] border-[#E5E7EB]"
          }`}
        >
          {copilotMode === "gemini_grounded" ? "Gemini AI" : "Telemetry Rules"}
        </span>
      </div>

      {/* Interactive Copilot Box */}
      <div
        className={`rounded-2xl border p-3.5 space-y-3 ${
          darkMode
            ? "bg-[#171717] border-white/[0.06]"
            : "bg-[#F8FAFC] border-[#E5E7EB]"
        }`}
      >
        <div className="flex flex-wrap gap-1.5">
          {QUICK_PROMPTS.map((prompt) => (
            <button
              key={prompt}
              type="button"
              disabled={asking}
              onClick={() => void submitQuestion(prompt)}
              className={`px-2.5 py-1 rounded-xl text-[11px] font-medium border transition-colors disabled:opacity-50 ${
                darkMode
                  ? "bg-[#111111] border-white/[0.06] text-[#D4D4D8] hover:border-white/[0.15]"
                  : "bg-white border-[#E5E7EB] text-[#374151] hover:bg-[#F3F4F6]"
              }`}
            >
              {prompt}
            </button>
          ))}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            void submitQuestion(question);
          }}
          className="flex items-center gap-2"
        >
          <input
            type="text"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Ask about fleet risks, fuel, routes..."
            className={`flex-1 h-9 rounded-xl border px-3 text-xs outline-none ${
              darkMode
                ? "bg-[#111111] border-white/[0.08] text-[#FAFAFA] placeholder:text-[#71717A]"
                : "bg-white border-[#E5E7EB] text-[#111827] placeholder:text-[#9CA3AF]"
            }`}
          />
          <button
            type="submit"
            disabled={asking || !question.trim()}
            title="Ask Copilot"
            className={`h-9 w-9 shrink-0 rounded-xl flex items-center justify-center transition-colors disabled:opacity-50 ${
              darkMode
                ? "bg-[#FAFAFA] text-[#111111] hover:bg-white"
                : "bg-[#111827] text-white hover:bg-[#1F2937]"
            }`}
          >
            {asking ? (
              <Sparkles className="w-4 h-4 animate-pulse" />
            ) : (
              <Send className="w-3.5 h-3.5" />
            )}
          </button>
        </form>

        {copilotError && (
          <p className="text-xs text-rose-400">{copilotError}</p>
        )}

        {copilotReply && (
          <div
            className={`rounded-xl border p-3 text-xs leading-relaxed whitespace-pre-line ${
              darkMode
                ? "bg-[#111111] border-white/[0.06] text-[#E4E4E7]"
                : "bg-white border-[#E5E7EB] text-[#1F2937]"
            }`}
          >
            {copilotReply.answer}
          </div>
        )}
      </div>

      {/* Live Telemetry Insight Cards */}
      <div className="space-y-2.5">
        {loadingInsights ? (
          <p
            className={`text-xs text-center py-4 ${
              darkMode ? "text-[#71717A]" : "text-[#9CA3AF]"
            }`}
          >
            Analyzing live fleet telemetry…
          </p>
        ) : insights.length === 0 ? (
          <p
            className={`text-xs text-center py-4 ${
              darkMode ? "text-[#71717A]" : "text-[#9CA3AF]"
            }`}
          >
            No operational alerts detected.
          </p>
        ) : (
          insights.map((insight, index) => {
            const Icon = getInsightIcon(insight.category);
            return (
              <div
                key={`${insight.category}-${index}`}
                className={`rounded-2xl border p-4 transition-all duration-200 hover:translate-x-0.5 ${
                  darkMode
                    ? "bg-[#171717] border-white/[0.06] hover:border-white/[0.09]"
                    : "bg-[#F8FAFC] border-[#E5E7EB] hover:border-[#D1D5DB]"
                }`}
              >
                <div className="flex gap-3">
                  <div className="mt-0.5 shrink-0">
                    <Icon
                      className={`w-4 h-4 ${severityAccent(insight.severity)}`}
                    />
                  </div>
                  <div className="min-w-0">
                    <h4
                      className={`text-sm font-semibold ${
                        darkMode ? "text-[#F5F5F5]" : "text-[#111827]"
                      }`}
                    >
                      {insight.title}
                    </h4>
                    <p
                      className={`text-[12px] mt-1 leading-relaxed ${
                        darkMode ? "text-[#A1A1AA]" : "text-[#6B7280]"
                      }`}
                    >
                      {insight.message}
                    </p>
                  </div>
                </div>
              </div>
            );
          })
        )}
      </div>
    </div>
  );
}
