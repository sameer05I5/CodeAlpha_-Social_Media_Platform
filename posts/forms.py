from django import forms
from django.core.exceptions import ValidationError

from .models import Comment, Post

MAX_POST_IMAGE_SIZE = 10 * 1024 * 1024  # 10 MB
ALLOWED_IMAGE_EXTENSIONS = ('.jpg', '.jpeg', '.png', '.gif', '.webp')


class PostForm(forms.ModelForm):
    """Form for creating and editing posts with image validation."""

    class Meta:
        model = Post
        fields = ('image', 'caption')
        widgets = {
            'image': forms.FileInput(attrs={
                'accept': 'image/*',
                'data-preview-target': 'post-image-preview',
            }),
            'caption': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 4,
                'placeholder': 'Write a caption for your post...',
                'maxlength': 2200,
            }),
        }

    def clean_image(self):
        image = self.cleaned_data.get('image')
        if image and hasattr(image, 'size'):
            if image.size > MAX_POST_IMAGE_SIZE:
                raise ValidationError('Post image must be smaller than 10 MB.')
            if not image.name.lower().endswith(ALLOWED_IMAGE_EXTENSIONS):
                raise ValidationError('Allowed image formats: JPG, JPEG, PNG, GIF, or WebP.')
        return image


class CommentForm(forms.ModelForm):
    """Form for adding comments to a post."""

    class Meta:
        model = Comment
        fields = ('text',)
        widgets = {
            'text': forms.TextInput(attrs={
                'class': 'comment-input',
                'placeholder': 'Add a comment...',
                'maxlength': 1000,
                'autocomplete': 'off',
            }),
        }

    def clean_text(self):
        text = self.cleaned_data.get('text', '').strip()
        if not text:
            raise ValidationError('Comment cannot be empty.')
        return text
