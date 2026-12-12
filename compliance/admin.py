from django.contrib import admin
from django.contrib.gis.admin import GISModelAdmin

from .models import (
    ManifestAuditLog,
    PickupManifest,
    UserProfile,
    WasteGeneratorEntity,
    WasteLedgerEntry,
    WetWasteProcessingLog,
)

admin.site.register(UserProfile)
admin.site.register(WasteGeneratorEntity, GISModelAdmin)
admin.site.register(WasteLedgerEntry)
admin.site.register(PickupManifest)
admin.site.register(ManifestAuditLog)
admin.site.register(WetWasteProcessingLog)
