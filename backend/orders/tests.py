import os
from unittest.mock import MagicMock, patch

from django.test import TestCase, override_settings
import polyline
from rest_framework.test import APIClient

from accounts.models import User
from fleet.models import Vehicle
from orders.models import Order


class OrderDispatchLifecycleTests(TestCase):
    def setUp(self):
        self.manager = User.objects.create_user(
            username="ord_mgr",
            password="Password123!",
            role="manager",
        )
        self.vehicle = Vehicle.objects.create(
            name="KA01-ORD",
            driver_name="Suresh",
            vehicle_type="truck",
            current_lat=12.9177,
            current_lng=77.6238,
            fuel_level=90,
            capacity=1000,
            is_available=True,
        )
        pts = [(12.9177 + i * 0.002, 77.6238 + i * 0.002) for i in range(18)]
        self.mock_ors = MagicMock()
        self.mock_ors.raise_for_status.return_value = None
        self.mock_ors.json.return_value = {
            "routes": [{"geometry": polyline.encode(pts)}]
        }

    @override_settings(FREE_TIER_DEMO_MODE=True)
    def test_inline_dispatch_and_deterministic_tick_to_delivery(self):
        client = APIClient()
        client.force_authenticate(self.manager)

        with patch.dict(os.environ, {"ORS_API_KEY": "placeholder-key"}):
            with patch("dispatch.routing.requests.post", return_value=self.mock_ors):
                created = client.post(
                    "/api/orders/",
                    {
                        "customer_name": "ITPL Logistics",
                        "pickup_lat": 12.9177,
                        "pickup_lng": 77.6238,
                        "drop_lat": 12.9698,
                        "drop_lng": 77.7499,
                        "weight": 250,
                        "priority": "high",
                    },
                    format="json",
                    HTTP_HOST="localhost",
                )

        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.data["status"], "assigned")
        self.assertEqual(created.data["assigned_vehicle"], self.vehicle.id)
        self.assertIn(created.data["delay_risk"], ("low", "medium", "high"))
        self.assertGreater(created.data["ai_dispatch_score"], 0)

        with patch("tracking.tasks.get_channel_layer", return_value=None):
            for _ in range(8):
                r_tick = client.post("/api/fleet/tick/", HTTP_HOST="localhost")
                self.assertEqual(r_tick.status_code, 200)

        order = Order.objects.get(id=created.data["id"])
        self.vehicle.refresh_from_db()
        self.assertEqual(order.status, "delivered")
        self.assertEqual(order.delivery_progress, 100)
        self.assertTrue(self.vehicle.is_available)
        self.assertFalse(self.vehicle.is_moving)
        self.assertEqual(self.vehicle.total_deliveries, 1)

    def test_optimize_dispatch_endpoint(self):
        Order.objects.create(
            customer_name="Batch Client",
            pickup_lat=12.92,
            pickup_lng=77.62,
            drop_lat=12.96,
            drop_lng=77.70,
            weight=100,
        )
        client = APIClient()
        client.force_authenticate(self.manager)

        with patch.dict(os.environ, {"ORS_API_KEY": "placeholder-key"}):
            with patch("dispatch.routing.requests.post", return_value=self.mock_ors):
                resp = client.post("/api/orders/optimize-dispatch/", HTTP_HOST="localhost")

        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["metrics"]["committed_assignments"], 1)
