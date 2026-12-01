from datetime import datetime, timedelta, timezone
import os
from unittest.mock import MagicMock, patch

from django.test import TestCase
import polyline

from dispatch.ml.eta_model import predict_eta_and_risk, train_and_evaluate
from dispatch.optimizer import sequence_multi_stop_route, solve_global_assignment
from dispatch.routing import (
    RoutingError,
    clear_route_cache,
    get_route,
    get_route_cache_stats,
)
from dispatch.tasks import auto_dispatch
from fleet.models import Vehicle
from notifications.models import Notification
from orders.models import Order


class DispatchIntelligenceTests(TestCase):
    def test_eta_model_beats_naive_baseline_and_captures_peak_risk(self):
        metrics = train_and_evaluate(n_samples=1200, seed=42, save_artifacts=False)
        self.assertLess(metrics["ml_mae_minutes"], metrics["baseline_mae_minutes"])
        self.assertGreater(metrics["mae_improvement_pct"], 45.0)
        self.assertGreater(metrics["ml_r2"], 0.90)

        ist = timezone(timedelta(hours=5, minutes=30))
        peak = predict_eta_and_risk(
            distance_km=12.0,
            pickup_lat=12.9177,
            pickup_lng=77.6238,
            drop_lat=12.9698,
            drop_lng=77.7499,
            vehicle_type="truck",
            weight=850,
            capacity=1000,
            fuel_level=65,
            timestamp=datetime(2026, 11, 24, 18, 30, tzinfo=ist),
        )
        offpeak = predict_eta_and_risk(
            distance_km=12.0,
            pickup_lat=12.8350,
            pickup_lng=77.5000,
            drop_lat=12.8900,
            drop_lng=77.5100,
            vehicle_type="van",
            weight=120,
            capacity=1000,
            fuel_level=95,
            timestamp=datetime(2026, 11, 22, 3, 0, tzinfo=ist),
        )
        self.assertGreater(peak["predicted_eta_minutes"], offpeak["predicted_eta_minutes"] + 15.0)
        self.assertIn(peak["delay_risk"], ("medium", "high"))
        self.assertEqual(offpeak["delay_risk"], "low")

    def test_hungarian_solver_beats_greedy_nearest_vehicle(self):
        v_north = Vehicle.objects.create(
            name="KA-NORTH",
            driver_name="A",
            vehicle_type="van",
            current_lat=12.97,
            current_lng=77.59,
            fuel_level=90,
            capacity=1000,
            is_available=True,
        )
        v_south = Vehicle.objects.create(
            name="KA-SOUTH",
            driver_name="B",
            vehicle_type="van",
            current_lat=12.92,
            current_lng=77.59,
            fuel_level=90,
            capacity=1000,
            is_available=True,
        )
        o_mid = Order.objects.create(
            customer_name="Mid",
            pickup_lat=12.95,
            pickup_lng=77.59,
            drop_lat=12.96,
            drop_lng=77.61,
            weight=100,
        )
        o_far_north = Order.objects.create(
            customer_name="Far North",
            pickup_lat=13.06,
            pickup_lng=77.59,
            drop_lat=13.07,
            drop_lng=77.61,
            weight=100,
        )

        solved = solve_global_assignment([v_north, v_south], [o_mid, o_far_north])
        metrics = solved["metrics"]
        self.assertEqual(metrics["pairs_matched"], 2)
        self.assertGreater(metrics["distance_saved_km"], 3.0)
        matched_map = {m["order"].id: m["vehicle"].id for m in solved["matches"]}
        self.assertEqual(matched_map[o_mid.id], v_south.id)
        self.assertEqual(matched_map[o_far_north.id], v_north.id)

    def test_multi_stop_2opt_preserves_precedence_and_reduces_distance(self):
        o1 = Order(
            id=1,
            customer_name="C1",
            pickup_lat=12.92,
            pickup_lng=77.59,
            drop_lat=13.04,
            drop_lng=77.59,
            weight=50,
        )
        o2 = Order(
            id=2,
            customer_name="C2",
            pickup_lat=12.925,
            pickup_lng=77.592,
            drop_lat=13.045,
            drop_lng=77.592,
            weight=50,
        )
        seq = sequence_multi_stop_route(12.91, 77.59, [o1, o2])
        self.assertGreater(seq["saved_km"], 10.0)

        seen_pickups = set()
        for stop in seq["stops"]:
            if stop.kind == "pickup":
                seen_pickups.add(stop.order_id)
            else:
                self.assertIn(stop.order_id, seen_pickups)

    def test_route_cache_and_invalid_coordinate_handling(self):
        clear_route_cache()
        with self.assertRaises(RoutingError):
            get_route(99.0, 77.5, 12.9, 77.6)

        pts = [(12.97 + i * 0.001, 77.59 + i * 0.001) for i in range(10)]
        mock_resp = MagicMock()
        mock_resp.raise_for_status.return_value = None
        mock_resp.json.return_value = {"routes": [{"geometry": polyline.encode(pts)}]}

        with patch.dict(os.environ, {"ORS_API_KEY": "test-placeholder-key"}):
            with patch("dispatch.routing.requests.post", return_value=mock_resp) as m:
                r1 = get_route(12.97, 77.59, 12.98, 77.60)
                r2 = get_route(12.97, 77.59, 12.98, 77.60)
                self.assertEqual(r1, r2)
                self.assertEqual(m.call_count, 1)

        stats = get_route_cache_stats()
        self.assertEqual(stats["hits"], 1)
        self.assertEqual(stats["misses"], 1)

    def test_auto_dispatch_deduplicates_failure_notifications(self):
        order = Order.objects.create(
            customer_name="Orphan",
            pickup_lat=12.95,
            pickup_lng=77.59,
            drop_lat=12.97,
            drop_lng=77.61,
            weight=50,
        )
        auto_dispatch()
        auto_dispatch()
        auto_dispatch()
        count = Notification.objects.filter(
            order=order,
            title="Dispatch Failed",
        ).count()
        self.assertEqual(count, 1)
