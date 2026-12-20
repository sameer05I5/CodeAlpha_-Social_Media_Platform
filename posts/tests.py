from io import BytesIO

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from PIL import Image

from .models import Comment, Like, Post


def make_test_image(name='post.png', color='blue'):
    buffer = BytesIO()
    img = Image.new('RGB', (120, 120), color=color)
    img.save(buffer, format='PNG')
    buffer.seek(0)
    return SimpleUploadedFile(name, buffer.read(), content_type='image/png')


class PostsFlowTests(TestCase):
    def setUp(self):
        self.alice = User.objects.create_user(username='alice', email='alice@example.com', password='StrongPassword123!')
        self.bob = User.objects.create_user(username='bob', email='bob@example.com', password='StrongPassword123!')
        self.created_posts = []

    def tearDown(self):
        for post in Post.objects.all():
            if post.image and post.image.name:
                try:
                    post.image.delete(save=False)
                except Exception:
                    pass

    def _create_post(self, author, caption='Sunset vibes'):
        return Post.objects.create(author=author, image=make_test_image(), caption=caption)

    def test_empty_home_and_explore_render(self):
        self.client.force_login(self.alice)
        self.assertEqual(self.client.get(reverse('home')).status_code, 200)
        self.assertEqual(self.client.get(reverse('home') + '?feed=following').status_code, 200)
        self.assertEqual(self.client.get(reverse('explore')).status_code, 200)

    def test_create_edit_delete_post_and_ownership(self):
        self.client.force_login(self.alice)

        # Create post
        resp = self.client.post(reverse('create_post'), {
            'image': make_test_image('city.png'),
            'caption': 'City skyline at dusk',
        })
        self.assertRedirects(resp, reverse('home'))
        post = Post.objects.get()
        self.assertEqual(post.author, self.alice)

        # Bob cannot edit or delete Alice's post
        self.client.force_login(self.bob)
        edit_denied = self.client.post(reverse('edit_post', args=[post.pk]), {'caption': 'Hacked!'})
        self.assertEqual(edit_denied.status_code, 302)
        post.refresh_from_db()
        self.assertEqual(post.caption, 'City skyline at dusk')

        del_denied = self.client.post(reverse('delete_post', args=[post.pk]))
        self.assertEqual(del_denied.status_code, 302)
        self.assertTrue(Post.objects.filter(pk=post.pk).exists())

        # Alice can edit & delete her own post
        self.client.force_login(self.alice)
        edit_ok = self.client.post(reverse('edit_post', args=[post.pk]), {'caption': 'Updated skyline'})
        self.assertRedirects(edit_ok, reverse('post_detail', args=[post.pk]))
        post.refresh_from_db()
        self.assertEqual(post.caption, 'Updated skyline')

        del_ok = self.client.post(reverse('delete_post', args=[post.pk]))
        self.assertRedirects(del_ok, reverse('profile', args=['alice']))
        self.assertFalse(Post.objects.filter(pk=post.pk).exists())

    def test_like_unlike_and_duplicate_constraint(self):
        post = self._create_post(self.alice)
        self.client.force_login(self.bob)

        resp_like = self.client.post(
            reverse('toggle_like', args=[post.pk]),
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(resp_like.status_code, 200)
        self.assertTrue(resp_like.json()['liked'])
        self.assertEqual(resp_like.json()['likes_count'], 1)

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Like.objects.create(user=self.bob, post=post)

        resp_unlike = self.client.post(
            reverse('toggle_like', args=[post.pk]),
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(resp_unlike.status_code, 200)
        self.assertFalse(resp_unlike.json()['liked'])
        self.assertEqual(resp_unlike.json()['likes_count'], 0)

    def test_comment_create_and_owner_only_delete(self):
        post = self._create_post(self.alice)
        self.client.force_login(self.bob)

        # Empty comment rejected
        empty_resp = self.client.post(
            reverse('add_comment', args=[post.pk]),
            {'text': '   '},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(empty_resp.status_code, 400)

        # Valid comment added
        add_resp = self.client.post(
            reverse('add_comment', args=[post.pk]),
            {'text': 'Amazing shot!'},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(add_resp.status_code, 201)
        comment_id = add_resp.json()['comment']['id']
        self.assertEqual(add_resp.json()['comments_count'], 1)

        # Alice cannot delete Bob's comment
        self.client.force_login(self.alice)
        denied_resp = self.client.post(
            reverse('delete_comment', args=[comment_id]),
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(denied_resp.status_code, 403)
        self.assertTrue(Comment.objects.filter(pk=comment_id).exists())

        # Bob can delete his own comment
        self.client.force_login(self.bob)
        ok_resp = self.client.post(
            reverse('delete_comment', args=[comment_id]),
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(ok_resp.status_code, 200)
        self.assertEqual(ok_resp.json()['comments_count'], 0)
        self.assertFalse(Comment.objects.filter(pk=comment_id).exists())

    def test_explore_search_and_pagination(self):
        self._create_post(self.alice, caption='Mountain hike in autumn')
        self._create_post(self.bob, caption='Morning espresso art')
        self.client.force_login(self.alice)

        search_resp = self.client.get(reverse('explore') + '?q=mountain')
        self.assertContains(search_resp, 'Mountain hike in autumn')
        self.assertNotContains(search_resp, 'Morning espresso art')

        user_resp = self.client.get(reverse('explore') + '?q=bob')
        self.assertContains(user_resp, '@bob')

    def test_missing_image_renders_gracefully(self):
        post = self._create_post(self.alice, caption='Missing file check')
        post.image.delete(save=False)
        self.client.force_login(self.alice)
        self.assertEqual(self.client.get(reverse('home')).status_code, 200)
        self.assertEqual(self.client.get(reverse('post_detail', args=[post.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse('profile', args=['alice'])).status_code, 200)
