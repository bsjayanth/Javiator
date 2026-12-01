from django.db.models import Avg, Count, Q, Sum
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from accounts.permissions import IsAdminOrManager
from analytics.copilot import ask_operations_copilot, generate_live_insights
from dispatch.ml.eta_model import get_model_metrics
from dispatch.optimizer import get_last_optimization_summary
from dispatch.routing import get_route_cache_stats
from fleet.models import Vehicle
from orders.models import Order


def _build_operational_insights(
    *,
    total_vehicles: int,
    active_vehicles: int,
    low_fuel_vehicles: int,
    pending_orders: int,
    in_transit_orders: int,
    completed_orders: int,
    avg_delay: float,
    eta_meta: dict,
) -> list[str]:
    insights: list[str] = []

    if total_vehicles == 0:
        insights.append("No fleet vehicles registered yet — add vehicles to enable optimization.")
    else:
        utilization = round((active_vehicles / total_vehicles) * 100.0, 1)
        insights.append(
            f"Fleet utilization is {utilization}% ({active_vehicles}/{total_vehicles} vehicles currently assigned or moving)."
        )

    if low_fuel_vehicles > 0:
        insights.append(
            f"{low_fuel_vehicles} vehicle(s) are below 20% fuel and should refuel before next dispatch."
        )

    if pending_orders > 0:
        insights.append(
            f"{pending_orders} unassigned order(s) awaiting dispatch — run Optimize Batch for global Hungarian matching."
        )
    elif in_transit_orders > 0:
        insights.append(
            f"{in_transit_orders} order(s) active in delivery workflow; {completed_orders} delivered total."
        )

    if avg_delay > 15.0:
        insights.append(
            f"Active orders average {round(avg_delay, 1)} min predicted corridor delay — consider shifting low-priority trips."
        )

    if eta_meta.get("mae_improvement_pct"):
        insights.append(
            f"ML ETA model ({eta_meta['model_type']}) achieves {eta_meta['ml_mae_minutes']} min MAE "
            f"({eta_meta['mae_improvement_pct']}% better than naive distance baseline on synthetic Bengaluru corridors)."
        )

    return insights


@api_view(["GET"])
@permission_classes([IsAdminOrManager])
def dashboard_metrics(request):
    """Return live PostgreSQL-aggregated fleet/order KPIs, leaderboard, and ML benchmarks."""
    fleet_agg = Vehicle.objects.aggregate(
        total_vehicles=Count("id"),
        active_vehicles=Count("id", filter=Q(is_available=False) | Q(is_moving=True)),
        moving_vehicles=Count("id", filter=Q(is_moving=True)),
        low_fuel_vehicles=Count("id", filter=Q(fuel_level__lt=20)),
        avg_fuel=Avg("fuel_level"),
        avg_efficiency=Avg("efficiency_score"),
        avg_speed=Avg("avg_speed"),
        total_distance=Sum("total_distance"),
        total_fuel_consumed=Sum("fuel_consumed"),
        total_deliveries=Sum("total_deliveries"),
    )

    order_agg = Order.objects.aggregate(
        total_orders=Count("id"),
        pending_orders=Count("id", filter=Q(status="created")),
        in_transit_orders=Count(
            "id",
            filter=Q(status__in=["assigned", "pickup_started", "in_transit"]),
        ),
        completed_orders=Count("id", filter=Q(status="delivered")),
        cancelled_orders=Count("id", filter=Q(status="cancelled")),
        avg_eta_minutes=Avg(
            "estimated_delivery_time",
            filter=Q(status__in=["assigned", "pickup_started", "in_transit"]),
        ),
        avg_delay_minutes=Avg(
            "traffic_delay_minutes",
            filter=Q(status__in=["assigned", "pickup_started", "in_transit"]),
        ),
    )

    total_vehicles = int(fleet_agg["total_vehicles"] or 0)
    active_vehicles = int(fleet_agg["active_vehicles"] or 0)
    idle_vehicles = max(total_vehicles - active_vehicles, 0)
    moving_vehicles = int(fleet_agg["moving_vehicles"] or 0)
    low_fuel_vehicles = int(fleet_agg["low_fuel_vehicles"] or 0)

    total_orders = int(order_agg["total_orders"] or 0)
    pending_orders = int(order_agg["pending_orders"] or 0)
    in_transit_orders = int(order_agg["in_transit_orders"] or 0)
    completed_orders = int(order_agg["completed_orders"] or 0)
    cancelled_orders = int(order_agg["cancelled_orders"] or 0)

    fleet_utilization = (
        round((active_vehicles / total_vehicles) * 100.0, 1)
        if total_vehicles > 0
        else 0.0
    )
    fulfillment_rate = (
        round((completed_orders / total_orders) * 100.0, 1)
        if total_orders > 0
        else 0.0
    )
    avg_delay = round(float(order_agg["avg_delay_minutes"] or 0.0), 1)

    top_vehicles = Vehicle.objects.order_by(
        "-total_deliveries",
        "-efficiency_score",
        "id",
    )[:5]

    leaderboard = [
        {
            "id": v.id,
            "vehicle_name": v.name,
            "driver_name": v.driver_name,
            "efficiency_score": round(float(v.efficiency_score), 1),
            "total_deliveries": int(v.total_deliveries),
            "avg_speed": round(float(v.avg_speed), 1),
            "fuel_consumed": round(float(v.fuel_consumed), 1),
            "total_distance": round(float(v.total_distance), 1),
            "fuel_level": round(float(v.fuel_level), 1),
            "is_moving": bool(v.is_moving),
        }
        for v in top_vehicles
    ]

    eta_meta = get_model_metrics()
    optimizer_summary = get_last_optimization_summary()
    cache_stats = get_route_cache_stats()

    insights = _build_operational_insights(
        total_vehicles=total_vehicles,
        active_vehicles=active_vehicles,
        low_fuel_vehicles=low_fuel_vehicles,
        pending_orders=pending_orders,
        in_transit_orders=in_transit_orders,
        completed_orders=completed_orders,
        avg_delay=avg_delay,
        eta_meta=eta_meta,
    )

    return Response(
        {
            "total_vehicles": total_vehicles,
            "active_vehicles": active_vehicles,
            "idle_vehicles": idle_vehicles,
            "moving_vehicles": moving_vehicles,
            "low_fuel_vehicles": low_fuel_vehicles,
            "total_orders": total_orders,
            "pending_orders": pending_orders,
            "in_transit_orders": in_transit_orders,
            "completed_orders": completed_orders,
            "cancelled_orders": cancelled_orders,
            "fulfillment_rate": fulfillment_rate,
            "avg_fuel": round(float(fleet_agg["avg_fuel"] or 0.0), 1),
            "fleet_utilization": fleet_utilization,
            "avg_efficiency": round(float(fleet_agg["avg_efficiency"] or 0.0), 1),
            "total_distance": round(float(fleet_agg["total_distance"] or 0.0), 1),
            "total_fuel_consumed": round(
                float(fleet_agg["total_fuel_consumed"] or 0.0), 1
            ),
            "total_deliveries": int(fleet_agg["total_deliveries"] or 0),
            "avg_speed": round(float(fleet_agg["avg_speed"] or 0.0), 1),
            "avg_eta_minutes": round(float(order_agg["avg_eta_minutes"] or 0.0), 1),
            "avg_delay_minutes": avg_delay,
            "leaderboard": leaderboard,
            "ai_insights": insights,
            "eta_model": {
                "model_type": eta_meta.get("model_type"),
                "training_data": eta_meta.get("training_data"),
                "ml_mae_minutes": eta_meta.get("ml_mae_minutes"),
                "baseline_mae_minutes": eta_meta.get("baseline_mae_minutes"),
                "mae_improvement_pct": eta_meta.get("mae_improvement_pct"),
                "ml_r2": eta_meta.get("ml_r2"),
            },
            "dispatch_optimizer": optimizer_summary,
            "routing_cache": cache_stats,
        }
    )


@api_view(["GET"])
@permission_classes([IsAdminOrManager])
def model_metrics(request):
    """Return held-out ML ETA metrics, global optimizer summary, and ORS cache stats."""
    return Response(
        {
            "eta_model": get_model_metrics(),
            "dispatch_optimizer": get_last_optimization_summary(),
            "routing_cache": get_route_cache_stats(),
        }
    )


@api_view(["GET"])
@permission_classes([IsAdminOrManager])
def live_insights(request):
    """Return live structured operational insights computed from PostgreSQL telemetry."""
    return Response(generate_live_insights())


@api_view(["POST"])
@permission_classes([IsAdminOrManager])
def operations_copilot(request):
    """Answer an operations question grounded in live database telemetry."""
    question = request.data.get("question", "")
    if not isinstance(question, str) or not question.strip():
        return Response(
            {"error": "A non-empty question is required."},
            status=status.HTTP_400_BAD_REQUEST,
        )
    return Response(ask_operations_copilot(question), status=status.HTTP_200_OK)
