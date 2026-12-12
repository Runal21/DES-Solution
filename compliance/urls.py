from django.urls import path

from .views import (
    BWGEligibilityCheckAPIView,
    ComplianceAnalyticsSummaryView,
    ComplianceCSVExportView,
    CurrentProfileAPIView,
    PickupManifestListCreateView,
    PickupManifestQRView,
    PickupManifestTransitionView,
    WasteGeneratorEntityListCreateView,
    WasteLedgerListCreateView,
    WetWasteProcessingListCreateView,
)

urlpatterns = [
    path('profile/', CurrentProfileAPIView.as_view(), name='api-profile'),
    path('bwg/eligibility-check/', BWGEligibilityCheckAPIView.as_view(), name='api-bwg-check'),
    path('bwg/entities/', WasteGeneratorEntityListCreateView.as_view(), name='api-bwg-entities'),
    path('ledger/', WasteLedgerListCreateView.as_view(), name='api-ledger'),
    path('manifests/', PickupManifestListCreateView.as_view(), name='api-manifests'),
    path(
        'manifests/<uuid:manifest_code>/transition/',
        PickupManifestTransitionView.as_view(),
        name='api-manifest-transition',
    ),
    path(
        'manifests/<uuid:manifest_code>/qr/',
        PickupManifestQRView.as_view(),
        name='api-manifest-qr',
    ),
    path('ebwgr/', WetWasteProcessingListCreateView.as_view(), name='api-ebwgr'),
    path('analytics/summary/', ComplianceAnalyticsSummaryView.as_view(), name='api-analytics-summary'),
    path('analytics/export-csv/', ComplianceCSVExportView.as_view(), name='api-analytics-export-csv'),
]
