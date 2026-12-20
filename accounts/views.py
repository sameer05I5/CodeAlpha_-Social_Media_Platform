from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db.models import Count
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import EditProfileForm, LoginForm, RegisterForm
from .models import Follow, UserProfile


def _is_ajax(request):
    return (
        request.headers.get('X-Requested-With') == 'XMLHttpRequest'
        or 'application/json' in request.headers.get('Accept', '')
    )


def register_view(request):
    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, f'Welcome to Lumina, @{user.username}! Your account has been created.')
            return redirect('home')
        messages.error(request, 'Please fix the errors below to create your account.')
    else:
        form = RegisterForm()

    return render(request, 'register.html', {'form': form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        form = LoginForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            messages.success(request, f'Welcome back, @{user.username}!')
            next_url = request.POST.get('next') or request.GET.get('next')
            if next_url and next_url.startswith('/'):
                return redirect(next_url)
            return redirect('home')
        messages.error(request, 'Invalid username or password. Please try again.')
    else:
        form = LoginForm(request)

    return render(request, 'login.html', {'form': form, 'next': request.GET.get('next', '')})


@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, 'You have been logged out safely.')
    return redirect('login')


@login_required
def profile_view(request, username):
    profile_user = get_object_or_404(User.objects.select_related('profile'), username=username)
    profile, _ = UserProfile.objects.get_or_create(user=profile_user)

    posts = (
        profile_user.posts
        .annotate(likes_total=Count('likes', distinct=True), comments_total=Count('comments', distinct=True))
        .order_by('-created_at')
    )

    is_own_profile = request.user == profile_user
    is_following = False
    if not is_own_profile:
        is_following = Follow.objects.filter(follower=request.user, following=profile_user).exists()

    context = {
        'profile_user': profile_user,
        'profile': profile,
        'posts': posts,
        'posts_count': posts.count(),
        'followers_count': profile_user.follower_relations.count(),
        'following_count': profile_user.following_relations.count(),
        'is_own_profile': is_own_profile,
        'is_following': is_following,
        'active_nav': 'profile' if is_own_profile else '',
    }
    return render(request, 'profile.html', context)


@login_required
def edit_profile_view(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)

    if request.method == 'POST':
        form = EditProfileForm(request.POST, request.FILES, instance=profile, user=request.user)
        if form.is_valid():
            updated_profile = form.save()
            messages.success(request, 'Your profile has been updated!')
            return redirect('profile', username=updated_profile.user.username)
        messages.error(request, 'Please correct the errors below.')
    else:
        form = EditProfileForm(instance=profile, user=request.user)

    return render(request, 'edit_profile.html', {
        'form': form,
        'profile': profile,
        'active_nav': 'profile',
    })


@login_required
@require_POST
def toggle_follow_view(request, username):
    target_user = get_object_or_404(User, username=username)

    if target_user == request.user:
        if _is_ajax(request):
            return JsonResponse({'error': 'You cannot follow yourself.'}, status=400)
        messages.error(request, 'You cannot follow yourself.')
        return redirect('profile', username=username)

    existing = Follow.objects.filter(follower=request.user, following=target_user).first()
    if existing:
        existing.delete()
        is_following = False
        message = f'Unfollowed @{target_user.username}.'
    else:
        Follow.objects.get_or_create(follower=request.user, following=target_user)
        is_following = True
        message = f'You are now following @{target_user.username}!'

    if _is_ajax(request):
        return JsonResponse({
            'following': is_following,
            'followers_count': target_user.follower_relations.count(),
            'current_user_following_count': request.user.following_relations.count(),
            'message': message,
        })

    messages.success(request, message)
    next_url = request.POST.get('next') or request.META.get('HTTP_REFERER')
    if next_url:
        return redirect(next_url)
    return redirect('profile', username=target_user.username)


@login_required
def followers_view(request, username):
    target_user = get_object_or_404(User.objects.select_related('profile'), username=username)
    relations = (
        Follow.objects
        .filter(following=target_user)
        .select_related('follower', 'follower__profile')
        .order_by('-created_at')
    )
    following_ids = set(
        Follow.objects.filter(follower=request.user).values_list('following_id', flat=True)
    )
    followers = [
        {
            'user': rel.follower,
            'profile': rel.follower.profile,
            'is_following': rel.follower_id in following_ids,
            'followed_at': rel.created_at,
        }
        for rel in relations
    ]
    return render(request, 'followers.html', {
        'target_user': target_user,
        'followers': followers,
        'active_nav': 'followers' if target_user == request.user else '',
    })


@login_required
def following_view(request, username):
    target_user = get_object_or_404(User.objects.select_related('profile'), username=username)
    relations = (
        Follow.objects
        .filter(follower=target_user)
        .select_related('following', 'following__profile')
        .order_by('-created_at')
    )
    following_ids = set(
        Follow.objects.filter(follower=request.user).values_list('following_id', flat=True)
    )
    following_list = [
        {
            'user': rel.following,
            'profile': rel.following.profile,
            'is_following': rel.following_id in following_ids,
            'followed_at': rel.created_at,
        }
        for rel in relations
    ]
    return render(request, 'following.html', {
        'target_user': target_user,
        'following_list': following_list,
        'active_nav': 'following' if target_user == request.user else '',
    })
