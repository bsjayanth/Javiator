import os
from unittest.mock import MagicMock, patch

from django.test import TestCase
import requests
from rest_framework.test import APIClient

from accounts.models import User
from fleet.models import Vehicle
from orders.models import Order


class AnalyticsAndCopilotTests(TestCase):
    def setUp(self):
        self.manager = User.objects.create_user(
            username="ana_mgr",
            password="Password123!",
            role="manager",
        )
        self.client_user = User.objects.create_user(
            username="ana_cli",
            password="Password123!",
            role="client",
        )
        self.v_active = Vehicle.objects.create(
            name="KA01-LEAD",
            driver_name="Arjun",
            fuel_level=85,
            is_available=False,
            is_moving=True,
            total_deliveries=7,
            efficiency_score=95.0,
        )
        Vehicle.objects.create(
            name="KA01-LOW",
            driver_name="Karthik",
            fuel_level=14,
            is_available=True,
            is_moving=False,
            total_deliveries=2,
            efficiency_score=86.0,
        )
        Order.objects.create(
            customer_name="Pending Co",
            pickup_lat=12.95,
            pickup_lng=77.59,
            drop_lat=12.97,
            drop_lng=77.61,
            weight=80,
            status="created",
        )
        Order.objects.create(
            customer_name="Done Co",
            pickup_lat=12.91,
            pickup_lng=77.58,
            drop_lat=12.93,
            drop_lng=77.60,
            weight=40,
            status="delivered",
            delivery_completed=True,
            delivery_progress=100,
        )

    def test_dashboard_and_model_metrics_aggregations(self):
        cli = APIClient()
        cli.force_authenticate(self.client_user)
        self.assertEqual(
            cli.get("/api/analytics/dashboard/", HTTP_HOST="localhost").status_code,
            403,
        )
        self.assertEqual(
            cli.get("/api/analytics/model-metrics/", HTTP_HOST="localhost").status_code,
            403,
        )

        mgr = APIClient()
        mgr.force_authenticate(self.manager)
        r_dash = mgr.get("/api/analytics/dashboard/", HTTP_HOST="localhost")
        self.assertEqual(r_dash.status_code, 200)
        self.assertEqual(r_dash.data["total_vehicles"], 2)
        self.assertEqual(r_dash.data["active_vehicles"], 1)
        self.assertEqual(r_dash.data["idle_vehicles"], 1)
        self.assertEqual(r_dash.data["low_fuel_vehicles"], 1)
        self.assertEqual(r_dash.data["fleet_utilization"], 50.0)
        self.assertEqual(r_dash.data["pending_orders"], 1)
        self.assertEqual(r_dash.data["completed_orders"], 1)
        self.assertEqual(r_dash.data["leaderboard"][0]["vehicle_name"], "KA01-LEAD")

        r_mm = mgr.get("/api/analytics/model-metrics/", HTTP_HOST="localhost")
        self.assertEqual(r_mm.status_code, 200)
        self.assertIn("eta_model", r_mm.data)
        self.assertIn("dispatch_optimizer", r_mm.data)
        self.assertIn("routing_cache", r_mm.data)

    def test_live_insights_and_copilot_gemini_with_fallback(self):
        mgr = APIClient()
        mgr.force_authenticate(self.manager)

        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("GEMINI_API_KEY", None)
            r_ins = mgr.get("/api/analytics/insights/", HTTP_HOST="localhost")
            self.assertEqual(r_ins.status_code, 200)
            self.assertTrue(
                any("KA01-LOW" in item["message"] for item in r_ins.data["insights"])
            )

            r_fb = mgr.post(
                "/api/analytics/copilot/",
                {"question": "Any fuel alerts?"},
                format="json",
                HTTP_HOST="localhost",
            )
            self.assertEqual(r_fb.status_code, 200)
            self.assertEqual(r_fb.data["mode"], "telemetry_fallback")
            self.assertIn("KA01-LOW", r_fb.data["answer"])

        mock_resp = MagicMock()
        mock_resp.raise_for_status.return_value = None
        mock_resp.json.return_value = {
            "candidates": [
                {"content": {"parts": [{"text": "KA01-LOW has 14% fuel remaining."}]}}
            ]
        }
        with patch.dict(os.environ, {"GEMINI_API_KEY": "placeholder-key"}):
            with patch("analytics.copilot.requests.post", return_value=mock_resp):
                r_gem = mgr.post(
                    "/api/analytics/copilot/",
                    {"question": "Fuel status?"},
                    format="json",
                    HTTP_HOST="localhost",
                )
                self.assertEqual(r_gem.status_code, 200)
                self.assertEqual(r_gem.data["mode"], "gemini_grounded")

            with patch(
                "analytics.copilot.requests.post",
                side_effect=requests.Timeout("timeout"),
            ):
                r_err = mgr.post(
                    "/api/analytics/copilot/",
                    {"question": "Fuel status?"},
                    format="json",
                    HTTP_HOST="localhost",
                )
                self.assertEqual(r_err.status_code, 200)
                self.assertEqual(r_err.data["mode"], "telemetry_fallback")
