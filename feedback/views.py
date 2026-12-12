from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from .models import Feedback, FeedbackReply


@login_required(login_url='/login')
def feedbackview(request):
    feedbacks = Feedback.objects.all().order_by('-fb_timestamp')
    feedback_with_replies = [
        (fb, FeedbackReply.objects.filter(feedback=fb).select_related('fbr_admin').order_by('fbr_timestamp'))
        for fb in feedbacks
    ]
    return render(request, 'feedback/feedbackview.html', {'feedback_with_replies': feedback_with_replies})


@login_required(login_url='/login')
def feedbackform(request):
    if request.method == 'POST':
        fb_uname = (request.POST.get('fb_uname') or request.user.username).strip()
        fb_email = (request.POST.get('fb_email') or request.user.email or f'{request.user.username}@local.test').strip()
        fb_content = (request.POST.get('fb_content') or '').strip()

        if fb_uname == request.user.username and fb_content:
            Feedback.objects.create(fb_uname=fb_uname, fb_email=fb_email, fb_content=fb_content)
            return redirect('feedback_confirmation')
        messages.error(request, 'Please provide valid feedback content for your account.')
    return render(request, 'feedback/feedbackform.html')


def feedback_confirmation(request):
    return render(request, 'feedback/feedback_confirmation.html')


@login_required(login_url='/login')
def submit_admin_reply(request, feedback_id=None):
    if not request.user.is_staff:
        messages.error(request, 'Only staff users can reply to feedback.')
        return redirect('feedbackview')

    if feedback_id is not None:
        feedback = get_object_or_404(Feedback, id=feedback_id)
    else:
        feedback = Feedback.objects.order_by('-fb_timestamp').first()

    if request.method == 'POST':
        fbr_reply_content = (request.POST.get('fbr_reply_content') or '').strip()
        if feedback is not None and fbr_reply_content:
            FeedbackReply.objects.create(
                feedback=feedback,
                fbr_admin=request.user,
                fbr_reply_content=fbr_reply_content,
            )
            messages.success(request, 'Reply submitted.')
            return redirect('feedbackview')
        messages.error(request, 'Reply content cannot be empty.')
    return render(request, 'feedback/admin_feedback.html', {'feedback': feedback})
