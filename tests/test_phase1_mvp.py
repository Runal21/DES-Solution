import io
from datetime import date
from decimal import Decimal
import pytest
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
from rest_framework.test import APIClient

from article.models import Article
from compliance.models import (
    ManifestAuditLog,
    PickupManifest,
    UserProfile,
    WasteGeneratorEntity,
    WasteLedgerEntry,
    WetWasteProcessingLog,
)
from desagent.models import Chat
from feedback.models import Feedback, FeedbackReply
from forumpost.models import Comment, ForumPost
from telemetry.models import Alert, SmartBin, TelemetryEvent
from telemetry.tasks import process_telemetry_alerts


def _make_user(username: str, role: str, password: str = 'Pass1234!') -> User:
    user = User.objects.create_user(username=username, password=password, email=f'{username}@example.com')
    profile, _ = UserProfile.objects.get_or_create(user=user)
    profile.role = role
    profile.ward_code = 'WARD-12'
    profile.save()
    return user


def _make_test_image(name: str = 'banana_peel.png', color: tuple = (40, 180, 40)) -> SimpleUploadedFile:
    buf = io.BytesIO()
    Image.new('RGB', (32, 32), color=color).save(buf, format='PNG')
    return SimpleUploadedFile(name, buf.getvalue(), content_type='image/png')


@pytest.mark.django_db
def test_fr01_bwg_eligibility_and_rbac():
    citizen = _make_user('citizen_u', UserProfile.ROLE_CITIZEN)
    bwg_admin = _make_user('bwg_u', UserProfile.ROLE_BWG_ADMIN)

    client = APIClient()
    client.force_authenticate(user=citizen)

    # Citizen can check eligibility but cannot register a BWG entity
    check_resp = client.post('/api/v1/bwg/eligibility-check/', {
        'built_up_area_sqm': 25000,
        'daily_water_liters': 10000,
        'estimated_daily_waste_kg': 60,
    }, format='json')
    assert check_resp.status_code == 200
    assert check_resp.data['is_bwg'] is True

    forbidden_resp = client.post('/api/v1/bwg/entities/', {
        'name': 'Green Palms Society',
        'category': 'SOCIETY',
        'ward_code': 'WARD-12',
        'built_up_area_sqm': 22000,
    }, format='json')
    assert forbidden_resp.status_code == 403

    # BWG Admin can register entity with PostGIS coordinates
    client.force_authenticate(user=bwg_admin)
    create_resp = client.post('/api/v1/bwg/entities/', {
        'name': 'Green Palms Society',
        'category': 'SOCIETY',
        'ward_code': 'WARD-12',
        'latitude': 19.0760,
        'longitude': 72.8777,
        'built_up_area_sqm': 22000,
        'daily_water_liters': 45000,
        'estimated_daily_waste_kg': 140,
    }, format='json')
    assert create_resp.status_code == 201
    assert create_resp.data['is_bwg'] is True
    assert WasteGeneratorEntity.objects.filter(name='Green Palms Society', location__isnull=False).exists()


@pytest.mark.django_db
def test_fr02_four_stream_ledger_and_analytics_csv():
    bwg_admin = _make_user('bwg_ledger', UserProfile.ROLE_BWG_ADMIN)
    entity = WasteGeneratorEntity.objects.create(
        name='Sunrise Residency',
        category='SOCIETY',
        ward_code='WARD-05',
        estimated_daily_waste_kg=120,
        owner=bwg_admin,
    )
    client = APIClient()
    client.force_authenticate(user=bwg_admin)

    resp = client.post('/api/v1/ledger/', {
        'entity': entity.id,
        'log_date': date(2026, 12, 12).isoformat(),
        'wet_kg': '60.00',
        'dry_kg': '25.00',
        'sanitary_kg': '3.00',
        'special_care_kg': '2.00',
        'unsegregated_kg': '10.00',
    }, format='json')
    assert resp.status_code == 201
    assert Decimal(resp.data['total_kg']) == Decimal('100.00')
    assert resp.data['segregation_purity_pct'] == 90.0

    summary = client.get('/api/v1/analytics/summary/?ward_code=WARD-05')
    assert summary.status_code == 200
    assert summary.data['bwg_count'] == 1
    assert summary.data['segregation_purity_pct'] == 90.0
    assert summary.data['streams_kg']['wet'] == 60.0

    csv_resp = client.get('/api/v1/analytics/export-csv/?ward_code=WARD-05')
    assert csv_resp.status_code == 200
    assert b'Sunrise Residency' in csv_resp.content


@pytest.mark.django_db
def test_fr03_fr04_manifest_qr_audit_and_ebwgr():
    bwg_admin = _make_user('bwg_m', UserProfile.ROLE_BWG_ADMIN)
    recycler = _make_user('recycler_m', UserProfile.ROLE_RECYCLER)
    entity = WasteGeneratorEntity.objects.create(
        name='Lotus Mall',
        category='MALL',
        ward_code='WARD-08',
        built_up_area_sqm=30000,
        owner=bwg_admin,
    )

    client = APIClient()
    client.force_authenticate(user=bwg_admin)
    m_resp = client.post('/api/v1/manifests/', {
        'entity': entity.id,
        'collector_or_recycler': recycler.id,
        'stream': PickupManifest.STREAM_DRY,
        'declared_weight_kg': '55.50',
    }, format='json')
    assert m_resp.status_code == 201
    code = m_resp.data['manifest_code']

    qr_resp = client.get(f'/api/v1/manifests/{code}/qr/')
    assert qr_resp.status_code == 200
    assert qr_resp['Content-Type'] == 'image/png'
    assert qr_resp.content.startswith(b'\x89PNG')

    # Invalid jump CREATED -> VERIFIED must fail
    bad_jump = client.post(f'/api/v1/manifests/{code}/transition/', {'to_status': 'VERIFIED'}, format='json')
    assert bad_jump.status_code == 400

    # Valid workflow: CREATED -> PICKED_UP -> RECEIVED_AT_MRF -> VERIFIED
    client.force_authenticate(user=recycler)
    assert client.post(f'/api/v1/manifests/{code}/transition/', {'to_status': 'PICKED_UP'}, format='json').status_code == 200
    assert client.post(f'/api/v1/manifests/{code}/transition/', {'to_status': 'RECEIVED_AT_MRF'}, format='json').status_code == 200
    ver = client.post(f'/api/v1/manifests/{code}/transition/', {
        'to_status': 'VERIFIED',
        'verified_weight_kg': '54.80',
        'notes': 'Weighed at MRF gate',
    }, format='json')
    assert ver.status_code == 200
    assert ver.data['status'] == 'VERIFIED'
    assert ManifestAuditLog.objects.filter(manifest__manifest_code=code).count() == 4

    # FR-04 EBWGR tracker
    client.force_authenticate(user=bwg_admin)
    ebwgr = client.post('/api/v1/ebwgr/', {
        'entity': entity.id,
        'log_date': date(2026, 12, 12).isoformat(),
        'input_wet_kg': '80.00',
        'processing_method': 'ON_SITE_COMPOSTING',
        'compost_or_biogas_output': '24.00',
        'ebwgr_certificate_ref': 'EBWGR-MH-2026-001',
    }, format='json')
    assert ebwgr.status_code == 201
    assert ebwgr.data['audit_ready'] is True
    assert WetWasteProcessingLog.objects.filter(audit_ready=True).count() == 1


@pytest.mark.django_db
def test_fr05_fr06_telemetry_postgis_spatial_and_celery_alerts(settings):
    settings.CELERY_TASK_ALWAYS_EAGER = True
    officer = _make_user('ward_officer', UserProfile.ROLE_WARD_OFFICER)
    client = APIClient()
    client.force_authenticate(user=officer)

    # Ingest smart bin ping above 85% threshold + route deviation
    resp = client.post('/api/v1/telemetry/bin/', {
        'event_type': TelemetryEvent.EVENT_SMART_BIN,
        'bin_code': 'BIN-W12-001',
        'vehicle_id': 'MH-01-WM-99',
        'ward_code': 'WARD-12',
        'stream_type': 'WET',
        'fill_level_pct': 91.5,
        'weight_kg': 185.0,
        'latitude': 19.0760,
        'longitude': 72.8777,
        'route_deviated': True,
    }, format='json')
    assert resp.status_code == 201
    assert SmartBin.objects.get(bin_code='BIN-W12-001').current_fill_pct == 91.5

    # Two alerts created: BIN_OVERFLOW and ROUTE_DEVIATION
    alerts = Alert.objects.filter(ward_code='WARD-12')
    assert alerts.count() == 2
    assert set(alerts.values_list('alert_type', flat=True)) == {
        Alert.TYPE_BIN_OVERFLOW,
        Alert.TYPE_ROUTE_DEVIATION,
    }

    # Verify PostGIS radius query finds the bin within 2km and excludes >50km away
    nearby = client.get('/api/v1/telemetry/bins/nearby/?lat=19.0800&lng=72.8800&radius_km=2')
    assert nearby.status_code == 200
    assert len(nearby.data) == 1
    assert nearby.data[0]['bin_code'] == 'BIN-W12-001'

    far = client.get('/api/v1/telemetry/bins/nearby/?lat=18.5204&lng=73.8567&radius_km=5')
    assert far.status_code == 200
    assert len(far.data) == 0


@pytest.mark.django_db
def test_fr07_fr08_desagent_vision_and_multilingual_rag():
    citizen = _make_user('citizen_ai', UserProfile.ROLE_CITIZEN)
    client = APIClient()
    client.force_authenticate(user=citizen)

    # FR-08: Multilingual Q&A (English, Hindi, Marathi)
    en_resp = client.post('/api/v1/desagent/ask/', {
        'query': 'What are the 4 waste streams under SWM Rules 2026?',
    }, format='json')
    assert en_resp.status_code == 200
    assert en_resp.data['language'] == 'en'
    assert 'Sanitary' in en_resp.data['answer']

    hi_resp = client.post('/api/v1/desagent/ask/', {
        'query': 'गीला और सूखा कचरा कैसे अलग करें?',
    }, format='json')
    assert hi_resp.status_code == 200
    assert hi_resp.data['language'] == 'hi'

    mr_resp = client.post('/api/v1/desagent/ask/', {
        'query': 'ओला आणि सुका कचरा वेगळा कसा करावा?',
    }, format='json')
    assert mr_resp.status_code == 200
    assert mr_resp.data['language'] == 'mr'

    # FR-07: Image classifier (WET, SPECIAL_CARE)
    wet_img = _make_test_image('banana_peel.png')
    cls_resp = client.post('/api/v1/desagent/classify-image/', {
        'image': wet_img,
        'hint': 'banana peel food waste',
        'language': 'en',
    }, format='multipart')
    assert cls_resp.status_code == 200
    assert cls_resp.data['stream'] == 'WET'

    batt_img = _make_test_image('old_battery.png', color=(200, 40, 40))
    batt_resp = client.post('/api/v1/desagent/classify-image/', {
        'image': batt_img,
        'hint': 'used lithium battery',
        'language': 'mr',
    }, format='multipart')
    assert batt_resp.status_code == 200
    assert batt_resp.data['stream'] == 'SPECIAL_CARE'
    assert batt_resp.data['language'] == 'mr'

    # Verify conversations persisted in desagent.Chat
    assert Chat.objects.filter(cm_user=citizen).count() == 5


@pytest.mark.django_db
def test_dashboard_and_legacy_routes(client):
    home_resp = client.get('/')
    assert home_resp.status_code == 200
    assert b'DES Solution 2.0' in home_resp.content
    assert b'DevEnviroSmart Solution 2.0' in home_resp.content
    assert b'des2_logo.svg' in home_resp.content
    assert client.get('/dashboard/').status_code == 302

    user = _make_user('dash_user', UserProfile.ROLE_WARD_OFFICER)
    client.force_login(user)
    dash = client.get('/dashboard/')
    assert dash.status_code == 200
    assert b'India SWM 2026 Command Center' in dash.content
    assert client.get('/desagent-chatbot').status_code == 200


@pytest.mark.django_db
def test_bugfixes_across_legacy_modules(client):
    citizen = _make_user('legacy_cit', UserProfile.ROLE_CITIZEN)
    staff = User.objects.create_user(
        username='legacy_staff',
        password='Pass1234!',
        email='staff@example.com',
        is_staff=True,
    )

    # Non-staff blocked from staff-only article creation
    client.force_login(citizen)
    resp_unauth_art = client.post('/addarticle/', {
        'art_title': 'Blocked',
        'art_author': 'Citizen',
        'art_content': 'Should not be saved',
    })
    assert resp_unauth_art.status_code == 302
    assert not Article.objects.filter(art_title='Blocked').exists()

    # Staff can publish article even without cover image and /article/ renders 200
    client.force_login(staff)
    resp_art = client.post('/addarticle/', {
        'art_title': '2026 SWM Update',
        'art_author': 'Staff Officer',
        'art_content': 'Four stream rules verified.',
    })
    assert resp_art.status_code == 302
    assert resp_art.url.endswith('/article/')
    assert Article.objects.filter(art_title='2026 SWM Update').exists()
    art_list = client.get('/article/')
    assert art_list.status_code == 200
    assert b'2026 SWM Update' in art_list.content

    # Forum create_post redirects to post_detail and blank comment is rejected
    client.force_login(citizen)
    resp_fp = client.post('/post/create/', {
        'fp_title': 'Bin Pickup Timing',
        'fp_content': 'Does dry waste van arrive at 8 AM?',
    })
    post = ForumPost.objects.get(fp_title='Bin Pickup Timing')
    assert resp_fp.status_code == 302
    assert resp_fp.url.endswith(f'/post/detail/{post.pk}/')

    client.post(f'/post/{post.pk}/comment/', {'cmfp_content': '   '})
    assert Comment.objects.filter(post=post).count() == 0

    resp_cmt = client.post(f'/post/{post.pk}/comment/', {'cmfp_content': 'Confirmed 8:15 AM.'})
    assert resp_cmt.status_code == 302
    assert Comment.objects.filter(post=post).count() == 1

    # Feedback & targeted staff reply
    fb = Feedback.objects.create(
        fb_uname=citizen.username,
        fb_email=citizen.email,
        fb_content='Need sanitary bin near Block C.',
    )
    assert client.post(f'/submit_admin_reply/{fb.id}/', {'fbr_reply_content': 'Hack'}).status_code == 302
    assert FeedbackReply.objects.filter(feedback=fb).count() == 0

    client.force_login(staff)
    resp_reply = client.post(f'/submit_admin_reply/{fb.id}/', {'fbr_reply_content': 'Dispatched.'})
    assert resp_reply.status_code == 302
    assert FeedbackReply.objects.filter(feedback=fb, fbr_reply_content='Dispatched.').exists()

    # PowerBI PDF link uses static asset path, and logout redirects cleanly
    pdf_resp = client.get('/pdfpowerbi/')
    assert pdf_resp.status_code == 200
    assert b'/static/home/DESSoln.pdf' in pdf_resp.content
    logout_resp = client.get('/logout/')
    assert logout_resp.status_code == 302
    assert logout_resp.url == '/'
