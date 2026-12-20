from django.contrib.auth.models import User
from django.db import models


class Post(models.Model):
    """Image post with caption authored by a user."""

    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name='posts')
    image = models.ImageField(upload_to='posts/')
    caption = models.TextField(max_length=2200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        snippet = (self.caption[:40] + '...') if len(self.caption) > 40 else self.caption
        return f'Post #{self.pk} by @{self.author.username}: {snippet}'

    @property
    def has_image(self):
        """Return True only if an image is attached and exists on storage."""
        if self.image and self.image.name:
            try:
                return self.image.storage.exists(self.image.name)
            except Exception:
                return False
        return False

    @property
    def total_likes(self):
        return self.likes.count()

    @property
    def total_comments(self):
        return self.comments.count()


class Like(models.Model):
    """Unique like from a user on a post."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='likes')
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name='likes')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'post'],
                name='unique_post_like',
            ),
        ]

    def __str__(self):
        return f'@{self.user.username} likes Post #{self.post_id}'


class Comment(models.Model):
    """User comment on a post."""

    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name='comments')
    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name='comments')
    text = models.TextField(max_length=1000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f'Comment by @{self.author.username} on Post #{self.post_id}'
