from celery import shared_task

from .models import Alert, TelemetryEvent

BIN_OVERFLOW_THRESHOLD_PCT = 85.0
BIN_CRITICAL_THRESHOLD_PCT = 95.0


@shared_task
def process_telemetry_alerts(event_id: int) -> list[int]:
    """Evaluate a TelemetryEvent for threshold or route breaches and create alerts."""
    event = TelemetryEvent.objects.select_related('bin').filter(id=event_id).first()
    if event is None:
        return []

    created_ids = []
    if event.fill_level_pct is not None and event.fill_level_pct >= BIN_OVERFLOW_THRESHOLD_PCT:
        severity = (
            Alert.SEVERITY_CRITICAL
            if event.fill_level_pct >= BIN_CRITICAL_THRESHOLD_PCT
            else Alert.SEVERITY_HIGH
        )
        bin_label = event.bin.bin_code if event.bin else 'unknown-bin'
        alert, created = Alert.objects.get_or_create(
            telemetry_event=event,
            alert_type=Alert.TYPE_BIN_OVERFLOW,
            defaults={
                'severity': severity,
                'ward_code': event.ward_code,
                'message': f'Bin {bin_label} in ward {event.ward_code} reached {event.fill_level_pct:.1f}% fill.',
            },
        )
        if created:
            created_ids.append(alert.id)

    if event.route_deviated:
        alert, created = Alert.objects.get_or_create(
            telemetry_event=event,
            alert_type=Alert.TYPE_ROUTE_DEVIATION,
            defaults={
                'severity': Alert.SEVERITY_HIGH,
                'ward_code': event.ward_code,
                'message': f'Vehicle {event.vehicle_id or "unknown"} deviated from route in ward {event.ward_code}.',
            },
        )
        if created:
            created_ids.append(alert.id)

    return created_ids
