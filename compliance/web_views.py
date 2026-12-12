from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from compliance.models import PickupManifest, UserProfile, WasteGeneratorEntity, WasteLedgerEntry
from compliance.permissions import get_user_role
from compliance.services import build_compliance_summary
from telemetry.models import Alert, SmartBin


@login_required(login_url='/login')
def compliance_dashboard(request):
    ward_code = request.GET.get('ward_code') or None
    summary = build_compliance_summary(ward_code=ward_code)
    entities = WasteGeneratorEntity.objects.all()[:15]
    recent_ledger = WasteLedgerEntry.objects.select_related('entity').all()[:15]
    recent_manifests = PickupManifest.objects.select_related('entity').all()[:15]
    active_alerts = Alert.objects.filter(is_resolved=False)[:15]
    smart_bins = SmartBin.objects.all().order_by('-current_fill_pct')[:15]

    return render(
        request,
        'compliance/dashboard.html',
        {
            'summary': summary,
            'role': get_user_role(request.user),
            'entities': entities,
            'recent_ledger': recent_ledger,
            'recent_manifests': recent_manifests,
            'active_alerts': active_alerts,
            'smart_bins': smart_bins,
        },
    )
