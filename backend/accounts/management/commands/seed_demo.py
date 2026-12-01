"""
Idempotent demo seeder for Javiator portfolio deployments.

Creates four role-based demo accounts (admin, manager, driver, client) plus
representative Bengaluru fleet vehicles and orders so recruiters immediately
experience live KPIs, analytics charts, ML ETA risk badges, Hungarian batch
optimization, and the Operations Copilot without an empty database.
"""

import os

from django.core.management.base import BaseCommand
from django.utils import timezone

from accounts.models import User
from fleet.models import Vehicle
from orders.models import Order


DEMO_USERS = (
    ("demo_admin", "admin@javiator.demo", "admin"),
    ("demo_manager", "manager@javiator.demo", "manager"),
    ("demo_driver", "driver@javiator.demo", "driver"),
    ("demo_client", "client@javiator.demo", "client"),
)

DEMO_VEHICLES = (
    {
        "name": "KA01-JV-101",
        "vehicle_type": "truck",
        "driver_name": "Arjun Rao",
        "current_lat": 12.9352,
        "current_lng": 77.6245,
        "fuel_level": 88.0,
        "capacity": 1200.0,
        "speed": 0.0,
        "is_available": True,
        "is_moving": False,
        "total_deliveries": 14,
        "total_distance": 186.4,
        "avg_speed": 34.2,
        "efficiency_score": 96.4,
        "fuel_consumed": 28.5,
        "active_hours": 5.45,
    },
    {
        "name": "KA01-JV-204",
        "vehicle_type": "van",
        "driver_name": "Meera Nair",
        "current_lat": 12.9784,
        "current_lng": 77.6408,
        "fuel_level": 92.0,
        "capacity": 600.0,
        "speed": 0.0,
        "is_available": True,
        "is_moving": False,
        "total_deliveries": 19,
        "total_distance": 212.0,
        "avg_speed": 38.5,
        "efficiency_score": 98.1,
        "fuel_consumed": 21.0,
        "active_hours": 5.5,
    },
    {
        "name": "KA05-JV-309",
        "vehicle_type": "mini_truck",
        "driver_name": "Suresh Gowda",
        "current_lat": 12.8452,
        "current_lng": 77.6602,
        "fuel_level": 74.0,
        "capacity": 850.0,
        "speed": 0.0,
        "is_available": True,
        "is_moving": False,
        "total_deliveries": 11,
        "total_distance": 142.8,
        "avg_speed": 31.0,
        "efficiency_score": 93.2,
        "fuel_consumed": 24.0,
        "active_hours": 4.6,
    },
    {
        "name": "KA03-JV-412",
        "vehicle_type": "truck",
        "driver_name": "Karthik S",
        "current_lat": 12.9698,
        "current_lng": 77.7499,
        "fuel_level": 16.0,
        "capacity": 1100.0,
        "speed": 0.0,
        "is_available": True,
        "is_moving": False,
        "total_deliveries": 8,
        "total_distance": 118.2,
        "avg_speed": 27.4,
        "efficiency_score": 87.5,
        "fuel_consumed": 31.2,
        "active_hours": 4.3,
    },
    {
        "name": "KA04-JV-518",
        "vehicle_type": "van",
        "driver_name": "Priya Menon",
        "current_lat": 13.0358,
        "current_lng": 77.5970,
        "fuel_level": 81.0,
        "capacity": 550.0,
        "speed": 0.0,
        "is_available": True,
        "is_moving": False,
        "total_deliveries": 12,
        "total_distance": 154.6,
        "avg_speed": 36.1,
        "efficiency_score": 94.8,
        "fuel_consumed": 19.4,
        "active_hours": 4.28,
    },
)

DEMO_ORDERS = (
    {
        "customer_name": "Silk Board Pharma Hub",
        "pickup_address": "Silk Board Junction, Bengaluru",
        "pickup_lat": 12.9177,
        "pickup_lng": 77.6238,
        "drop_address": "Whitefield ITPL, Bengaluru",
        "drop_lat": 12.9698,
        "drop_lng": 77.7499,
        "weight": 420.0,
        "priority": "high",
        "status": "created",
    },
    {
        "customer_name": "Hebbal ColdChain Express",
        "pickup_address": "Peenya Industrial Area, Bengaluru",
        "pickup_lat": 13.0285,
        "pickup_lng": 77.5197,
        "drop_address": "Hebbal Logistics Park, Bengaluru",
        "drop_lat": 13.0358,
        "drop_lng": 77.5970,
        "weight": 260.0,
        "priority": "medium",
        "status": "created",
    },
    {
        "customer_name": "Koramangala Retail Supply",
        "pickup_address": "Electronic City Phase 1, Bengaluru",
        "pickup_lat": 12.8452,
        "pickup_lng": 77.6602,
        "drop_address": "Koramangala 4th Block, Bengaluru",
        "drop_lat": 12.9352,
        "drop_lng": 77.6245,
        "weight": 310.0,
        "priority": "medium",
        "status": "delivered",
        "pickup_completed": True,
        "delivery_completed": True,
        "delivery_progress": 100.0,
        "delivery_distance_km": 11.4,
        "estimated_delivery_time": 38,
        "actual_delivery_time": 36,
    },
    {
        "customer_name": "Indiranagar Electronics",
        "pickup_address": "Indiranagar 100ft Rd, Bengaluru",
        "pickup_lat": 12.9784,
        "pickup_lng": 77.6408,
        "drop_address": "Majestic CBD Hub, Bengaluru",
        "drop_lat": 12.9767,
        "drop_lng": 77.5713,
        "weight": 180.0,
        "priority": "low",
        "status": "delivered",
        "pickup_completed": True,
        "delivery_completed": True,
        "delivery_progress": 100.0,
        "delivery_distance_km": 7.9,
        "estimated_delivery_time": 29,
        "actual_delivery_time": 27,
    },
)


class Command(BaseCommand):
    help = "Idempotently seed demo accounts, Bengaluru vehicles, and sample orders."

    def handle(self, *args, **options):
        demo_password = os.getenv("DEMO_USER_PASSWORD", "JaviatorDemo2026!")

        users_created = 0
        for username, email, role in DEMO_USERS:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={"email": email, "role": role},
            )
            if created:
                user.set_password(demo_password)
                if role == "admin":
                    user.is_staff = True
                user.save()
                users_created += 1

        vehicles_created = 0
        if Vehicle.objects.count() == 0:
            for item in DEMO_VEHICLES:
                Vehicle.objects.create(**item)
                vehicles_created += 1

        orders_created = 0
        if Order.objects.count() == 0:
            now = timezone.now()
            for item in DEMO_ORDERS:
                extra = {"delivered_at": now} if item.get("status") == "delivered" else {}
                Order.objects.create(**item, **extra)
                orders_created += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Demo seed complete: {users_created} user(s), "
                f"{vehicles_created} vehicle(s), {orders_created} order(s) created."
            )
        )
