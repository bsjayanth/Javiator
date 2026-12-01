from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import User
from fleet.models import Vehicle
from orders.models import Order


class AuthAndRBACTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="test_admin",
            password="Password123!",
            role="admin",
        )
        self.manager = User.objects.create_user(
            username="test_manager",
            password="Password123!",
            role="manager",
        )
        self.driver = User.objects.create_user(
            username="test_driver",
            password="Password123!",
            role="driver",
        )
        self.client_user = User.objects.create_user(
            username="test_client",
            password="Password123!",
            role="client",
        )

    def test_public_registration_forces_client_role(self):
        api = APIClient()
        resp = api.post(
            "/api/accounts/register/",
            {
                "username": "self_reg_user",
                "email": "user@example.com",
                "password": "StrongPassword123!",
                "role": "admin",
            },
            format="json",
            HTTP_HOST="localhost",
        )
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data["user"]["role"], "client")
        created = User.objects.get(username="self_reg_user")
        self.assertEqual(created.role, "client")

    def test_jwt_login_refresh_rotation_and_logout_blacklist(self):
        api = APIClient()
        login = api.post(
            "/api/users/login/",
            {"username": "test_manager", "password": "Password123!"},
            format="json",
            HTTP_HOST="localhost",
        )
        self.assertEqual(login.status_code, 200)
        self.assertEqual(login.data["role"], "manager")
        access1 = login.data["access"]
        refresh1 = login.data["refresh"]

        api.credentials(HTTP_AUTHORIZATION=f"Bearer {access1}")
        me = api.get("/api/accounts/me/", HTTP_HOST="localhost")
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.data["username"], "test_manager")

        rotated = api.post(
            "/api/token/refresh/",
            {"refresh": refresh1},
            format="json",
            HTTP_HOST="localhost",
        )
        self.assertEqual(rotated.status_code, 200)
        refresh2 = rotated.data["refresh"]

        # Reusing rotated token must fail
        reuse_old = api.post(
            "/api/token/refresh/",
            {"refresh": refresh1},
            format="json",
            HTTP_HOST="localhost",
        )
        self.assertEqual(reuse_old.status_code, 401)

        # Logout blacklists active refresh token
        logout = api.post(
            "/api/users/logout/",
            {"refresh": refresh2},
            format="json",
            HTTP_HOST="localhost",
        )
        self.assertEqual(logout.status_code, 200)

        reuse_logged_out = api.post(
            "/api/token/refresh/",
            {"refresh": refresh2},
            format="json",
            HTTP_HOST="localhost",
        )
        self.assertEqual(reuse_logged_out.status_code, 401)

    def test_rbac_matrix_and_read_only_telemetry_protection(self):
        anon = APIClient()
        self.assertEqual(
            anon.get("/api/fleet/vehicles/", HTTP_HOST="localhost").status_code,
            401,
        )

        # Client & driver: read allowed, mutations & admin endpoints forbidden
        for user in (self.client_user, self.driver):
            c = APIClient()
            c.force_authenticate(user)
            self.assertEqual(
                c.get("/api/fleet/vehicles/", HTTP_HOST="localhost").status_code,
                200,
            )
            self.assertEqual(
                c.post(
                    "/api/fleet/vehicles/",
                    {"name": "BLOCKED"},
                    format="json",
                    HTTP_HOST="localhost",
                ).status_code,
                403,
            )
            self.assertEqual(
                c.post("/api/fleet/simulate/", HTTP_HOST="localhost").status_code,
                403,
            )
            self.assertEqual(
                c.post("/api/fleet/tick/", HTTP_HOST="localhost").status_code,
                403,
            )
            self.assertEqual(
                c.get("/api/analytics/dashboard/", HTTP_HOST="localhost").status_code,
                403,
            )
            self.assertEqual(
                c.post("/api/notifications/mark-all-read/", HTTP_HOST="localhost").status_code,
                403,
            )

        # Manager: can create vehicle, but server-computed telemetry is read-only
        mgr_client = APIClient()
        mgr_client.force_authenticate(self.manager)
        created = mgr_client.post(
            "/api/fleet/vehicles/",
            {
                "name": "KA01-SAFE",
                "driver_name": "Arjun",
                "efficiency_score": 5.0,
                "total_deliveries": 999,
            },
            format="json",
            HTTP_HOST="localhost",
        )
        self.assertEqual(created.status_code, 201)
        vehicle = Vehicle.objects.get(id=created.data["id"])
        self.assertEqual(vehicle.efficiency_score, 100.0)
        self.assertEqual(vehicle.total_deliveries, 0)

    def test_healthz_and_readyz_endpoints(self):
        api = APIClient()
        r_health = api.get("/healthz/", HTTP_HOST="localhost")
        self.assertEqual(r_health.status_code, 200)
        self.assertEqual(r_health.data["status"], "ok")

        r_ready = api.get("/readyz/", HTTP_HOST="localhost")
        self.assertEqual(r_ready.status_code, 200)
        self.assertEqual(r_ready.data["checks"]["database"], "ok")

    def test_seed_demo_command_is_idempotent(self):
        out1 = StringIO()
        call_command("seed_demo", stdout=out1)
        self.assertIn("4 user(s), 5 vehicle(s), 4 order(s) created", out1.getvalue())
        self.assertEqual(Vehicle.objects.count(), 5)
        self.assertEqual(Order.objects.count(), 4)
        self.assertTrue(User.objects.filter(username="demo_admin", role="admin").exists())
        self.assertTrue(User.objects.filter(username="demo_manager", role="manager").exists())
        self.assertTrue(User.objects.filter(username="demo_driver", role="driver").exists())
        self.assertTrue(User.objects.filter(username="demo_client", role="client").exists())

        out2 = StringIO()
        call_command("seed_demo", stdout=out2)
        self.assertIn("0 user(s), 0 vehicle(s), 0 order(s) created", out2.getvalue())
        self.assertEqual(Vehicle.objects.count(), 5)
        self.assertEqual(Order.objects.count(), 4)
