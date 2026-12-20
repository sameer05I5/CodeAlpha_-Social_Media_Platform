from io import BytesIO

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from PIL import Image

from .models import Follow, UserProfile


def make_test_image(name='avatar.png', color='purple'):
    buffer = BytesIO()
    img = Image.new('RGB', (64, 64), color=color)
    img.save(buffer, format='PNG')
    buffer.seek(0)
    return SimpleUploadedFile(name, buffer.read(), content_type='image/png')


class AccountsFlowTests(TestCase):
    def setUp(self):
        self.alice = User.objects.create_user(
            username='alice',
            email='alice@example.com',
            password='StrongPassword123!',
            first_name='Alice',
            last_name='Wonder',
        )
        self.bob = User.objects.create_user(
            username='bob',
            email='bob@example.com',
            password='StrongPassword123!',
        )

    def test_profile_auto_created_on_user_creation(self):
        self.assertTrue(UserProfile.objects.filter(user=self.alice).exists())
        self.assertEqual(self.alice.profile.display_name, 'Alice Wonder')

    def test_register_valid_and_duplicate(self):
        resp = self.client.post(reverse('register'), {
            'username': 'charlie',
            'full_name': 'Charlie Day',
            'email': 'charlie@example.com',
            'password1': 'ComplexPass99!',
            'password2': 'ComplexPass99!',
        })
        self.assertRedirects(resp, reverse('home'))
        self.assertTrue(User.objects.filter(username='charlie').exists())

        # Duplicate email/username rejected
        self.client.post(reverse('logout'))
        resp_dup = self.client.post(reverse('register'), {
            'username': 'charlie',
            'full_name': 'Charlie Clone',
            'email': 'charlie@example.com',
            'password1': 'ComplexPass99!',
            'password2': 'ComplexPass99!',
        })
        self.assertEqual(resp_dup.status_code, 200)
        self.assertEqual(User.objects.filter(username='charlie').count(), 1)

    def test_private_pages_require_login(self):
        for url in [
            reverse('home'),
            reverse('explore'),
            reverse('edit_profile'),
            reverse('profile', args=['alice']),
            reverse('followers', args=['alice']),
            reverse('following', args=['alice']),
        ]:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 302)
            self.assertIn(reverse('login'), resp['Location'])

    def test_login_logout_flow(self):
        resp = self.client.post(reverse('login'), {
            'username': 'alice',
            'password': 'StrongPassword123!',
        })
        self.assertRedirects(resp, reverse('home'))
        self.assertEqual(int(self.client.session['_auth_user_id']), self.alice.pk)

        resp_out = self.client.post(reverse('logout'))
        self.assertRedirects(resp_out, reverse('login'))

    def test_edit_profile_with_avatar(self):
        self.client.force_login(self.alice)
        avatar = make_test_image('alice_avatar.png')
        resp = self.client.post(reverse('edit_profile'), {
            'username': 'alice_new',
            'full_name': 'Alice Updated',
            'email': 'alice@example.com',
            'bio': 'Photographer and coffee lover.',
            'avatar': avatar,
        })
        self.assertRedirects(resp, reverse('profile', args=['alice_new']))
        self.alice.refresh_from_db()
        self.assertEqual(self.alice.username, 'alice_new')
        self.assertEqual(self.alice.profile.bio, 'Photographer and coffee lover.')
        self.assertTrue(bool(self.alice.profile.avatar))
        # Clean up uploaded test file
        self.alice.profile.avatar.delete(save=False)

    def test_follow_unfollow_and_prevent_self_follow(self):
        self.client.force_login(self.alice)

        # Self-follow blocked in view
        self_resp = self.client.post(
            reverse('toggle_follow', args=['alice']),
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(self_resp.status_code, 400)
        self.assertEqual(Follow.objects.count(), 0)

        # Self-follow blocked in model
        with self.assertRaises(ValidationError):
            Follow.objects.create(follower=self.alice, following=self.alice)

        # Follow bob via AJAX
        follow_resp = self.client.post(
            reverse('toggle_follow', args=['bob']),
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(follow_resp.status_code, 200)
        data = follow_resp.json()
        self.assertTrue(data['following'])
        self.assertEqual(data['followers_count'], 1)
        self.assertEqual(Follow.objects.count(), 1)

        # Check followers & following pages render
        self.assertEqual(self.client.get(reverse('followers', args=['bob'])).status_code, 200)
        self.assertEqual(self.client.get(reverse('following', args=['alice'])).status_code, 200)

        # Unfollow bob via AJAX
        unfollow_resp = self.client.post(
            reverse('toggle_follow', args=['bob']),
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(unfollow_resp.status_code, 200)
        self.assertFalse(unfollow_resp.json()['following'])
        self.assertEqual(Follow.objects.count(), 0)
