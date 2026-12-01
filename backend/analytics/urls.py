from django.urls import path

from .views import (
    dashboard_metrics,
    live_insights,
    model_metrics,
    operations_copilot,
)


urlpatterns = [
    path("dashboard/", dashboard_metrics, name="analytics-dashboard"),
    path("model-metrics/", model_metrics, name="analytics-model-metrics"),
    path("insights/", live_insights, name="analytics-insights"),
    path("copilot/", operations_copilot, name="analytics-copilot"),
]
