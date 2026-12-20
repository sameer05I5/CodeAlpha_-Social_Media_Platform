from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q
from django.templatetags.static import static


class UserProfile(models.Model):
    """Extended profile data linked 1-to-1 with Django's built-in User."""

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    full_name = models.CharField(max_length=120, blank=True)
    bio = models.TextField(max_length=300, blank=True)
    avatar = models.ImageField(upload_to='profiles/', blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'@{self.user.username}'

    @property
    def display_name(self):
        if self.full_name:
            return self.full_name
        full = self.user.get_full_name()
        return full if full else self.user.username

    @property
    def avatar_url(self):
        """Return uploaded avatar URL if it exists on disk, else default avatar."""
        if self.avatar and self.avatar.name:
            try:
                if self.avatar.storage.exists(self.avatar.name):
                    return self.avatar.url
            except Exception:
                pass
        return static('images/default-avatar.svg')

    @property
    def followers_count(self):
        return self.user.follower_relations.count()

    @property
    def following_count(self):
        return self.user.following_relations.count()

    @property
    def posts_count(self):
        return self.user.posts.count()


class Follow(models.Model):
    """Directional follow relationship: follower follows following."""

    follower = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='following_relations',
    )
    following = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='follower_relations',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['follower', 'following'],
                name='unique_follow_relationship',
            ),
            models.CheckConstraint(
                condition=~Q(follower=F('following')),
                name='prevent_self_follow',
            ),
        ]

    def clean(self):
        if self.follower_id and self.following_id and self.follower_id == self.following_id:
            raise ValidationError('You cannot follow yourself.')

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f'@{self.follower.username} -> @{self.following.username}'
