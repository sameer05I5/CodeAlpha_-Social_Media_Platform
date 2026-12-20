from django.contrib import admin

from .models import Comment, Like, Post


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ('id', 'author', 'short_caption', 'created_at')
    search_fields = ('author__username', 'caption')
    list_select_related = ('author',)

    def short_caption(self, obj):
        return (obj.caption[:50] + '...') if len(obj.caption) > 50 else obj.caption


@admin.register(Like)
class LikeAdmin(admin.ModelAdmin):
    list_display = ('user', 'post', 'created_at')
    search_fields = ('user__username',)
    list_select_related = ('user', 'post')


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ('author', 'post', 'short_text', 'created_at')
    search_fields = ('author__username', 'text')
    list_select_related = ('author', 'post')

    def short_text(self, obj):
        return (obj.text[:50] + '...') if len(obj.text) > 50 else obj.text
