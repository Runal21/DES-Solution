from django.shortcuts import render
from django.http import JsonResponse
from rest_framework import status
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .classifier import classify_waste_image
from .knowledge_base import answer_waste_query
from .models import Chat


def chatbot(request):
    """Web chat view supporting persisted multilingual RAG + image classification."""
    if request.method == 'POST':
        lang = request.POST.get('language') or None
        uploaded_img = request.FILES.get('image')

        if uploaded_img is not None:
            hint = (request.POST.get('cm_message') or '').strip()
            try:
                result = classify_waste_image(uploaded_img, hint=hint, lang=lang or 'en')
            except Exception as exc:
                return JsonResponse({'error': f'Invalid image: {exc}'}, status=400)
            cm_message = hint or f'[Image] {uploaded_img.name}'
            cm_response = (
                f"[{result['stream']}] {result['stream_title']} — {result['disposal_instruction']}"
            )
            if request.user.is_authenticated:
                Chat.objects.create(
                    cm_user=request.user,
                    cm_message=cm_message,
                    cm_response=cm_response,
                    language=result['language'],
                    predicted_stream=result['stream'],
                    uploaded_image=uploaded_img,
                )
            return JsonResponse({
                'cm_message': cm_message,
                'cm_response': cm_response,
                'stream': result['stream'],
                'language': result['language'],
            })

        cm_message = (request.POST.get('cm_message') or '').strip()
        if not cm_message:
            return JsonResponse({'error': 'Message cannot be empty.'}, status=400)

        rag = answer_waste_query(cm_message, explicit_lang=lang)
        cm_response = rag['answer']

        if request.user.is_authenticated:
            Chat.objects.create(
                cm_user=request.user,
                cm_message=cm_message,
                cm_response=cm_response,
                language=rag['language'],
            )

        return JsonResponse({
            'cm_message': cm_message,
            'cm_response': cm_response,
            'language': rag['language'],
            'sources': rag['sources'],
        })

    chats = Chat.objects.filter(cm_user=request.user) if request.user.is_authenticated else []
    return render(request, 'desagent/desagent.html', {'chats': chats})


class DesAgentAskAPIView(APIView):
    """FR-08 DRF endpoint for EN/HI/MR SWM Rules 2026 RAG Q&A."""

    permission_classes = [IsAuthenticated]
    parser_classes = [JSONParser, FormParser]

    def post(self, request):
        query = (request.data.get('query') or request.data.get('message') or '').strip()
        if not query:
            return Response({'detail': 'query is required.'}, status=status.HTTP_400_BAD_REQUEST)
        lang = request.data.get('language')
        rag = answer_waste_query(query, explicit_lang=lang)
        Chat.objects.create(
            cm_user=request.user,
            cm_message=query,
            cm_response=rag['answer'],
            language=rag['language'],
        )
        return Response(rag)


class DesAgentClassifyImageAPIView(APIView):
    """FR-07 DRF endpoint for 4-stream waste item image classification."""

    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        image = request.FILES.get('image')
        if image is None:
            return Response({'detail': 'image file is required.'}, status=status.HTTP_400_BAD_REQUEST)
        hint = (request.data.get('hint') or '').strip()
        lang = request.data.get('language') or 'en'
        try:
            result = classify_waste_image(image, hint=hint, lang=lang)
        except Exception as exc:
            return Response({'detail': f'Invalid image file: {exc}'}, status=status.HTTP_400_BAD_REQUEST)

        Chat.objects.create(
            cm_user=request.user,
            cm_message=hint or f'[Image] {image.name}',
            cm_response=f"[{result['stream']}] {result['disposal_instruction']}",
            language=result['language'],
            predicted_stream=result['stream'],
            uploaded_image=image,
        )
        return Response(result)
