from django.contrib.gis.db import models as gis_models
from django.db import models


class SmartBin(models.Model):
    STREAM_CHOICES = [
        ('WET', 'Wet Waste'),
        ('DRY', 'Dry Waste'),
        ('SANITARY', 'Sanitary Waste'),
        ('SPECIAL_CARE', 'Special Care'),
    ]

    bin_code = models.CharField(max_length=50, unique=True)
    ward_code = models.CharField(max_length=30, db_index=True)
    location = gis_models.PointField(srid=4326)
    stream_type = models.CharField(max_length=20, choices=STREAM_CHOICES, default='DRY')
    capacity_liters = models.PositiveIntegerField(default=240)
    current_fill_pct = models.FloatField(default=0.0)
    last_ping_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f'{self.bin_code} ({self.ward_code}) - {self.current_fill_pct}%'


class TelemetryEvent(models.Model):
    EVENT_SMART_BIN = 'SMART_BIN'
    EVENT_WEIGHBRIDGE = 'WEIGHBRIDGE'
    EVENT_VEHICLE_GPS = 'VEHICLE_GPS'
    EVENT_CHOICES = [
        (EVENT_SMART_BIN, 'Smart Bin Ping'),
        (EVENT_WEIGHBRIDGE, 'Weighbridge Reading'),
        (EVENT_VEHICLE_GPS, 'Collection Vehicle GPS'),
    ]

    event_type = models.CharField(max_length=20, choices=EVENT_CHOICES, default=EVENT_SMART_BIN)
    bin = models.ForeignKey(
        SmartBin,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='events',
    )
    vehicle_id = models.CharField(max_length=50, blank=True)
    ward_code = models.CharField(max_length=30, db_index=True)
    fill_level_pct = models.FloatField(null=True, blank=True)
    weight_kg = models.FloatField(null=True, blank=True)
    location = gis_models.PointField(srid=4326, null=True, blank=True)
    route_deviated = models.BooleanField(default=False)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-recorded_at']

    def __str__(self):
        return f'{self.event_type} [{self.ward_code}] @ {self.recorded_at}'


class Alert(models.Model):
    TYPE_BIN_OVERFLOW = 'BIN_OVERFLOW'
    TYPE_ROUTE_DEVIATION = 'ROUTE_DEVIATION'
    TYPE_SLA_BREACH = 'SLA_BREACH'
    TYPE_CHOICES = [
        (TYPE_BIN_OVERFLOW, 'Smart Bin Overflow (>=85%)'),
        (TYPE_ROUTE_DEVIATION, 'Collection Route Deviation'),
        (TYPE_SLA_BREACH, 'SLA Breach'),
    ]

    SEVERITY_HIGH = 'HIGH'
    SEVERITY_CRITICAL = 'CRITICAL'
    SEVERITY_CHOICES = [
        (SEVERITY_HIGH, 'High'),
        (SEVERITY_CRITICAL, 'Critical'),
    ]

    alert_type = models.CharField(max_length=25, choices=TYPE_CHOICES)
    severity = models.CharField(max_length=15, choices=SEVERITY_CHOICES, default=SEVERITY_HIGH)
    ward_code = models.CharField(max_length=30, db_index=True)
    message = models.TextField()
    telemetry_event = models.ForeignKey(
        TelemetryEvent,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='alerts',
    )
    is_resolved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'[{self.severity}] {self.alert_type} - {self.ward_code}'
