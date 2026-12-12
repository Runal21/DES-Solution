from django.urls import path

from .views import (
    AlertListView,
    AlertResolveView,
    NearbySmartBinsAPIView,
    TelemetryIngestAPIView,
)

urlpatterns = [
    path('telemetry/bin/', TelemetryIngestAPIView.as_view(), name='api-telemetry-bin'),
    path('telemetry/bins/nearby/', NearbySmartBinsAPIView.as_view(), name='api-telemetry-bins-nearby'),
    path('telemetry/alerts/', AlertListView.as_view(), name='api-telemetry-alerts'),
    path('telemetry/alerts/<int:alert_id>/resolve/', AlertResolveView.as_view(), name='api-telemetry-alert-resolve'),
]
