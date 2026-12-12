from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from .models import Comment, ForumPost


@login_required(login_url='/login')
def forumpost(request):
    posts = ForumPost.objects.select_related('fp_author').all().order_by('-fp_created_at')
    return render(request, 'forumpost/forumpost.html', {'posts': posts})


@login_required(login_url='/login')
def create_post(request):
    if request.method == 'POST':
        fp_title = (request.POST.get('fp_title') or '').strip()
        fp_content = (request.POST.get('fp_content') or '').strip()
        if fp_title and fp_content:
            forum_post = ForumPost.objects.create(
                fp_title=fp_title,
                fp_content=fp_content,
                fp_author=request.user,
            )
            messages.success(request, 'Forum post published.')
            return redirect('post_detail', pk=forum_post.pk)
        messages.error(request, 'Both title and content are required.')
    return render(request, 'forumpost/create_fp.html')


@login_required(login_url='/login')
def post_detail(request, pk):
    post = get_object_or_404(ForumPost.objects.select_related('fp_author'), pk=pk)
    comments = post.comment_set.select_related('cmfp_author').all().order_by('cmfp_created_at')
    return render(request, 'forumpost/fp_detail.html', {'post': post, 'comments': comments})


@login_required(login_url='/login')
def add_comment(request, pk):
    post = get_object_or_404(ForumPost, pk=pk)
    if request.method == 'POST':
        cmfp_content = (request.POST.get('cmfp_content') or '').strip()
        if cmfp_content:
            Comment.objects.create(
                cmfp_content=cmfp_content,
                post=post,
                cmfp_author=request.user,
            )
            messages.success(request, 'Comment added.')
            return redirect('post_detail', pk=pk)
        messages.error(request, 'Comment cannot be empty.')
    return render(request, 'forumpost/add_comment.html', {'post': post})
