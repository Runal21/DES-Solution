"""
URL configuration for DESSoln project.
"""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from article.views import addarticlepage, articlepage
from compliance.web_views import compliance_dashboard
from desagent.views import chatbot
from feedback.views import (
    feedback_confirmation,
    feedbackform,
    feedbackview,
    submit_admin_reply,
)
from forumpost.views import add_comment, create_post, forumpost, post_detail
from home.views import (
    about,
    contact,
    home,
    loginpage,
    logoutpage,
    open_powerbi,
    registerpage,
)

urlpatterns = [
    path('', home, name='home'),
    path('dashboard/', compliance_dashboard, name='dashboard'),
    path('about/', about, name='about'),
    path('contact/', contact, name='contact'),

    path('login/', loginpage, name='login'),
    path('register/', registerpage, name='register'),
    path('logout/', logoutpage, name='logout'),

    path('article/', articlepage, name='articlepage'),
    path('addarticle/', addarticlepage, name='addarticlepage'),

    path('forumpost/', forumpost, name='forumpost'),
    path('post/create/', create_post, name='create_post'),
    path('post/detail/<int:pk>/', post_detail, name='post_detail'),
    path('post/<int:pk>/comment/', add_comment, name='add_comment'),

    path('pdfpowerbi/', open_powerbi, name='open_powerbi'),
    path('desagent-chatbot', chatbot, name='chatbot'),

    path('feedback/', feedbackview, name='feedbackview'),
    path('feedbackform/', feedbackform, name='feedbackform'),
    path('feedback_confirmation/', feedback_confirmation, name='feedback_confirmation'),
    path('submit_admin_reply/', submit_admin_reply, name='submit_admin_reply'),
    path('submit_admin_reply/<int:feedback_id>/', submit_admin_reply, name='submit_admin_reply_id'),

    # DES-Solution 2.0 Phase 1 MVP REST APIs
    path('api/v1/', include('compliance.urls')),
    path('api/v1/', include('telemetry.urls')),
    path('api/v1/', include('desagent.urls')),

    path('admin/', admin.site.urls),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
