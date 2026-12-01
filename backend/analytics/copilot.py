"""
DB-grounded Operations Intelligence & AI Copilot service.

Queries live PostgreSQL fleet, order, ML ETA risk, and optimizer telemetry.
Uses the free-tier Gemini REST API when `GEMINI_API_KEY` is configured and
automatically falls back to a deterministic telemetry rule engine otherwise,
explicitly reporting which mode produced each response.
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
import logging
import os
from typing import Any

import requests

from dispatch.ml.eta_model import get_model_metrics, predict_eta_and_risk
from dispatch.optimizer import get_last_optimization_summary
from dispatch.routing import get_route_cache_stats
from dispatch.utils import calculate_distance
from fleet.models import Vehicle
from notifications.models import Notification
from orders.models import Order


logger = logging.getLogger(__name__)

DEFAULT_GEMINI_MODEL = "gemini-2.5-flash"
GEMINI_TIMEOUT = (4, 12)


def build_telemetry_snapshot() -> dict[str, Any]:
    """Assemble a compact, factual JSON snapshot of current fleet & order state."""
    vehicles = list(Vehicle.objects.all().order_by("id"))
    total_vehicles = len(vehicles)
    active_vehicles = [v for v in vehicles if (not v.is_available or v.is_moving)]
    low_fuel_vehicles = [
        {
            "id": v.id,
            "name": v.name,
            "driver_name": v.driver_name,
            "fuel_level": round(float(v.fuel_level), 1),
            "is_moving": bool(v.is_moving),
        }
        for v in vehicles
        if v.fuel_level < 20
    ]

    pending_orders = list(
        Order.objects.filter(status="created", assigned_vehicle__isnull=True)
        .order_by("id")[:15]
    )
    active_orders = list(
        Order.objects.select_related("assigned_vehicle")
        .filter(status__in=["assigned", "pickup_started", "in_transit"])
        .order_by("id")[:15]
    )
    delivered_count = Order.objects.filter(status="delivered").count()
    unread_alerts = Notification.objects.filter(is_read=False).count()

    order_risks: list[dict[str, Any]] = []
    for order in active_orders:
        vehicle = order.assigned_vehicle
        distance = order.delivery_distance_km or calculate_distance(
            order.pickup_lat,
            order.pickup_lng,
            order.drop_lat,
            order.drop_lng,
        )
        eta_info = predict_eta_and_risk(
            distance_km=max(distance, 0.2),
            pickup_lat=order.pickup_lat,
            pickup_lng=order.pickup_lng,
            drop_lat=order.drop_lat,
            drop_lng=order.drop_lng,
            vehicle_type=vehicle.vehicle_type if vehicle else "truck",
            weight=order.weight,
            capacity=vehicle.capacity if vehicle else 1000.0,
            fuel_level=vehicle.fuel_level if vehicle else 100.0,
            priority=order.priority,
        )
        order_risks.append(
            {
                "order_id": order.id,
                "customer_name": order.customer_name,
                "status": order.status,
                "priority": order.priority,
                "vehicle_name": vehicle.name if vehicle else None,
                "predicted_eta_minutes": eta_info["predicted_eta_minutes"],
                "estimated_delay_minutes": eta_info["estimated_delay_minutes"],
                "delay_risk": eta_info["delay_risk"],
                "top_factors": eta_info["top_factors"],
            }
        )

    high_risk_orders = [o for o in order_risks if o["delay_risk"] == "high"]
    medium_risk_orders = [o for o in order_risks if o["delay_risk"] == "medium"]

    avg_fuel = (
        round(sum(float(v.fuel_level) for v in vehicles) / total_vehicles, 1)
        if total_vehicles
        else 0.0
    )
    utilization = (
        round((len(active_vehicles) / total_vehicles) * 100.0, 1)
        if total_vehicles
        else 0.0
    )

    top_vehicle = (
        max(vehicles, key=lambda v: (v.total_deliveries, v.efficiency_score))
        if vehicles
        else None
    )

    eta_meta = get_model_metrics()
    optimizer_summary = get_last_optimization_summary()
    cache_stats = get_route_cache_stats()

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "fleet": {
            "total_vehicles": total_vehicles,
            "active_vehicles": len(active_vehicles),
            "idle_vehicles": max(total_vehicles - len(active_vehicles), 0),
            "utilization_pct": utilization,
            "avg_fuel_pct": avg_fuel,
            "low_fuel_vehicles": low_fuel_vehicles,
            "top_performer": (
                {
                    "name": top_vehicle.name,
                    "driver_name": top_vehicle.driver_name,
                    "deliveries": int(top_vehicle.total_deliveries),
                    "efficiency_score": round(float(top_vehicle.efficiency_score), 1),
                }
                if top_vehicle
                else None
            ),
        },
        "orders": {
            "pending_count": len(pending_orders),
            "pending_ids": [o.id for o in pending_orders[:10]],
            "active_count": len(active_orders),
            "delivered_count": delivered_count,
            "high_risk_orders": high_risk_orders,
            "medium_risk_count": len(medium_risk_orders),
        },
        "alerts": {
            "unread_count": unread_alerts,
        },
        "intelligence": {
            "eta_model_type": eta_meta.get("model_type"),
            "ml_mae_minutes": eta_meta.get("ml_mae_minutes"),
            "baseline_mae_minutes": eta_meta.get("baseline_mae_minutes"),
            "mae_improvement_pct": eta_meta.get("mae_improvement_pct"),
            "optimizer_runs": optimizer_summary.get("runs", 0),
            "optimizer_pairs_matched": optimizer_summary.get("total_pairs_matched", 0),
            "cumulative_distance_saved_km": optimizer_summary.get(
                "cumulative_distance_saved_km", 0.0
            ),
            "route_cache_hits": cache_stats.get("hits", 0),
        },
    }


def generate_live_insights() -> dict[str, Any]:
    """Generate structured operational insight cards strictly from live DB state."""
    snapshot = build_telemetry_snapshot()
    fleet = snapshot["fleet"]
    orders = snapshot["orders"]
    intel = snapshot["intelligence"]
    insights: list[dict[str, str]] = []

    high_risk = orders["high_risk_orders"]
    if high_risk:
        lead = high_risk[0]
        factor = lead["top_factors"][0] if lead["top_factors"] else "Corridor congestion"
        insights.append(
            {
                "category": "delay_risk",
                "severity": "critical",
                "title": f"{len(high_risk)} high delay-risk order(s)",
                "message": (
                    f"Order #{lead['order_id']} ({lead['customer_name']}) has "
                    f"{lead['predicted_eta_minutes']} min ML ETA (+{lead['estimated_delay_minutes']} min delay). "
                    f"Primary factor: {factor}."
                ),
            }
        )
    elif orders["active_count"] > 0:
        insights.append(
            {
                "category": "delay_risk",
                "severity": "info",
                "title": "Active routes within normal risk",
                "message": (
                    f"{orders['active_count']} active delivery order(s) monitored by the ML ETA model "
                    f"with zero high-risk corridors detected."
                ),
            }
        )

    low_fuel = fleet["low_fuel_vehicles"]
    if low_fuel:
        names = ", ".join(f"{v['name']} ({v['fuel_level']}%)" for v in low_fuel[:3])
        insights.append(
            {
                "category": "fuel",
                "severity": "warning",
                "title": f"Low fuel alert ({len(low_fuel)} asset(s))",
                "message": f"Below 20% reserve: {names}. Vehicles under 15% are excluded by the dispatch solver.",
            }
        )
    elif fleet["total_vehicles"] > 0:
        insights.append(
            {
                "category": "fuel",
                "severity": "info",
                "title": "Fleet fuel reserves healthy",
                "message": f"Average fleet fuel is {fleet['avg_fuel_pct']}% across {fleet['total_vehicles']} vehicle(s).",
            }
        )

    if orders["pending_count"] > 0:
        insights.append(
            {
                "category": "dispatch",
                "severity": "warning",
                "title": f"{orders['pending_count']} pending order(s) queued",
                "message": (
                    f"Unassigned order IDs: {', '.join('#' + str(i) for i in orders['pending_ids'][:5])}. "
                    "Run Optimize Batch to apply global Hungarian vehicle matching."
                ),
            }
        )

    insights.append(
        {
            "category": "optimization",
            "severity": "info",
            "title": "ML ETA & Optimizer telemetry",
            "message": (
                f"ETA model MAE is {intel['ml_mae_minutes']} min (-{intel['mae_improvement_pct']}% vs baseline). "
                f"Hungarian solver saved {intel['cumulative_distance_saved_km']} km across {intel['optimizer_runs']} batch run(s)."
            ),
        }
    )

    if fleet["total_vehicles"] > 0:
        insights.append(
            {
                "category": "utilization",
                "severity": "warning" if fleet["utilization_pct"] >= 85 else "info",
                "title": f"Fleet utilization at {fleet['utilization_pct']}%",
                "message": (
                    f"{fleet['active_vehicles']} assigned / {fleet['idle_vehicles']} available. "
                    f"{orders['delivered_count']} order(s) delivered total."
                ),
            }
        )

    gemini_configured = bool(os.getenv("GEMINI_API_KEY", "").strip())
    return {
        "insights": insights,
        "copilot_mode": "gemini_grounded" if gemini_configured else "telemetry_fallback",
        "generated_at": snapshot["generated_at"],
    }


def _deterministic_copilot_answer(question: str, snapshot: dict[str, Any]) -> str:
    q = question.lower()
    fleet = snapshot["fleet"]
    orders = snapshot["orders"]
    intel = snapshot["intelligence"]

    if any(k in q for k in ("fuel", "gas", "tank", "refuel")):
        low = fleet["low_fuel_vehicles"]
        if low:
            details = "; ".join(
                f"{v['name']} (driver {v['driver_name']}, {v['fuel_level']}%)"
                for v in low[:5]
            )
            return (
                f"{len(low)} vehicle(s) are below 20% fuel: {details}. "
                f"Fleet average fuel is {fleet['avg_fuel_pct']}%."
            )
        return (
            f"All {fleet['total_vehicles']} vehicle(s) are above 20% fuel "
            f"(fleet average {fleet['avg_fuel_pct']}%)."
        )

    if any(k in q for k in ("delay", "risk", "late", "eta", "congestion", "traffic")):
        high = orders["high_risk_orders"]
        if high:
            items = "; ".join(
                f"Order #{o['order_id']} ({o['customer_name']}, ETA {o['predicted_eta_minutes']} min, "
                f"+{o['estimated_delay_minutes']} min delay — {o['top_factors'][0]})"
                for o in high[:4]
            )
            return f"{len(high)} high delay-risk order(s) detected: {items}."
        return (
            f"No high delay-risk orders right now ({orders['active_count']} active, "
            f"{orders['medium_risk_count']} medium-risk). ML ETA model held-out MAE is "
            f"{intel['ml_mae_minutes']} min (-{intel['mae_improvement_pct']}% vs distance×3 baseline)."
        )

    if any(k in q for k in ("optim", "hungarian", "route", "dispatch", "pending", "assign", "save")):
        return (
            f"There are {orders['pending_count']} pending order(s) and {fleet['idle_vehicles']} available vehicle(s). "
            f"Across {intel['optimizer_runs']} global Hungarian batch run(s), the optimizer matched "
            f"{intel['optimizer_pairs_matched']} order(s), saved {intel['cumulative_distance_saved_km']} km "
            f"of deadhead distance vs. greedy nearest-vehicle matching, and served {intel['route_cache_hits']} cached route leg(s)."
        )

    if any(k in q for k in ("driver", "leader", "best", "top", "efficien")):
        top = fleet["top_performer"]
        if top:
            return (
                f"Top fleet asset is {top['name']} (driver {top['driver_name']}) with "
                f"{top['deliveries']} completed deliveries and an efficiency score of {top['efficiency_score']}."
            )
        return "No vehicles are registered yet to rank driver efficiency."

    # General operations brief
    return (
        f"Fleet status: {fleet['active_vehicles']}/{fleet['total_vehicles']} active "
        f"({fleet['utilization_pct']}% utilization, {fleet['avg_fuel_pct']}% avg fuel, "
        f"{len(fleet['low_fuel_vehicles'])} low-fuel alert(s)). "
        f"Orders: {orders['pending_count']} pending, {orders['active_count']} active "
        f"({len(orders['high_risk_orders'])} high delay-risk), {orders['delivered_count']} delivered. "
        f"Optimizer has saved {intel['cumulative_distance_saved_km']} km across {intel['optimizer_runs']} batch run(s)."
    )


def _call_gemini_grounded(question: str, snapshot: dict[str, Any], api_key: str) -> str | None:
    model_name = os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model_name}:generateContent"
    )
    prompt = (
        "You are Javiator's Logistics Operations Copilot. Answer the operator's question "
        "concisely (2-4 sentences or bullet points) using ONLY the factual telemetry JSON below. "
        "Cite exact vehicle names and order IDs present in the snapshot. Never invent metrics, "
        "vehicles, or orders.\n\n"
        f"LIVE TELEMETRY JSON:\n{json.dumps(snapshot, separators=(',', ':'))}\n\n"
        f"OPERATOR QUESTION: {question}"
    )

    try:
        response = requests.post(
            url,
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": api_key,
            },
            json={
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {
                    "temperature": 0.2,
                    "maxOutputTokens": 260,
                },
            },
            timeout=GEMINI_TIMEOUT,
        )
        response.raise_for_status()
        payload = response.json()
        candidates = payload.get("candidates") or []
        if not candidates:
            return None
        parts = candidates[0].get("content", {}).get("parts") or []
        text = "".join(part.get("text", "") for part in parts if isinstance(part, dict)).strip()
        return text or None
    except Exception:
        logger.warning("Gemini Copilot request failed; falling back to telemetry engine.", exc_info=True)
        return None


def ask_operations_copilot(question: str) -> dict[str, Any]:
    """Answer an operator question grounded in live PostgreSQL telemetry."""
    clean_question = (question or "").strip()[:400]
    snapshot = build_telemetry_snapshot()

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    mode = "telemetry_fallback"
    model_used = "deterministic_telemetry_rules"
    answer: str | None = None

    if api_key:
        answer = _call_gemini_grounded(clean_question, snapshot, api_key)
        if answer:
            mode = "gemini_grounded"
            model_used = os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL

    if not answer:
        answer = _deterministic_copilot_answer(clean_question, snapshot)

    return {
        "question": clean_question,
        "answer": answer,
        "mode": mode,
        "model": model_used,
        "cited_counts": {
            "vehicles": snapshot["fleet"]["total_vehicles"],
            "active_orders": snapshot["orders"]["active_count"],
            "pending_orders": snapshot["orders"]["pending_count"],
            "high_risk_orders": len(snapshot["orders"]["high_risk_orders"]),
            "low_fuel_vehicles": len(snapshot["fleet"]["low_fuel_vehicles"]),
        },
        "generated_at": snapshot["generated_at"],
    }
