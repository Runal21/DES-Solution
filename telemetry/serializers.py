from django.contrib.gis.geos import Point
from rest_framework import serializers

from .models import Alert, SmartBin, TelemetryEvent


class SmartBinSerializer(serializers.ModelSerializer):
    lat = serializers.SerializerMethodField()
    lng = serializers.SerializerMethodField()
    distance_m = serializers.SerializerMethodField()

    class Meta:
        model = SmartBin
        fields = [
            'id',
            'bin_code',
            'ward_code',
            'stream_type',
            'capacity_liters',
            'current_fill_pct',
            'last_ping_at',
            'lat',
            'lng',
            'distance_m',
        ]

    def get_lat(self, obj):
        return obj.location.y if obj.location else None

    def get_lng(self, obj):
        return obj.location.x if obj.location else None

    def get_distance_m(self, obj):
        dist = getattr(obj, 'distance', None)
        return round(dist.m, 2) if dist is not None else None


class TelemetryIngestSerializer(serializers.Serializer):
    event_type = serializers.ChoiceField(
        choices=TelemetryEvent.EVENT_CHOICES,
        default=TelemetryEvent.EVENT_SMART_BIN,
    )
    bin_code = serializers.CharField(max_length=50, required=False, allow_blank=True)
    vehicle_id = serializers.CharField(max_length=50, required=False, allow_blank=True, default='')
    ward_code = serializers.CharField(max_length=30)
    stream_type = serializers.ChoiceField(choices=SmartBin.STREAM_CHOICES, default='DRY')
    fill_level_pct = serializers.FloatField(required=False, allow_null=True, min_value=0.0, max_value=100.0)
    weight_kg = serializers.FloatField(required=False, allow_null=True, min_value=0.0)
    latitude = serializers.FloatField(required=False, allow_null=True)
    longitude = serializers.FloatField(required=False, allow_null=True)
    route_deviated = serializers.BooleanField(default=False)

    def to_point(self):
        lat = self.validated_data.get('latitude')
        lng = self.validated_data.get('longitude')
        if lat is not None and lng is not None:
            return Point(float(lng), float(lat), srid=4326)
        return None


class AlertSerializer(serializers.ModelSerializer):
    class Meta:
        model = Alert
        fields = [
            'id',
            'alert_type',
            'severity',
            'ward_code',
            'message',
            'telemetry_event',
            'is_resolved',
            'created_at',
        ]
