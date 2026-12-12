from django.contrib import admin
from django.contrib.gis.admin import GISModelAdmin

from .models import Alert, SmartBin, TelemetryEvent

admin.site.register(SmartBin, GISModelAdmin)
admin.site.register(TelemetryEvent, GISModelAdmin)
admin.site.register(Alert)
