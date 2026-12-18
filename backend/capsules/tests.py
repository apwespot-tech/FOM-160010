from datetime import timedelta

from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Capsule

User = get_user_model()


class CapsuleAPITests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="roman", password="password123")
        self.other_user = User.objects.create_user(username="alex", password="password123")
        self.client.force_authenticate(user=self.user)
        self.list_url = reverse("capsule-list")

    def test_register_and_login(self):
        self.client.force_authenticate(user=None)
        res = self.client.post(
            reverse("auth-register"),
            {"username": "newuser", "email": "new@example.com", "password": "secret123"},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertIn("access", res.data)

        login_res = self.client.post(
            reverse("auth-login"),
            {"username": "newuser", "password": "secret123"},
            format="json",
        )
        self.assertEqual(login_res.status_code, status.HTTP_200_OK)
        self.assertIn("access", login_res.data)

    def test_cannot_create_capsule_in_past(self):
        past = (timezone.now() - timedelta(minutes=5)).isoformat()
        res = self.client.post(
            self.list_url,
            {"title": "Past", "content": "Secret", "open_at": past},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("open_at", res.data)

    def test_locked_capsule_hides_content_on_server(self):
        future = timezone.now() + timedelta(days=2)
        res = self.client.post(
            self.list_url,
            {"title": "To Future", "content": "Top secret message", "open_at": future.isoformat()},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertFalse(res.data["is_opened"])
        self.assertIsNone(res.data["content"])
        self.assertGreater(res.data["seconds_remaining"], 0)

        capsule_id = res.data["id"]
        detail_res = self.client.get(reverse("capsule-detail", args=[capsule_id]))
        self.assertEqual(detail_res.status_code, status.HTTP_200_OK)
        self.assertIsNone(detail_res.data["content"])

        list_res = self.client.get(self.list_url)
        self.assertEqual(len(list_res.data), 1)
        self.assertIsNone(list_res.data[0]["content"])

    def test_opened_capsule_exposes_content(self):
        capsule = Capsule.objects.create(
            owner=self.user,
            title="Already Open",
            content="Hello from the past!",
            open_at=timezone.now() - timedelta(seconds=10),
        )
        detail_res = self.client.get(reverse("capsule-detail", args=[capsule.id]))
        self.assertEqual(detail_res.status_code, status.HTTP_200_OK)
        self.assertTrue(detail_res.data["is_opened"])
        self.assertEqual(detail_res.data["seconds_remaining"], 0)
        self.assertEqual(detail_res.data["content"], "Hello from the past!")

    def test_edit_and_delete_only_when_locked(self):
        locked = Capsule.objects.create(
            owner=self.user,
            title="Locked",
            content="Draft",
            open_at=timezone.now() + timedelta(hours=5),
        )
        patch_res = self.client.patch(
            reverse("capsule-detail", args=[locked.id]),
            {"title": "Updated Locked", "content": "Updated Draft"},
            format="json",
        )
        self.assertEqual(patch_res.status_code, status.HTTP_200_OK)
        self.assertIsNone(patch_res.data["content"])
        locked.refresh_from_db()
        self.assertEqual(locked.title, "Updated Locked")
        self.assertEqual(locked.content, "Updated Draft")

        # Simulate capsule opening
        Capsule.objects.filter(id=locked.id).update(open_at=timezone.now() - timedelta(minutes=1))

        forbidden_patch = self.client.patch(
            reverse("capsule-detail", args=[locked.id]),
            {"title": "Too Late"},
            format="json",
        )
        self.assertEqual(forbidden_patch.status_code, status.HTTP_403_FORBIDDEN)

        forbidden_delete = self.client.delete(reverse("capsule-detail", args=[locked.id]))
        self.assertEqual(forbidden_delete.status_code, status.HTTP_403_FORBIDDEN)

        # Locked capsule can be deleted
        another_locked = Capsule.objects.create(
            owner=self.user,
            title="Deletable",
            content="Bye",
            open_at=timezone.now() + timedelta(hours=1),
        )
        del_res = self.client.delete(reverse("capsule-detail", args=[another_locked.id]))
        self.assertEqual(del_res.status_code, status.HTTP_204_NO_CONTENT)

    def test_other_user_cannot_access_capsule(self):
        other_capsule = Capsule.objects.create(
            owner=self.other_user,
            title="Private",
            content="Secret",
            open_at=timezone.now() - timedelta(minutes=1),
        )
        res = self.client.get(reverse("capsule-detail", args=[other_capsule.id]))
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)

    def test_status_filtering(self):
        Capsule.objects.create(
            owner=self.user,
            title="Locked",
            content="A",
            open_at=timezone.now() + timedelta(hours=1),
        )
        Capsule.objects.create(
            owner=self.user,
            title="Opened",
            content="B",
            open_at=timezone.now() - timedelta(hours=1),
        )

        locked_res = self.client.get(f"{self.list_url}?status=locked")
        self.assertEqual(len(locked_res.data), 1)
        self.assertEqual(locked_res.data[0]["title"], "Locked")

        opened_res = self.client.get(f"{self.list_url}?status=opened")
        self.assertEqual(len(opened_res.data), 1)
        self.assertEqual(opened_res.data[0]["title"], "Opened")
