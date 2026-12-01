"use client";

import { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  BrainCircuit,
  Fuel,
  Gauge,
  Package,
  Route,
  Trophy,
  Truck,
} from "lucide-react";

import { apiFetch } from "@/services/api";

type LeaderboardVehicle = {
  id: number;
  vehicle_name: string;
  driver_name: string;
  efficiency_score: number;
  total_deliveries: number;
  avg_speed: number;
  fuel_consumed: number;
  total_distance: number;
  fuel_level?: number;
  is_moving?: boolean;
};

type EtaModelSummary = {
  model_type?: string;
  training_data?: string;
  ml_mae_minutes?: number;
  baseline_mae_minutes?: number;
  mae_improvement_pct?: number;
  ml_r2?: number;
};

type OptimizerSummary = {
  algorithm?: string;
  runs?: number;
  total_pairs_matched?: number;
  cumulative_distance_saved_km?: number;
};

type RoutingCacheStats = {
  hits?: number;
  misses?: number;
  entries?: number;
};

type Metrics = {
  total_vehicles: number;
  active_vehicles: number;
  idle_vehicles: number;
  total_orders: number;
  pending_orders?: number;
  completed_orders: number;
  in_transit_orders: number;
  avg_fuel: number;
  fleet_utilization: number;
  avg_efficiency: number;
  total_distance: number;
  total_fuel_consumed: number;
  total_deliveries: number;
  avg_speed: number;
  leaderboard: LeaderboardVehicle[];
  ai_insights: string[];
  eta_model?: EtaModelSummary;
  dispatch_optimizer?: OptimizerSummary;
  routing_cache?: RoutingCacheStats;
};

type Props = {
  darkMode: boolean;
};

export default function AnalyticsDashboard({ darkMode }: Props) {
  const [metrics, setMetrics] = useState<Metrics | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;

    const loadMetrics = async () => {
      try {
        const data = (await apiFetch("/api/analytics/dashboard/")) as Metrics;
        if (!cancelled) {
          setMetrics(data);
          setError(null);
        }
      } catch (err) {
        if (!cancelled) {
          setError(
            err instanceof Error ? err.message : "Failed to load analytics"
          );
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    };

    void loadMetrics();
    const interval = setInterval(() => {
      void loadMetrics();
    }, 10_000);

    return () => {
      cancelled = true;
      clearInterval(interval);
    };
  }, []);

  const card = `rounded-3xl border p-5 lg:p-6 shadow-sm transition-colors ${
    darkMode
      ? "bg-[#111111] border-white/[0.06]"
      : "bg-white border-[#E5E7EB]"
  }`;

  const subCard = `rounded-2xl border p-4 transition-colors ${
    darkMode
      ? "bg-[#171717] border-white/[0.06]"
      : "bg-[#F8FAFC] border-[#E5E7EB]"
  }`;

  const labelCls = darkMode ? "text-[#A1A1AA]" : "text-[#6B7280]";
  const titleCls = darkMode ? "text-[#F5F5F5]" : "text-[#111827]";

  const iconBox = `flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl border ${
    darkMode
      ? "border-white/[0.06] bg-[#171717] text-[#D4D4D8]"
      : "border-[#E5E7EB] bg-[#F8FAFC] text-[#4B5563]"
  }`;

  const gridStroke = darkMode ? "rgba(255,255,255,0.06)" : "#E5E7EB";
  const axisStroke = darkMode ? "#71717A" : "#6B7280";
  const tooltipBg = darkMode ? "#171717" : "#FFFFFF";
  const tooltipBorder = darkMode ? "rgba(255,255,255,0.08)" : "#E5E7EB";

  if (loading) {
    return (
      <div className={`text-center text-sm font-medium py-10 ${card}`}>
        <p className={labelCls}>Loading live analytics…</p>
      </div>
    );
  }

  if (error || !metrics) {
    return (
      <div className={`text-center text-sm font-medium py-10 ${card}`}>
        <p className={labelCls}>
          {error || "Analytics metrics are currently unavailable."}
        </p>
      </div>
    );
  }

  const vehicleData = [
    { name: "Assigned / Active", value: metrics.active_vehicles || 0 },
    { name: "Idle / Available", value: metrics.idle_vehicles || 0 },
  ];

  const orderData = [
    { name: "Pending", orders: metrics.pending_orders || 0 },
    { name: "In Transit", orders: metrics.in_transit_orders || 0 },
    { name: "Delivered", orders: metrics.completed_orders || 0 },
  ];

  const leaderboard = Array.isArray(metrics.leaderboard)
    ? metrics.leaderboard
    : [];

  const pieColors = darkMode
    ? ["#3B82F6", "#3F3F46"]
    : ["#2563EB", "#CBD5E1"];

  const barFill = darkMode ? "#60A5FA" : "#2563EB";
  const hasVehicles = metrics.total_vehicles > 0;

  return (
    <div className="space-y-5 lg:space-y-6">
      {/* Top summary row */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-4 lg:gap-5">
        <div className={card}>
          <div className="flex items-start justify-between gap-3">
            <div>
              <p className={`text-sm font-medium ${labelCls}`}>
                Total vehicles
              </p>
              <h2
                className={`text-4xl font-bold tracking-tight mt-3 tabular-nums ${titleCls}`}
              >
                {metrics.total_vehicles}
              </h2>
            </div>
            <div className={iconBox}>
              <Truck size={22} />
            </div>
          </div>
        </div>

        <div className={card}>
          <div className="flex items-start justify-between gap-3">
            <div>
              <p className={`text-sm font-medium ${labelCls}`}>Total orders</p>
              <h2
                className={`text-4xl font-bold tracking-tight mt-3 tabular-nums ${titleCls}`}
              >
                {metrics.total_orders}
              </h2>
            </div>
            <div className={iconBox}>
              <Package size={22} />
            </div>
          </div>
        </div>

        <div className={card}>
          <div className="flex items-start justify-between gap-3">
            <div>
              <p className={`text-sm font-medium ${labelCls}`}>
                Fleet utilization
              </p>
              <h2
                className={`text-4xl font-bold tracking-tight mt-3 tabular-nums ${titleCls}`}
              >
                {metrics.fleet_utilization}%
              </h2>
            </div>
            <div className={iconBox}>
              <Gauge size={22} />
            </div>
          </div>
        </div>

        <div className={card}>
          <div className="flex items-start justify-between gap-3">
            <div>
              <p className={`text-sm font-medium ${labelCls}`}>Avg fuel</p>
              <h2
                className={`text-4xl font-bold tracking-tight mt-3 tabular-nums ${titleCls}`}
              >
                {metrics.avg_fuel}%
              </h2>
            </div>
            <div className={iconBox}>
              <Fuel size={22} />
            </div>
          </div>
        </div>
      </div>

      {/* Charts row */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4 lg:gap-5">
        {/* Fleet allocation pie chart */}
        <div className={card}>
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className={`text-base font-semibold ${titleCls}`}>
                Fleet Allocation
              </h3>
              <p className={`text-xs mt-1 ${labelCls}`}>
                Live database split between assigned and available assets
              </p>
            </div>
          </div>

          {hasVehicles ? (
            <div className="h-[220px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={vehicleData}
                    dataKey="value"
                    nameKey="name"
                    cx="50%"
                    cy="50%"
                    innerRadius={56}
                    outerRadius={84}
                    paddingAngle={4}
                  >
                    {vehicleData.map((entry, idx) => (
                      <Cell
                        key={entry.name}
                        fill={pieColors[idx % pieColors.length]}
                      />
                    ))}
                  </Pie>
                  <Tooltip
                    contentStyle={{
                      backgroundColor: tooltipBg,
                      borderColor: tooltipBorder,
                      borderRadius: 12,
                      fontSize: 12,
                    }}
                  />
                </PieChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="h-[220px] flex items-center justify-center">
              <p className={`text-sm ${labelCls}`}>
                Add vehicles to view fleet allocation
              </p>
            </div>
          )}

          <div className="mt-2 flex items-center justify-center gap-6 text-xs">
            <span className="flex items-center gap-2">
              <span className="h-2.5 w-2.5 rounded-full bg-[#3B82F6]" />
              <span className={labelCls}>
                Assigned ({metrics.active_vehicles})
              </span>
            </span>
            <span className="flex items-center gap-2">
              <span
                className={`h-2.5 w-2.5 rounded-full ${
                  darkMode ? "bg-[#3F3F46]" : "bg-[#CBD5E1]"
                }`}
              />
              <span className={labelCls}>Idle ({metrics.idle_vehicles})</span>
            </span>
          </div>
        </div>

        {/* Order lifecycle bar chart */}
        <div className={card}>
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className={`text-base font-semibold ${titleCls}`}>
                Order Lifecycle Distribution
              </h3>
              <p className={`text-xs mt-1 ${labelCls}`}>
                Pending, active delivery, and completed orders
              </p>
            </div>
          </div>

          <div className="h-[220px] w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={orderData}>
                <CartesianGrid strokeDasharray="3 3" stroke={gridStroke} />
                <XAxis
                  dataKey="name"
                  stroke={axisStroke}
                  tick={{ fontSize: 12 }}
                />
                <YAxis
                  allowDecimals={false}
                  stroke={axisStroke}
                  tick={{ fontSize: 12 }}
                />
                <Tooltip
                  contentStyle={{
                    backgroundColor: tooltipBg,
                    borderColor: tooltipBorder,
                    borderRadius: 12,
                    fontSize: 12,
                  }}
                />
                <Bar dataKey="orders" fill={barFill} radius={[8, 8, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* ML ETA & Optimizer benchmark strip */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4 lg:gap-5">
        <div className={card}>
          <div className="flex items-center gap-3 mb-4">
            <div className={iconBox}>
              <BrainCircuit size={20} />
            </div>
            <div>
              <h3 className={`text-base font-semibold ${titleCls}`}>
                Predictive ETA Model Benchmark
              </h3>
              <p className={`text-xs mt-0.5 ${labelCls}`}>
                {metrics.eta_model?.model_type || "GradientBoostingRegressor"} ·
                synthetic Bengaluru corridors
              </p>
            </div>
          </div>

          <div className="grid grid-cols-3 gap-3">
            <div className={subCard}>
              <p className={`text-[11px] uppercase tracking-wider ${labelCls}`}>
                Held-out MAE
              </p>
              <p className={`text-xl font-bold mt-1 tabular-nums ${titleCls}`}>
                {metrics.eta_model?.ml_mae_minutes ?? "—"} min
              </p>
              <p className={`text-[11px] mt-1 ${labelCls}`}>
                vs {metrics.eta_model?.baseline_mae_minutes ?? "—"} min baseline
              </p>
            </div>

            <div className={subCard}>
              <p className={`text-[11px] uppercase tracking-wider ${labelCls}`}>
                Error Reduction
              </p>
              <p className="text-xl font-bold mt-1 tabular-nums text-emerald-400">
                {metrics.eta_model?.mae_improvement_pct != null
                  ? `-${metrics.eta_model.mae_improvement_pct}%`
                  : "—"}
              </p>
              <p className={`text-[11px] mt-1 ${labelCls}`}>
                over distance×3
              </p>
            </div>

            <div className={subCard}>
              <p className={`text-[11px] uppercase tracking-wider ${labelCls}`}>
                Test R²
              </p>
              <p className={`text-xl font-bold mt-1 tabular-nums ${titleCls}`}>
                {metrics.eta_model?.ml_r2 != null
                  ? metrics.eta_model.ml_r2.toFixed(3)
                  : "—"}
              </p>
              <p className={`text-[11px] mt-1 ${labelCls}`}>600 held-out</p>
            </div>
          </div>
        </div>

        <div className={card}>
          <div className="flex items-center gap-3 mb-4">
            <div className={iconBox}>
              <Route size={20} />
            </div>
            <div>
              <h3 className={`text-base font-semibold ${titleCls}`}>
                Dispatch Optimizer & Route Cache
              </h3>
              <p className={`text-xs mt-0.5 ${labelCls}`}>
                SciPy Hungarian global matcher & LRU OpenRouteService cache
              </p>
            </div>
          </div>

          <div className="grid grid-cols-3 gap-3">
            <div className={subCard}>
              <p className={`text-[11px] uppercase tracking-wider ${labelCls}`}>
                Batch Runs
              </p>
              <p className={`text-xl font-bold mt-1 tabular-nums ${titleCls}`}>
                {metrics.dispatch_optimizer?.runs ?? 0}
              </p>
              <p className={`text-[11px] mt-1 ${labelCls}`}>
                {metrics.dispatch_optimizer?.total_pairs_matched ?? 0} matched
              </p>
            </div>

            <div className={subCard}>
              <p className={`text-[11px] uppercase tracking-wider ${labelCls}`}>
                Saved vs Greedy
              </p>
              <p className="text-xl font-bold mt-1 tabular-nums text-emerald-400">
                {metrics.dispatch_optimizer?.cumulative_distance_saved_km ?? 0}{" "}
                km
              </p>
              <p className={`text-[11px] mt-1 ${labelCls}`}>deadhead saved</p>
            </div>

            <div className={subCard}>
              <p className={`text-[11px] uppercase tracking-wider ${labelCls}`}>
                ORS Cache Hits
              </p>
              <p className={`text-xl font-bold mt-1 tabular-nums ${titleCls}`}>
                {metrics.routing_cache?.hits ?? 0}
              </p>
              <p className={`text-[11px] mt-1 ${labelCls}`}>
                {metrics.routing_cache?.entries ?? 0} cached legs
              </p>
            </div>
          </div>
        </div>
      </div>

      {/* Driver efficiency leaderboard */}
      <div className={card}>
        <div className="flex items-center gap-3 mb-4">
          <div className={iconBox}>
            <Trophy size={20} />
          </div>
          <div>
            <h3 className={`text-base font-semibold ${titleCls}`}>
              Fleet Efficiency Leaderboard
            </h3>
            <p className={`text-xs mt-0.5 ${labelCls}`}>
              Ranked by completed deliveries and live efficiency score
            </p>
          </div>
        </div>

        {leaderboard.length === 0 ? (
          <p className={`text-sm py-6 text-center ${labelCls}`}>
            No fleet telemetry recorded yet.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr
                  className={`border-b text-left text-xs uppercase tracking-wider ${
                    darkMode
                      ? "border-white/[0.06] text-[#71717A]"
                      : "border-[#E5E7EB] text-[#6B7280]"
                  }`}
                >
                  <th className="py-3 pr-4">Vehicle</th>
                  <th className="py-3 pr-4">Driver</th>
                  <th className="py-3 pr-4">Deliveries</th>
                  <th className="py-3 pr-4">Distance</th>
                  <th className="py-3 pr-4">Fuel</th>
                  <th className="py-3 text-right">Efficiency</th>
                </tr>
              </thead>
              <tbody>
                {leaderboard.map((item) => (
                  <tr
                    key={item.id}
                    className={`border-b last:border-0 ${
                      darkMode ? "border-white/[0.04]" : "border-[#F3F4F6]"
                    }`}
                  >
                    <td className={`py-3 pr-4 font-medium ${titleCls}`}>
                      {item.vehicle_name}
                    </td>
                    <td className={`py-3 pr-4 ${labelCls}`}>
                      {item.driver_name}
                    </td>
                    <td className={`py-3 pr-4 tabular-nums ${titleCls}`}>
                      {item.total_deliveries}
                    </td>
                    <td className={`py-3 pr-4 tabular-nums ${labelCls}`}>
                      {item.total_distance} km
                    </td>
                    <td className={`py-3 pr-4 tabular-nums ${labelCls}`}>
                      {item.fuel_level != null ? `${item.fuel_level}%` : "—"}
                    </td>
                    <td className="py-3 text-right font-semibold tabular-nums text-emerald-400">
                      {item.efficiency_score}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
