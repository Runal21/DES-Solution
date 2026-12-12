import csv
from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import (
    ManifestAuditLog,
    PickupManifest,
    UserProfile,
    WasteGeneratorEntity,
    WasteLedgerEntry,
    WetWasteProcessingLog,
)
from .permissions import HasComplianceRole
from .serializers import (
    BWGEligibilityCheckSerializer,
    ManifestTransitionSerializer,
    PickupManifestSerializer,
    UserProfileSerializer,
    WasteGeneratorEntitySerializer,
    WasteLedgerEntrySerializer,
    WetWasteProcessingLogSerializer,
)
from .services import (
    build_compliance_summary,
    evaluate_bwg_eligibility,
    generate_manifest_qr_png,
)


class CurrentProfileAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        profile, _ = UserProfile.objects.get_or_create(user=request.user)
        return Response(UserProfileSerializer(profile).data)


class BWGEligibilityCheckAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = BWGEligibilityCheckSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        is_bwg, reason = evaluate_bwg_eligibility(**serializer.validated_data)
        return Response({'is_bwg': is_bwg, 'reason': reason})


class WasteGeneratorEntityListCreateView(generics.ListCreateAPIView):
    queryset = WasteGeneratorEntity.objects.all()
    serializer_class = WasteGeneratorEntitySerializer
    permission_classes = [HasComplianceRole]
    allowed_write_roles = {UserProfile.ROLE_BWG_ADMIN, UserProfile.ROLE_WARD_OFFICER}

    def get_queryset(self):
        qs = super().get_queryset()
        ward = self.request.query_params.get('ward_code')
        if ward:
            qs = qs.filter(ward_code=ward)
        return qs

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)


class WasteLedgerListCreateView(generics.ListCreateAPIView):
    queryset = WasteLedgerEntry.objects.select_related('entity').all()
    serializer_class = WasteLedgerEntrySerializer
    permission_classes = [HasComplianceRole]
    allowed_write_roles = {UserProfile.ROLE_BWG_ADMIN, UserProfile.ROLE_WARD_OFFICER}

    def get_queryset(self):
        qs = super().get_queryset()
        ward = self.request.query_params.get('ward_code')
        if ward:
            qs = qs.filter(entity__ward_code=ward)
        return qs

    def perform_create(self, serializer):
        serializer.save(logged_by=self.request.user)


class PickupManifestListCreateView(generics.ListCreateAPIView):
    queryset = PickupManifest.objects.select_related('entity').prefetch_related('audit_logs').all()
    serializer_class = PickupManifestSerializer
    permission_classes = [HasComplianceRole]
    allowed_write_roles = {
        UserProfile.ROLE_BWG_ADMIN,
        UserProfile.ROLE_WARD_OFFICER,
        UserProfile.ROLE_RECYCLER,
    }

    def perform_create(self, serializer):
        manifest = serializer.save(created_by=self.request.user)
        ManifestAuditLog.objects.create(
            manifest=manifest,
            actor=self.request.user,
            from_status='',
            to_status=PickupManifest.STATUS_CREATED,
            weight_kg=manifest.declared_weight_kg,
            notes='Manifest created',
        )


class PickupManifestTransitionView(APIView):
    permission_classes = [HasComplianceRole]
    allowed_write_roles = {
        UserProfile.ROLE_BWG_ADMIN,
        UserProfile.ROLE_WARD_OFFICER,
        UserProfile.ROLE_RECYCLER,
    }

    def post(self, request, manifest_code):
        manifest = get_object_or_404(PickupManifest, manifest_code=manifest_code)
        serializer = ManifestTransitionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            manifest.transition_to(
                new_status=serializer.validated_data['to_status'],
                actor=request.user,
                weight_kg=serializer.validated_data.get('verified_weight_kg'),
                notes=serializer.validated_data.get('notes', ''),
            )
        except DjangoValidationError as exc:
            return Response({'detail': exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response(PickupManifestSerializer(manifest).data)


class PickupManifestQRView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, manifest_code):
        manifest = get_object_or_404(PickupManifest, manifest_code=manifest_code)
        png_bytes = generate_manifest_qr_png(manifest)
        return HttpResponse(png_bytes, content_type='image/png')


class WetWasteProcessingListCreateView(generics.ListCreateAPIView):
    queryset = WetWasteProcessingLog.objects.select_related('entity').all()
    serializer_class = WetWasteProcessingLogSerializer
    permission_classes = [HasComplianceRole]
    allowed_write_roles = {UserProfile.ROLE_BWG_ADMIN, UserProfile.ROLE_WARD_OFFICER}

    def perform_create(self, serializer):
        serializer.save(logged_by=self.request.user)


class ComplianceAnalyticsSummaryView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        ward_code = request.query_params.get('ward_code')
        return Response(build_compliance_summary(ward_code=ward_code))


class ComplianceCSVExportView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        ward_code = request.query_params.get('ward_code')
        qs = WasteLedgerEntry.objects.select_related('entity').all()
        if ward_code:
            qs = qs.filter(entity__ward_code=ward_code)

        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="des_swm_compliance_export.csv"'
        writer = csv.writer(response)
        writer.writerow([
            'Entity',
            'Category',
            'Ward',
            'Is BWG',
            'Log Date',
            'Wet (kg)',
            'Dry (kg)',
            'Sanitary (kg)',
            'Special Care (kg)',
            'Unsegregated (kg)',
            'Total (kg)',
            'Purity (%)',
        ])
        for entry in qs:
            writer.writerow([
                entry.entity.name,
                entry.entity.category,
                entry.entity.ward_code,
                entry.entity.is_bwg,
                entry.log_date.isoformat(),
                entry.wet_kg,
                entry.dry_kg,
                entry.sanitary_kg,
                entry.special_care_kg,
                entry.unsegregated_kg,
                entry.total_kg,
                entry.segregation_purity_pct,
            ])
        return response
