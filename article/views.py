from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from .models import Article


@login_required(login_url='/login')
def addarticlepage(request):
    if not request.user.is_staff:
        messages.error(request, 'Only staff / ward officers can publish articles.')
        return redirect('articlepage')

    if request.method == 'POST':
        art_title = (request.POST.get('art_title') or '').strip()
        art_content = (request.POST.get('art_content') or '').strip()
        art_image = request.FILES.get('art_image')
        art_author = (request.POST.get('art_author') or request.user.username).strip()

        if not art_title or not art_content:
            messages.error(request, 'Title and content are required.')
            return render(request, 'article/createarticle.html')

        Article.objects.create(
            art_title=art_title,
            art_content=art_content,
            art_author=art_author,
            art_image=art_image or '',
        )
        messages.success(request, 'Article created successfully.')
        return redirect('articlepage')
    return render(request, 'article/createarticle.html')


@login_required(login_url='/login')
def articlepage(request):
    articles = Article.objects.all().order_by('-art_created_at')
    return render(request, 'article/articlepage.html', {'articles': articles})
