import logging
from django.contrib.gis.db.models.functions import Distance
from django.contrib.gis.geos import Point
from django.contrib.gis.measure import D
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Alert, SmartBin, TelemetryEvent
from .serializers import AlertSerializer, SmartBinSerializer, TelemetryIngestSerializer
from .tasks import process_telemetry_alerts

logger = logging.getLogger(__name__)


class TelemetryIngestAPIView(APIView):
    """FR-05: Ingest smart-bin fill levels, weighbridge weights, and vehicle GPS pings."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = TelemetryIngestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        point = serializer.to_point()

        smart_bin = None
        bin_code = (data.get('bin_code') or '').strip()
        if bin_code:
            smart_bin = SmartBin.objects.filter(bin_code=bin_code).first()
            if smart_bin is None and point is not None:
                smart_bin = SmartBin.objects.create(
                    bin_code=bin_code,
                    ward_code=data['ward_code'],
                    location=point,
                    stream_type=data.get('stream_type', 'DRY'),
                    current_fill_pct=data.get('fill_level_pct') or 0.0,
                    last_ping_at=timezone.now(),
                )
            elif smart_bin is not None:
                if data.get('fill_level_pct') is not None:
                    smart_bin.current_fill_pct = data['fill_level_pct']
                if point is not None:
                    smart_bin.location = point
                smart_bin.last_ping_at = timezone.now()
                smart_bin.save()

        event = TelemetryEvent.objects.create(
            event_type=data['event_type'],
            bin=smart_bin,
            vehicle_id=data.get('vehicle_id', ''),
            ward_code=data['ward_code'],
            fill_level_pct=data.get('fill_level_pct'),
            weight_kg=data.get('weight_kg'),
            location=point,
            route_deviated=data.get('route_deviated', False),
        )

        # FR-06: Dispatch async Celery alert evaluation (fallback to eager if broker unreachable)
        dispatched_async = True
        try:
            process_telemetry_alerts.delay(event.id)
        except Exception as exc:
            logger.warning('Celery broker unavailable (%s); evaluating alert synchronously.', exc)
            dispatched_async = False
            process_telemetry_alerts(event.id)

        return Response(
            {
                'event_id': event.id,
                'bin_code': smart_bin.bin_code if smart_bin else None,
                'dispatched_async': dispatched_async,
                'recorded_at': event.recorded_at,
            },
            status=status.HTTP_201_CREATED,
        )


class NearbySmartBinsAPIView(APIView):
    """PostGIS spatial radius lookup for smart bins within radius_km."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            lat = float(request.query_params['lat'])
            lng = float(request.query_params['lng'])
        except (KeyError, ValueError):
            return Response(
                {'detail': 'Query parameters lat and lng are required floats.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        radius_km = float(request.query_params.get('radius_km', 5.0))
        origin = Point(lng, lat, srid=4326)
        bins = (
            SmartBin.objects.filter(location__distance_lte=(origin, D(km=radius_km)))
            .annotate(distance=Distance('location', origin))
            .order_by('distance')
        )
        return Response(SmartBinSerializer(bins, many=True).data)


class AlertListView(generics.ListAPIView):
    queryset = Alert.objects.all()
    serializer_class = AlertSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = super().get_queryset()
        unresolved = self.request.query_params.get('unresolved')
        if unresolved in ('1', 'true', 'True'):
            qs = qs.filter(is_resolved=False)
        return qs


class AlertResolveView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, alert_id):
        alert = get_object_or_404(Alert, id=alert_id)
        alert.is_resolved = True
        alert.save(update_fields=['is_resolved'])
        return Response(AlertSerializer(alert).data)
