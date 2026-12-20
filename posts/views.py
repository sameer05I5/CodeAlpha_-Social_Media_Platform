from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.timesince import timesince
from django.views.decorators.http import require_POST

from accounts.models import Follow

from .forms import CommentForm, PostForm
from .models import Comment, Like, Post


def _is_ajax(request):
    return (
        request.headers.get('X-Requested-With') == 'XMLHttpRequest'
        or 'application/json' in request.headers.get('Accept', '')
    )


@login_required
def home_view(request):
    feed_mode = request.GET.get('feed', 'all')
    following_ids = list(
        Follow.objects.filter(follower=request.user).values_list('following_id', flat=True)
    )

    posts_qs = (
        Post.objects
        .select_related('author', 'author__profile')
        .prefetch_related('comments__author__profile', 'likes')
        .annotate(likes_total=Count('likes', distinct=True), comments_total=Count('comments', distinct=True))
        .order_by('-created_at')
    )

    if feed_mode == 'following':
        posts_qs = posts_qs.filter(Q(author_id__in=following_ids) | Q(author=request.user))

    paginator = Paginator(posts_qs, 6)
    page_obj = paginator.get_page(request.GET.get('page'))

    liked_post_ids = set(
        Like.objects.filter(user=request.user, post__in=page_obj.object_list).values_list('post_id', flat=True)
    )

    for post in page_obj.object_list:
        post.is_liked = post.id in liked_post_ids
        post.recent_comments = list(post.comments.all())[-3:]

    suggested_users = (
        User.objects
        .select_related('profile')
        .exclude(pk__in=following_ids + [request.user.pk])
        .annotate(followers_total=Count('follower_relations'))
        .order_by('-followers_total', '-date_joined')[:5]
    )

    context = {
        'page_obj': page_obj,
        'feed_mode': feed_mode,
        'suggested_users': suggested_users,
        'following_count': len(following_ids),
        'comment_form': CommentForm(),
        'active_nav': 'home',
    }
    return render(request, 'home.html', context)


@login_required
def explore_view(request):
    query = request.GET.get('q', '').strip()
    following_ids = set(
        Follow.objects.filter(follower=request.user).values_list('following_id', flat=True)
    )

    posts_qs = (
        Post.objects
        .select_related('author', 'author__profile')
        .annotate(likes_total=Count('likes', distinct=True), comments_total=Count('comments', distinct=True))
        .order_by('-created_at')
    )

    users_qs = (
        User.objects
        .select_related('profile')
        .exclude(pk=request.user.pk)
        .annotate(
            followers_total=Count('follower_relations', distinct=True),
            posts_total=Count('posts', distinct=True),
        )
        .order_by('-followers_total', '-date_joined')
    )

    if query:
        posts_qs = posts_qs.filter(Q(caption__icontains=query) | Q(author__username__icontains=query))
        users_qs = users_qs.filter(
            Q(username__icontains=query)
            | Q(profile__full_name__icontains=query)
            | Q(first_name__icontains=query)
            | Q(last_name__icontains=query)
        )

    users_list = list(users_qs[:12])
    for u in users_list:
        u.is_following = u.id in following_ids

    paginator = Paginator(posts_qs, 12)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(request, 'explore.html', {
        'query': query,
        'users_list': users_list,
        'page_obj': page_obj,
        'active_nav': 'explore',
    })


@login_required
def create_post_view(request):
    if request.method == 'POST':
        form = PostForm(request.POST, request.FILES)
        if form.is_valid():
            post = form.save(commit=False)
            post.author = request.user
            post.save()
            messages.success(request, 'Your post has been shared!')
            return redirect('home')
        messages.error(request, 'Please fix the errors below to publish your post.')
    else:
        form = PostForm()

    return render(request, 'create_post.html', {'form': form, 'active_nav': 'create'})


@login_required
def post_detail_view(request, pk):
    post = get_object_or_404(
        Post.objects.select_related('author', 'author__profile').annotate(
            likes_total=Count('likes', distinct=True),
            comments_total=Count('comments', distinct=True),
        ),
        pk=pk,
    )
    comments = post.comments.select_related('author', 'author__profile').order_by('created_at')
    is_liked = Like.objects.filter(user=request.user, post=post).exists()
    is_following = (
        False
        if request.user == post.author
        else Follow.objects.filter(follower=request.user, following=post.author).exists()
    )

    return render(request, 'post_detail.html', {
        'post': post,
        'comments': comments,
        'is_liked': is_liked,
        'is_following': is_following,
        'comment_form': CommentForm(),
    })


@login_required
def edit_post_view(request, pk):
    post = get_object_or_404(Post, pk=pk)
    if post.author != request.user:
        messages.error(request, 'You can only edit your own posts.')
        return redirect('post_detail', pk=post.pk)

    if request.method == 'POST':
        form = PostForm(request.POST, request.FILES, instance=post)
        if form.is_valid():
            form.save()
            messages.success(request, 'Post updated successfully!')
            return redirect('post_detail', pk=post.pk)
        messages.error(request, 'Please correct the errors below.')
    else:
        form = PostForm(instance=post)

    return render(request, 'edit_post.html', {'form': form, 'post': post})


@login_required
@require_POST
def delete_post_view(request, pk):
    post = get_object_or_404(Post, pk=pk)
    if post.author != request.user:
        messages.error(request, 'You can only delete your own posts.')
        return redirect('home')

    # Clean up image file from disk if present
    if post.image and post.image.name:
        try:
            post.image.delete(save=False)
        except Exception:
            pass
    post.delete()
    messages.success(request, 'Post deleted.')
    return redirect('profile', username=request.user.username)


@login_required
@require_POST
def toggle_like_view(request, pk):
    post = get_object_or_404(Post, pk=pk)
    existing = Like.objects.filter(user=request.user, post=post).first()
    if existing:
        existing.delete()
        liked = False
    else:
        Like.objects.get_or_create(user=request.user, post=post)
        liked = True

    likes_count = post.likes.count()
    if _is_ajax(request):
        return JsonResponse({'liked': liked, 'likes_count': likes_count})

    return redirect(request.META.get('HTTP_REFERER') or reverse('post_detail', args=[post.pk]))


@login_required
@require_POST
def add_comment_view(request, pk):
    post = get_object_or_404(Post, pk=pk)
    form = CommentForm(request.POST)

    if not form.is_valid():
        error_msg = form.errors.get('text', ['Please enter a valid comment.'])[0]
        if _is_ajax(request):
            return JsonResponse({'error': error_msg}, status=400)
        messages.error(request, error_msg)
        return redirect(request.META.get('HTTP_REFERER') or reverse('post_detail', args=[post.pk]))

    comment = form.save(commit=False)
    comment.post = post
    comment.author = request.user
    comment.save()

    comments_count = post.comments.count()
    if _is_ajax(request):
        return JsonResponse({
            'comment': {
                'id': comment.id,
                'post_id': post.id,
                'author': comment.author.username,
                'author_url': reverse('profile', args=[comment.author.username]),
                'text': comment.text,
                'created_at': f'{timesince(comment.created_at)} ago',
                'can_delete': True,
                'delete_url': reverse('delete_comment', args=[comment.id]),
            },
            'comments_count': comments_count,
        }, status=201)

    messages.success(request, 'Comment posted!')
    return redirect(request.META.get('HTTP_REFERER') or reverse('post_detail', args=[post.pk]))


@login_required
@require_POST
def delete_comment_view(request, pk):
    comment = get_object_or_404(Comment, pk=pk)
    if comment.author != request.user:
        if _is_ajax(request):
            return JsonResponse({'error': 'You can only delete your own comments.'}, status=403)
        return HttpResponseForbidden('You can only delete your own comments.')

    post_id = comment.post_id
    comment.delete()
    comments_count = Comment.objects.filter(post_id=post_id).count()

    if _is_ajax(request):
        return JsonResponse({'deleted': True, 'comments_count': comments_count})

    messages.info(request, 'Comment deleted.')
    return redirect(request.META.get('HTTP_REFERER') or reverse('post_detail', args=[post_id]))
