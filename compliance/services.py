"""
BWG eligibility engine, QR manifest generation, and compliance aggregation services.
"""

from io import BytesIO
import qrcode
from django.db.models import Sum

# India SWM Rules 2026 baseline BWG thresholds
BWG_AREA_THRESHOLD_SQM = 20000.0
BWG_WATER_THRESHOLD_LITERS = 40000.0
BWG_WASTE_THRESHOLD_KG = 100.0


def evaluate_bwg_eligibility(
    *,
    built_up_area_sqm: float = 0.0,
    daily_water_liters: float = 0.0,
    estimated_daily_waste_kg: float = 0.0,
) -> tuple[bool, str]:
    """Evaluate Bulk Waste Generator eligibility against SWM Rules 2026 thresholds."""
    reasons = []
    if (built_up_area_sqm or 0.0) >= BWG_AREA_THRESHOLD_SQM:
        reasons.append(f'Built-up area >= {int(BWG_AREA_THRESHOLD_SQM)} sqm')
    if (daily_water_liters or 0.0) >= BWG_WATER_THRESHOLD_LITERS:
        reasons.append(f'Daily water usage >= {int(BWG_WATER_THRESHOLD_LITERS)} L')
    if (estimated_daily_waste_kg or 0.0) >= BWG_WASTE_THRESHOLD_KG:
        reasons.append(f'Daily waste >= {int(BWG_WASTE_THRESHOLD_KG)} kg/day')

    is_bwg = len(reasons) > 0
    reason_text = '; '.join(reasons) if reasons else 'Below BWG thresholds'
    return is_bwg, reason_text


def generate_manifest_qr_png(manifest) -> bytes:
    """Render a PNG QR code containing immutable manifest verification payload."""
    payload = (
        f'DES-MANIFEST|{manifest.manifest_code}|'
        f'ENTITY:{manifest.entity.id}|STREAM:{manifest.stream}|'
        f'KG:{manifest.declared_weight_kg}|STATUS:{manifest.status}'
    )
    qr = qrcode.QRCode(version=1, box_size=8, border=2)
    qr.add_data(payload)
    qr.make(fit=True)
    img = qr.make_image(fill_color='black', back_color='white')
    buf = BytesIO()
    img.save(buf, format='PNG')
    return buf.getvalue()


def build_compliance_summary(ward_code: str | None = None) -> dict:
    """Aggregate 4-stream waste inflow, purity rate, BWG count, and EBWGR readiness."""
    from .models import (
        PickupManifest,
        WasteGeneratorEntity,
        WasteLedgerEntry,
        WetWasteProcessingLog,
    )

    entities = WasteGeneratorEntity.objects.all()
    ledger = WasteLedgerEntry.objects.all()
    manifests = PickupManifest.objects.all()
    wet_logs = WetWasteProcessingLog.objects.all()

    if ward_code:
        entities = entities.filter(ward_code=ward_code)
        ledger = ledger.filter(entity__ward_code=ward_code)
        manifests = manifests.filter(entity__ward_code=ward_code)
        wet_logs = wet_logs.filter(entity__ward_code=ward_code)

    totals = ledger.aggregate(
        wet=Sum('wet_kg'),
        dry=Sum('dry_kg'),
        sanitary=Sum('sanitary_kg'),
        special_care=Sum('special_care_kg'),
        unsegregated=Sum('unsegregated_kg'),
    )
    wet = float(totals['wet'] or 0)
    dry = float(totals['dry'] or 0)
    sanitary = float(totals['sanitary'] or 0)
    special_care = float(totals['special_care'] or 0)
    unsegregated = float(totals['unsegregated'] or 0)

    segregated = wet + dry + sanitary + special_care
    grand_total = segregated + unsegregated
    purity_pct = round((segregated / grand_total) * 100, 2) if grand_total > 0 else 0.0

    return {
        'ward_code': ward_code or 'ALL',
        'total_entities': entities.count(),
        'bwg_count': entities.filter(is_bwg=True).count(),
        'streams_kg': {
            'wet': round(wet, 2),
            'dry': round(dry, 2),
            'sanitary': round(sanitary, 2),
            'special_care': round(special_care, 2),
            'unsegregated': round(unsegregated, 2),
        },
        'total_waste_kg': round(grand_total, 2),
        'segregation_purity_pct': purity_pct,
        'manifests_total': manifests.count(),
        'manifests_verified': manifests.filter(status=PickupManifest.STATUS_VERIFIED).count(),
        'ebwgr_audit_ready_logs': wet_logs.filter(audit_ready=True).count(),
    }
