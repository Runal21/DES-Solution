from django.urls import path

from .views import DesAgentAskAPIView, DesAgentClassifyImageAPIView

urlpatterns = [
    path('desagent/ask/', DesAgentAskAPIView.as_view(), name='api-desagent-ask'),
    path('desagent/classify-image/', DesAgentClassifyImageAPIView.as_view(), name='api-desagent-classify'),
]
