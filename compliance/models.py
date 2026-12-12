import uuid
from decimal import Decimal
from django.contrib.auth.models import User
from django.contrib.gis.db import models as gis_models
from django.core.exceptions import ValidationError
from django.db import models, transaction

from .services import evaluate_bwg_eligibility


class UserProfile(models.Model):
    ROLE_CITIZEN = 'CITIZEN'
    ROLE_BWG_ADMIN = 'BWG_ADMIN'
    ROLE_WARD_OFFICER = 'WARD_OFFICER'
    ROLE_RECYCLER = 'RECYCLER'

    ROLE_CHOICES = [
        (ROLE_CITIZEN, 'Citizen'),
        (ROLE_BWG_ADMIN, 'BWG Admin'),
        (ROLE_WARD_OFFICER, 'Ward Officer'),
        (ROLE_RECYCLER, 'Authorized Recycler / MRF'),
    ]

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default=ROLE_CITIZEN)
    ward_code = models.CharField(max_length=30, blank=True)
    organization_name = models.CharField(max_length=120, blank=True)
    phone = models.CharField(max_length=20, blank=True)

    def __str__(self):
        return f'{self.user.username} ({self.role})'


class WasteGeneratorEntity(models.Model):
    CATEGORY_CHOICES = [
        ('SOCIETY', 'Housing Society / RWA'),
        ('HOTEL', 'Hotel / Hospitality'),
        ('HOSPITAL', 'Hospital / Healthcare'),
        ('MALL', 'Mall / Commercial Complex'),
        ('INSTITUTION', 'Educational / Govt Institution'),
        ('OTHER', 'Other Establishment'),
    ]

    name = models.CharField(max_length=150)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default='SOCIETY')
    ward_code = models.CharField(max_length=30, db_index=True)
    address = models.TextField(blank=True)
    location = gis_models.PointField(srid=4326, null=True, blank=True)
    built_up_area_sqm = models.FloatField(default=0.0)
    daily_water_liters = models.FloatField(default=0.0)
    estimated_daily_waste_kg = models.FloatField(default=0.0)
    is_bwg = models.BooleanField(default=False)
    bwg_reason = models.CharField(max_length=255, blank=True)
    owner = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='managed_entities',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        self.is_bwg, self.bwg_reason = evaluate_bwg_eligibility(
            built_up_area_sqm=self.built_up_area_sqm,
            daily_water_liters=self.daily_water_liters,
            estimated_daily_waste_kg=self.estimated_daily_waste_kg,
        )
        super().save(*args, **kwargs)

    def __str__(self):
        tag = 'BWG' if self.is_bwg else 'Non-BWG'
        return f'{self.name} [{self.ward_code}] ({tag})'


class WasteLedgerEntry(models.Model):
    entity = models.ForeignKey(
        WasteGeneratorEntity,
        on_delete=models.CASCADE,
        related_name='ledger_entries',
    )
    logged_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL)
    log_date = models.DateField(db_index=True)
    wet_kg = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    dry_kg = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    sanitary_kg = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    special_care_kg = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    unsegregated_kg = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-log_date', '-created_at']

    @property
    def segregated_kg(self) -> Decimal:
        return self.wet_kg + self.dry_kg + self.sanitary_kg + self.special_care_kg

    @property
    def total_kg(self) -> Decimal:
        return self.segregated_kg + self.unsegregated_kg

    @property
    def segregation_purity_pct(self) -> float:
        total = self.total_kg
        if total <= 0:
            return 0.0
        return round(float((self.segregated_kg / total) * Decimal('100')), 2)

    def __str__(self):
        return f'{self.entity.name} - {self.log_date} ({self.total_kg} kg)'


class PickupManifest(models.Model):
    STREAM_WET = 'WET'
    STREAM_DRY = 'DRY'
    STREAM_SANITARY = 'SANITARY'
    STREAM_SPECIAL_CARE = 'SPECIAL_CARE'
    STREAM_CHOICES = [
        (STREAM_WET, 'Wet Waste'),
        (STREAM_DRY, 'Dry Waste'),
        (STREAM_SANITARY, 'Sanitary Waste'),
        (STREAM_SPECIAL_CARE, 'Special Care / Domestic Hazardous'),
    ]

    STATUS_CREATED = 'CREATED'
    STATUS_PICKED_UP = 'PICKED_UP'
    STATUS_RECEIVED_AT_MRF = 'RECEIVED_AT_MRF'
    STATUS_VERIFIED = 'VERIFIED'
    STATUS_REJECTED = 'REJECTED'
    STATUS_CHOICES = [
        (STATUS_CREATED, 'Created'),
        (STATUS_PICKED_UP, 'Picked Up'),
        (STATUS_RECEIVED_AT_MRF, 'Received at MRF / Recycler'),
        (STATUS_VERIFIED, 'Verified'),
        (STATUS_REJECTED, 'Rejected / Contaminated'),
    ]

    ALLOWED_TRANSITIONS = {
        STATUS_CREATED: {STATUS_PICKED_UP, STATUS_REJECTED},
        STATUS_PICKED_UP: {STATUS_RECEIVED_AT_MRF, STATUS_REJECTED},
        STATUS_RECEIVED_AT_MRF: {STATUS_VERIFIED, STATUS_REJECTED},
        STATUS_VERIFIED: set(),
        STATUS_REJECTED: set(),
    }

    manifest_code = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    entity = models.ForeignKey(
        WasteGeneratorEntity,
        on_delete=models.CASCADE,
        related_name='manifests',
    )
    created_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='created_manifests',
    )
    collector_or_recycler = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='assigned_manifests',
    )
    stream = models.CharField(max_length=20, choices=STREAM_CHOICES)
    declared_weight_kg = models.DecimalField(max_digits=10, decimal_places=2)
    verified_weight_kg = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    status = models.CharField(max_length=25, choices=STATUS_CHOICES, default=STATUS_CREATED)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    @transaction.atomic
    def transition_to(self, new_status: str, actor: User, weight_kg=None, notes: str = ''):
        """Enforce valid manifest workflow state transitions and write immutable audit log."""
        allowed = self.ALLOWED_TRANSITIONS.get(self.status, set())
        if new_status not in allowed:
            raise ValidationError(f'Invalid transition from {self.status} to {new_status}.')
        old_status = self.status
        self.status = new_status
        if weight_kg is not None:
            self.verified_weight_kg = Decimal(str(weight_kg))
        self.save(update_fields=['status', 'verified_weight_kg', 'updated_at'])
        return ManifestAuditLog.objects.create(
            manifest=self,
            actor=actor,
            from_status=old_status,
            to_status=new_status,
            weight_kg=self.verified_weight_kg,
            notes=notes,
        )

    def __str__(self):
        return f'Manifest {self.manifest_code} ({self.stream} - {self.status})'


class ManifestAuditLog(models.Model):
    manifest = models.ForeignKey(
        PickupManifest,
        on_delete=models.PROTECT,
        related_name='audit_logs',
    )
    actor = models.ForeignKey(User, on_delete=models.PROTECT)
    from_status = models.CharField(max_length=25, blank=True)
    to_status = models.CharField(max_length=25)
    weight_kg = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    notes = models.TextField(blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['timestamp']

    def __str__(self):
        return f'{self.manifest.manifest_code}: {self.from_status} -> {self.to_status}'


class WetWasteProcessingLog(models.Model):
    METHOD_CHOICES = [
        ('ON_SITE_COMPOSTING', 'On-Site Composting'),
        ('BIOMETHANATION', 'Biomethanation'),
        ('BLACK_SOLDIER_FLY', 'Black Soldier Fly (BSF)'),
        ('AUTHORIZED_PROCESSOR', 'Authorized External Processor'),
    ]

    entity = models.ForeignKey(
        WasteGeneratorEntity,
        on_delete=models.CASCADE,
        related_name='wet_processing_logs',
    )
    logged_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL)
    log_date = models.DateField(db_index=True)
    input_wet_kg = models.DecimalField(max_digits=10, decimal_places=2)
    processing_method = models.CharField(max_length=30, choices=METHOD_CHOICES)
    compost_or_biogas_output = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('0.00'),
    )
    output_unit = models.CharField(max_length=10, default='kg')
    ebwgr_certificate_ref = models.CharField(max_length=100, blank=True)
    audit_ready = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-log_date', '-created_at']

    def save(self, *args, **kwargs):
        # Audit ready when certificate reference is attached or output > 0 for on-site processing
        if self.ebwgr_certificate_ref.strip() or self.compost_or_biogas_output > 0:
            self.audit_ready = True
        super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.entity.name} EBWGR {self.log_date} ({self.processing_method})'
