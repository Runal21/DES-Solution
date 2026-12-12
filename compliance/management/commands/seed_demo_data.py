from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.contrib.gis.geos import Point
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from article.models import Article
from compliance.models import (
    ManifestAuditLog,
    PickupManifest,
    UserProfile,
    WasteGeneratorEntity,
    WasteLedgerEntry,
    WetWasteProcessingLog,
)
from feedback.models import Feedback, FeedbackReply
from forumpost.models import Comment, ForumPost
from telemetry.models import Alert, SmartBin, TelemetryEvent


class Command(BaseCommand):
    help = 'Seed idempotent demo data for DES-Solution 2.0 (users, BWG entities, 4-stream ledger, manifests, telemetry, and community modules).'

    @transaction.atomic
    def handle(self, *args, **options):
        admin_user, created = User.objects.get_or_create(
            username='admin',
            defaults={
                'email': 'admin@dessoln.local',
                'is_staff': True,
                'is_superuser': True,
                'first_name': 'Ward',
                'last_name': 'Officer',
            },
        )
        if created or not admin_user.check_password('Admin1234!'):
            admin_user.set_password('Admin1234!')
            admin_user.is_staff = True
            admin_user.is_superuser = True
            admin_user.save()
        UserProfile.objects.filter(user_id=admin_user.pk).update(
            role=UserProfile.ROLE_WARD_OFFICER,
            ward_code='WARD-12',
            organization_name='Brihanmumbai SWM Cell',
        )

        bwg_user, bwg_created = User.objects.get_or_create(
            username='bwg_demo',
            defaults={
                'email': 'bwg@dessoln.local',
                'is_staff': False,
                'first_name': 'Green',
                'last_name': 'Towers RWA',
            },
        )
        if bwg_created or not bwg_user.check_password('Pass1234!'):
            bwg_user.set_password('Pass1234!')
            bwg_user.save()
        UserProfile.objects.filter(user_id=bwg_user.pk).update(
            role=UserProfile.ROLE_BWG_ADMIN,
            ward_code='WARD-12',
            organization_name='Emerald Crest Co-op Housing',
        )

        citizen_user, cit_created = User.objects.get_or_create(
            username='citizen_demo',
            defaults={
                'email': 'citizen@dessoln.local',
                'is_staff': False,
                'first_name': 'Aarav',
                'last_name': 'Patil',
            },
        )
        if cit_created or not citizen_user.check_password('Pass1234!'):
            citizen_user.set_password('Pass1234!')
            citizen_user.save()
        UserProfile.objects.filter(user_id=citizen_user.pk).update(
            role=UserProfile.ROLE_CITIZEN,
            ward_code='WARD-12',
        )

        # Entities
        bwg_entity, _ = WasteGeneratorEntity.objects.get_or_create(
            name='Emerald Crest Housing Society',
            ward_code='WARD-12',
            defaults={
                'category': 'SOCIETY',
                'address': 'Plot 42, Powai Lake Road, Mumbai',
                'location': Point(72.9051, 19.1197, srid=4326),
                'built_up_area_sqm': 26500.0,
                'daily_water_liters': 54000.0,
                'estimated_daily_waste_kg': 185.0,
                'owner': bwg_user,
            },
        )
        hotel_entity, _ = WasteGeneratorEntity.objects.get_or_create(
            name='Sahyadri Eco Inn',
            ward_code='WARD-07',
            defaults={
                'category': 'HOTEL',
                'address': 'Link Road, Andheri West, Mumbai',
                'location': Point(72.8332, 19.1364, srid=4326),
                'built_up_area_sqm': 6400.0,
                'daily_water_liters': 18000.0,
                'estimated_daily_waste_kg': 68.0,
                'owner': admin_user,
            },
        )

        today = date.today()
        yesterday = today - timedelta(days=1)

        if not WasteLedgerEntry.objects.filter(entity=bwg_entity).exists():
            WasteLedgerEntry.objects.create(
                entity=bwg_entity,
                logged_by=bwg_user,
                log_date=yesterday,
                wet_kg=Decimal('104.50'),
                dry_kg=Decimal('56.00'),
                sanitary_kg=Decimal('8.50'),
                special_care_kg=Decimal('4.20'),
                unsegregated_kg=Decimal('6.80'),
                notes='Morning gate-level weighment across 4 blocks',
            )
            WasteLedgerEntry.objects.create(
                entity=bwg_entity,
                logged_by=bwg_user,
                log_date=today,
                wet_kg=Decimal('112.00'),
                dry_kg=Decimal('61.50'),
                sanitary_kg=Decimal('9.00'),
                special_care_kg=Decimal('3.50'),
                unsegregated_kg=Decimal('4.00'),
                notes='Segregation audit post citizen workshop',
            )

        if not WasteLedgerEntry.objects.filter(entity=hotel_entity).exists():
            WasteLedgerEntry.objects.create(
                entity=hotel_entity,
                logged_by=admin_user,
                log_date=today,
                wet_kg=Decimal('38.00'),
                dry_kg=Decimal('22.00'),
                sanitary_kg=Decimal('4.50'),
                special_care_kg=Decimal('1.80'),
                unsegregated_kg=Decimal('3.20'),
                notes='Kitchen + housekeeping stream dispatch',
            )

        if not WetWasteProcessingLog.objects.filter(entity=bwg_entity).exists():
            WetWasteProcessingLog.objects.create(
                entity=bwg_entity,
                logged_by=bwg_user,
                log_date=today,
                input_wet_kg=Decimal('112.00'),
                processing_method='ON_SITE_COMPOSTING',
                compost_or_biogas_output=Decimal('34.50'),
                output_unit='kg',
                ebwgr_certificate_ref='EBWGR-MH-2026-0142',
            )

        if not PickupManifest.objects.filter(entity=bwg_entity).exists():
            dry_manifest = PickupManifest.objects.create(
                entity=bwg_entity,
                created_by=bwg_user,
                collector_or_recycler=admin_user,
                stream=PickupManifest.STREAM_DRY,
                declared_weight_kg=Decimal('61.50'),
            )
            ManifestAuditLog.objects.create(
                manifest=dry_manifest,
                actor=bwg_user,
                from_status='',
                to_status=PickupManifest.STATUS_CREATED,
                weight_kg=dry_manifest.declared_weight_kg,
                notes='Initial QR manifest generated at society gate',
            )
            dry_manifest.transition_to(
                PickupManifest.STATUS_PICKED_UP,
                actor=admin_user,
                weight_kg=Decimal('61.20'),
                notes='Collected by Ward-12 Dry Stream EV van',
            )

            sc_manifest = PickupManifest.objects.create(
                entity=bwg_entity,
                created_by=bwg_user,
                stream=PickupManifest.STREAM_SPECIAL_CARE,
                declared_weight_kg=Decimal('3.50'),
            )
            ManifestAuditLog.objects.create(
                manifest=sc_manifest,
                actor=bwg_user,
                from_status='',
                to_status=PickupManifest.STATUS_CREATED,
                weight_kg=sc_manifest.declared_weight_kg,
                notes='Domestic batteries & expired blister packs sealed',
            )

        # Telemetry & Smart Bins
        bin_wet, _ = SmartBin.objects.get_or_create(
            bin_code='BIN-W12-001',
            defaults={
                'ward_code': 'WARD-12',
                'location': Point(72.9055, 19.1202, srid=4326),
                'stream_type': 'WET',
                'capacity_liters': 240,
                'current_fill_pct': 64.0,
                'last_ping_at': timezone.now(),
            },
        )
        bin_dry, _ = SmartBin.objects.get_or_create(
            bin_code='BIN-W12-002',
            defaults={
                'ward_code': 'WARD-12',
                'location': Point(72.9082, 19.1188, srid=4326),
                'stream_type': 'DRY',
                'capacity_liters': 360,
                'current_fill_pct': 91.5,
                'last_ping_at': timezone.now(),
            },
        )
        bin_san, _ = SmartBin.objects.get_or_create(
            bin_code='BIN-W07-004',
            defaults={
                'ward_code': 'WARD-07',
                'location': Point(72.8340, 19.1359, srid=4326),
                'stream_type': 'SANITARY',
                'capacity_liters': 120,
                'current_fill_pct': 42.0,
                'last_ping_at': timezone.now(),
            },
        )

        if not TelemetryEvent.objects.filter(bin=bin_dry).exists():
            evt = TelemetryEvent.objects.create(
                event_type=TelemetryEvent.EVENT_SMART_BIN,
                bin=bin_dry,
                ward_code='WARD-12',
                fill_level_pct=91.5,
                location=bin_dry.location,
            )
            Alert.objects.create(
                alert_type=Alert.TYPE_BIN_OVERFLOW,
                severity=Alert.SEVERITY_CRITICAL,
                ward_code='WARD-12',
                message='Smart Bin BIN-W12-002 (DRY) reached 91.5% fill level — dispatch MRF pickup.',
                telemetry_event=evt,
                is_resolved=False,
            )
            TelemetryEvent.objects.create(
                event_type=TelemetryEvent.EVENT_SMART_BIN,
                bin=bin_wet,
                ward_code='WARD-12',
                fill_level_pct=64.0,
                location=bin_wet.location,
            )
            TelemetryEvent.objects.create(
                event_type=TelemetryEvent.EVENT_SMART_BIN,
                bin=bin_san,
                ward_code='WARD-07',
                fill_level_pct=42.0,
                location=bin_san.location,
            )

        # Community Knowledge Hub, Forum, and Feedback
        Article.objects.get_or_create(
            art_title='India SWM Rules 2026: Understanding 4-Stream Segregation',
            defaults={
                'art_author': 'Municipal SWM Cell',
                'art_content': (
                    'From April 2026 onward, waste generators must separate Wet, Dry, Sanitary, and '
                    'Special Care (domestic hazardous) streams at source. Clean segregation lifts '
                    'compost purity above 90% and unlocks Extended Bulk Waste Generator Responsibility '
                    '(EBWGR) credits when wet streams are processed on-site.'
                ),
            },
        )
        Article.objects.get_or_create(
            art_title='How Housing Societies Qualify as Bulk Waste Generators (BWG)',
            defaults={
                'art_author': 'Dr. Meera Kulkarni',
                'art_content': (
                    'Any establishment exceeding 20,000 sqm built-up area, 40,000 L/day water '
                    'consumption, or 100 kg/day daily waste falls under mandatory BWG compliance. '
                    'Use the DES-Solution 2.0 Eligibility Engine on the Command Center to run an '
                    'instant check and generate QR-tracked pickup manifests.'
                ),
            },
        )

        post, _ = ForumPost.objects.get_or_create(
            fp_title='Ward-12 Dry Waste MRF Sunday Schedule & E-Waste Drop-Off',
            defaults={
                'fp_author': bwg_user,
                'fp_content': (
                    'Our society tested color-coded QR manifests for dry recyclables and special-care '
                    'batteries last week. Purity jumped from 78% to 95%. Sharing our gate SOP for '
                    'neighboring RWAs!'
                ),
            },
        )
        if not Comment.objects.filter(post=post).exists():
            Comment.objects.create(
                post=post,
                cmfp_author=admin_user,
                cmfp_content='Confirmed — Ward-12 EV collection vans now scan QR manifests directly at society gates between 7:30 AM and 10:30 AM.',
            )

        fb, _ = Feedback.objects.get_or_create(
            fb_uname='citizen_demo',
            fb_email='citizen@dessoln.local',
            fb_content='Smart Bin BIN-W12-002 near Powai Gate 2 is above 90% capacity after weekend dry-waste drop.',
        )
        if not FeedbackReply.objects.filter(feedback=fb).exists():
            FeedbackReply.objects.create(
                feedback=fb,
                fbr_admin=admin_user,
                fbr_reply_content='Alert acknowledged via telemetry. Ward-12 MRF van dispatched for 4:00 PM clearance.',
            )

        self.stdout.write(self.style.SUCCESS('DES-Solution 2.0 demo data seeded successfully.'))
