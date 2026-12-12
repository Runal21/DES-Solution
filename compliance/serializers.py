from django.contrib.gis.geos import Point
from rest_framework import serializers

from .models import (
    ManifestAuditLog,
    PickupManifest,
    UserProfile,
    WasteGeneratorEntity,
    WasteLedgerEntry,
    WetWasteProcessingLog,
)


class WasteGeneratorEntitySerializer(serializers.ModelSerializer):
    latitude = serializers.FloatField(write_only=True, required=False, allow_null=True)
    longitude = serializers.FloatField(write_only=True, required=False, allow_null=True)
    lat = serializers.SerializerMethodField(read_only=True)
    lng = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = WasteGeneratorEntity
        fields = [
            'id',
            'name',
            'category',
            'ward_code',
            'address',
            'latitude',
            'longitude',
            'lat',
            'lng',
            'built_up_area_sqm',
            'daily_water_liters',
            'estimated_daily_waste_kg',
            'is_bwg',
            'bwg_reason',
            'created_at',
        ]
        read_only_fields = ['id', 'is_bwg', 'bwg_reason', 'created_at']

    def get_lat(self, obj):
        return obj.location.y if obj.location else None

    def get_lng(self, obj):
        return obj.location.x if obj.location else None

    def create(self, validated_data):
        lat = validated_data.pop('latitude', None)
        lng = validated_data.pop('longitude', None)
        if lat is not None and lng is not None:
            validated_data['location'] = Point(float(lng), float(lat), srid=4326)
        return super().create(validated_data)


class BWGEligibilityCheckSerializer(serializers.Serializer):
    built_up_area_sqm = serializers.FloatField(default=0.0, min_value=0.0)
    daily_water_liters = serializers.FloatField(default=0.0, min_value=0.0)
    estimated_daily_waste_kg = serializers.FloatField(default=0.0, min_value=0.0)


class WasteLedgerEntrySerializer(serializers.ModelSerializer):
    entity_name = serializers.CharField(source='entity.name', read_only=True)
    segregated_kg = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    total_kg = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    segregation_purity_pct = serializers.FloatField(read_only=True)

    class Meta:
        model = WasteLedgerEntry
        fields = [
            'id',
            'entity',
            'entity_name',
            'log_date',
            'wet_kg',
            'dry_kg',
            'sanitary_kg',
            'special_care_kg',
            'unsegregated_kg',
            'segregated_kg',
            'total_kg',
            'segregation_purity_pct',
            'notes',
            'created_at',
        ]
        read_only_fields = ['id', 'created_at']


class ManifestAuditLogSerializer(serializers.ModelSerializer):
    actor_username = serializers.CharField(source='actor.username', read_only=True)

    class Meta:
        model = ManifestAuditLog
        fields = ['id', 'actor_username', 'from_status', 'to_status', 'weight_kg', 'notes', 'timestamp']


class PickupManifestSerializer(serializers.ModelSerializer):
    entity_name = serializers.CharField(source='entity.name', read_only=True)
    audit_logs = ManifestAuditLogSerializer(many=True, read_only=True)

    class Meta:
        model = PickupManifest
        fields = [
            'id',
            'manifest_code',
            'entity',
            'entity_name',
            'collector_or_recycler',
            'stream',
            'declared_weight_kg',
            'verified_weight_kg',
            'status',
            'created_at',
            'updated_at',
            'audit_logs',
        ]
        read_only_fields = ['id', 'manifest_code', 'status', 'verified_weight_kg', 'created_at', 'updated_at']


class ManifestTransitionSerializer(serializers.Serializer):
    to_status = serializers.ChoiceField(choices=PickupManifest.STATUS_CHOICES)
    verified_weight_kg = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        required=False,
        allow_null=True,
    )
    notes = serializers.CharField(required=False, allow_blank=True, default='')


class WetWasteProcessingLogSerializer(serializers.ModelSerializer):
    entity_name = serializers.CharField(source='entity.name', read_only=True)

    class Meta:
        model = WetWasteProcessingLog
        fields = [
            'id',
            'entity',
            'entity_name',
            'log_date',
            'input_wet_kg',
            'processing_method',
            'compost_or_biogas_output',
            'output_unit',
            'ebwgr_certificate_ref',
            'audit_ready',
            'created_at',
        ]
        read_only_fields = ['id', 'audit_ready', 'created_at']


class UserProfileSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source='user.username', read_only=True)

    class Meta:
        model = UserProfile
        fields = ['username', 'role', 'ward_code', 'organization_name', 'phone']
