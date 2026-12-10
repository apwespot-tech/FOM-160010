from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from .models import Category, Item, Offer

User = get_user_model()


class ExchangeRuleTests(APITestCase):
    """Тесты главного бизнес-правила: принятие обмена блокирует обе вещи."""

    def setUp(self):
        self.anna = User.objects.create_user("anna", password="pass12345")
        self.boris = User.objects.create_user("boris", password="pass12345")
        self.clara = User.objects.create_user("clara", password="pass12345")
        category, _ = Category.objects.get_or_create(name="Книги")
        self.anna_item = Item.objects.create(owner=self.anna, title="Книга Анны", category=category)
        self.boris_item = Item.objects.create(owner=self.boris, title="Книга Бориса", category=category)
        self.clara_item = Item.objects.create(owner=self.clara, title="Книга Клары", category=category)

    def make_offer(self, user, from_item, to_item):
        self.client.force_authenticate(user)
        return self.client.post(
            "/api/offers/",
            {"from_item": from_item.pk, "to_item": to_item.pk},
            format="json",
        )

    def act(self, user, offer_id, action):
        self.client.force_authenticate(user)
        return self.client.post(f"/api/offers/{offer_id}/{action}/")

    def test_cannot_offer_someone_elses_item(self):
        response = self.make_offer(self.boris, self.anna_item, self.clara_item)
        self.assertEqual(response.status_code, 400)

    def test_cannot_offer_exchange_for_own_item(self):
        response = self.make_offer(self.anna, self.anna_item, self.anna_item)
        self.assertEqual(response.status_code, 400)

    def test_accept_makes_both_items_unavailable(self):
        offer_id = self.make_offer(self.anna, self.anna_item, self.boris_item).data["id"]
        response = self.act(self.boris, offer_id, "accept")
        self.assertEqual(response.status_code, 200)
        self.anna_item.refresh_from_db()
        self.boris_item.refresh_from_db()
        self.assertEqual(self.anna_item.status, Item.Status.IN_EXCHANGE)
        self.assertEqual(self.boris_item.status, Item.Status.IN_EXCHANGE)

    def test_only_recipient_can_accept(self):
        offer_id = self.make_offer(self.anna, self.anna_item, self.boris_item).data["id"]
        response = self.act(self.anna, offer_id, "accept")
        self.assertEqual(response.status_code, 403)

    def test_accept_rejects_other_pending_offers(self):
        first = self.make_offer(self.anna, self.anna_item, self.boris_item).data["id"]
        second = self.make_offer(self.clara, self.clara_item, self.boris_item).data["id"]

        self.assertEqual(self.act(self.boris, first, "accept").status_code, 200)

        self.assertEqual(Offer.objects.get(pk=second).status, Offer.Status.REJECTED)
        self.assertEqual(self.act(self.boris, second, "accept").status_code, 409)

    def test_item_in_exchange_cannot_get_new_offers(self):
        offer_id = self.make_offer(self.anna, self.anna_item, self.boris_item).data["id"]
        self.act(self.boris, offer_id, "accept")
        response = self.make_offer(self.clara, self.clara_item, self.boris_item)
        self.assertEqual(response.status_code, 400)

    def test_item_in_exchange_cannot_be_edited(self):
        offer_id = self.make_offer(self.anna, self.anna_item, self.boris_item).data["id"]
        self.act(self.boris, offer_id, "accept")
        self.client.force_authenticate(self.anna)
        response = self.client.patch(
            f"/api/items/{self.anna_item.pk}/", {"title": "Новое название"}, format="json"
        )
        self.assertEqual(response.status_code, 409)

    def test_complete_marks_items_exchanged(self):
        offer_id = self.make_offer(self.anna, self.anna_item, self.boris_item).data["id"]
        self.act(self.boris, offer_id, "accept")
        response = self.act(self.anna, offer_id, "complete")
        self.assertEqual(response.status_code, 200)
        self.anna_item.refresh_from_db()
        self.boris_item.refresh_from_db()
        self.assertEqual(self.anna_item.status, Item.Status.EXCHANGED)
        self.assertEqual(self.boris_item.status, Item.Status.EXCHANGED)
