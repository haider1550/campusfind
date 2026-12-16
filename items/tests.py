import datetime
import io
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from accounts.models import User
from notifications.models import Notification

from . import matching, services
from .models import ApprovalStatus, CampusLocation, Category, FoundItem, ItemMatch, LostItem

MEDIA = tempfile.mkdtemp()
PW = "Str0ng!Pass#9"


def png_bytes(color="red"):
    buf = io.BytesIO()
    Image.new("RGB", (30, 30), color).save(buf, "PNG")
    return buf.getvalue()


class Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.cat = Category.objects.create(name="Electronics", icon="bi-phone")
        cls.idcat = Category.objects.create(name="ID Card", icon="bi-person-vcard", is_sensitive=True)
        cls.loc = CampusLocation.objects.create(name="Library", area="Academic")
        cls.loc2 = CampusLocation.objects.create(name="Computer Lab", area="Academic")
        cls.far = CampusLocation.objects.create(name="Sports Ground", area="Sports")
        cls.admin = User.objects.create_user("boss", "boss@x.com", PW, role="admin")
        cls.alice = User.objects.create_user("alice", "alice@x.com", PW)
        cls.bob = User.objects.create_user("bob", "bob@x.com", PW)

    def make_lost(self, user=None, **kw):
        data = dict(reporter=user or self.alice, title="Black phone", category=self.cat, location=self.loc,
                    description="Black Samsung phone with clear case", lost_date=timezone.localdate() - datetime.timedelta(days=3))
        data.update(kw)
        return LostItem.objects.create(**data)

    def make_found(self, user=None, **kw):
        data = dict(reporter=user or self.bob, title="Black phone", category=self.cat, location=self.loc,
                    description="Black Samsung phone with clear case", found_date=timezone.localdate() - datetime.timedelta(days=2))
        data.update(kw)
        return FoundItem.objects.create(**data)


@override_settings(MEDIA_ROOT=MEDIA)
class ReportingTests(Base):
    def post_lost(self, **extra):
        data = {"title": "Blue wallet", "category": self.cat.pk, "description": "Blue leather wallet",
                "lost_date": (timezone.localdate() - datetime.timedelta(days=1)).isoformat(), "location": self.loc.pk,
                "identifying_details": "Has a coffee stain"}
        data.update(extra)
        return self.client.post(reverse("items:create", args=["lost"]), data)

    def test_login_required_to_report(self):
        resp = self.client.get(reverse("items:create", args=["lost"]))
        self.assertEqual(resp.status_code, 302)

    def test_student_submits_lost_report_pending_and_owned(self):
        self.client.login(username="alice", password=PW)
        resp = self.post_lost()
        item = LostItem.objects.get(title="Blue wallet")
        self.assertRedirects(resp, item.get_absolute_url(), fetch_redirect_response=False)
        self.assertEqual(item.reporter, self.alice)
        self.assertEqual(item.approval_status, ApprovalStatus.PENDING)

    def test_found_report_with_image_upload(self):
        self.client.login(username="bob", password=PW)
        img = SimpleUploadedFile("pic.png", png_bytes(), content_type="image/png")
        resp = self.client.post(reverse("items:create", args=["found"]), {
            "title": "Keys", "category": self.cat.pk, "description": "Set of keys", "location": self.loc.pk,
            "found_date": timezone.localdate().isoformat(), "currently_kept_at": "With me", "image": img})
        self.assertEqual(resp.status_code, 302)
        item = FoundItem.objects.get(title="Keys")
        self.assertTrue(item.image.name.startswith("item_images/found/"))
        self.assertNotIn("pic", item.image.name)  # uploaded name is never trusted

    def test_fake_image_rejected(self):
        self.client.login(username="alice", password=PW)
        bad = SimpleUploadedFile("evil.png", b"not really an image", content_type="image/png")
        resp = self.post_lost(image=bad)
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(LostItem.objects.filter(title="Blue wallet").exists())
        script = SimpleUploadedFile("x.php", b"<?php ?>", content_type="image/png")
        self.assertEqual(self.post_lost(image=script).status_code, 200)

    def test_future_date_and_duplicate_rejected(self):
        self.client.login(username="alice", password=PW)
        future = (timezone.localdate() + datetime.timedelta(days=2)).isoformat()
        self.assertEqual(self.post_lost(lost_date=future).status_code, 200)
        self.assertFalse(LostItem.objects.exists())
        self.post_lost()
        self.post_lost()
        self.assertEqual(LostItem.objects.count(), 1)

    def test_admin_report_is_auto_approved(self):
        self.client.login(username="boss", password=PW)
        self.post_lost()
        self.assertEqual(LostItem.objects.get().approval_status, ApprovalStatus.APPROVED)

    def test_unapproved_report_hidden_from_public_but_visible_to_owner_and_admin(self):
        item = self.make_lost()
        url = item.get_absolute_url()
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertNotContains(self.client.get(reverse("items:list", args=["lost"])), "Black phone")
        self.client.login(username="bob", password=PW)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.login(username="alice", password=PW)
        self.assertEqual(self.client.get(url).status_code, 200)
        self.client.login(username="boss", password=PW)
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_private_details_hidden_from_other_users(self):
        item = self.make_lost(identifying_details="SECRET-SERIAL-123", approval_status="approved")
        self.assertNotContains(self.client.get(item.get_absolute_url()), "SECRET-SERIAL-123")
        self.client.login(username="bob", password=PW)
        self.assertNotContains(self.client.get(item.get_absolute_url()), "SECRET-SERIAL-123")
        self.client.login(username="alice", password=PW)
        self.assertContains(self.client.get(item.get_absolute_url()), "SECRET-SERIAL-123")

    def test_only_owner_can_edit_or_delete(self):
        item = self.make_lost(approval_status="approved")
        self.client.login(username="bob", password=PW)
        self.assertEqual(self.client.get(reverse("items:edit", args=["lost", item.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("items:delete", args=["lost", item.pk])).status_code, 404)
        self.assertTrue(LostItem.objects.filter(pk=item.pk).exists())
        self.client.login(username="alice", password=PW)
        self.assertEqual(self.client.post(reverse("items:delete", args=["lost", item.pk])).status_code, 302)
        self.assertFalse(LostItem.objects.filter(pk=item.pk).exists())

    def test_edit_of_approved_report_requires_reapproval(self):
        item = self.make_lost(approval_status="approved")
        self.client.login(username="alice", password=PW)
        self.client.post(reverse("items:edit", args=["lost", item.pk]), {
            "title": "Black phone v2", "category": self.cat.pk, "description": "Updated", "location": self.loc.pk,
            "lost_date": item.lost_date.isoformat(), "identifying_details": ""})
        item.refresh_from_db()
        self.assertEqual(item.title, "Black phone v2")
        self.assertEqual(item.approval_status, "pending")

    def test_sensitive_photo_hidden_from_public(self):
        item = self.make_lost(category=self.idcat, approval_status="approved")
        item.image.save("x.png", SimpleUploadedFile("x.png", png_bytes()), save=True)
        url = reverse("items:image", args=["lost", item.pk])
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 302)
        self.assertIn("private-item.svg", resp["Location"])
        self.client.login(username="alice", password=PW)
        self.assertEqual(self.client.get(url)["Content-Type"], "image/png")
        self.client.login(username="bob", password=PW)
        self.assertEqual(self.client.get(url).status_code, 302)

    def test_edit_form_and_django_admin_render_with_existing_photo(self):
        item = self.make_lost(approval_status="approved")
        item.image.save("x.png", SimpleUploadedFile("x.png", png_bytes()), save=True)
        self.client.login(username="alice", password=PW)
        self.assertEqual(self.client.get(reverse("items:edit", args=["lost", item.pk])).status_code, 200)
        root = User.objects.create_superuser("root", "root@x.com", PW)
        self.client.force_login(root)
        self.assertEqual(self.client.get(reverse("admin:items_lostitem_change", args=[item.pk])).status_code, 200)

    def test_normal_photo_is_public_when_approved(self):
        item = self.make_lost(approval_status="approved")
        item.image.save("x.png", SimpleUploadedFile("x.png", png_bytes()), save=True)
        resp = self.client.get(reverse("items:image", args=["lost", item.pk]))
        self.assertEqual(resp.status_code, 200)

    def test_qr_code_png_and_no_private_data(self):
        item = self.make_lost(approval_status="approved", identifying_details="SECRET")
        resp = self.client.get(reverse("items:qr", args=["lost", item.pk]))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp["Content-Type"], "image/png")
        self.assertTrue(resp.content.startswith(b"\x89PNG"))
        self.assertNotIn(b"SECRET", resp.content)
        pending = self.make_lost(title="Hidden", approval_status="pending")
        self.assertEqual(self.client.get(reverse("items:qr", args=["lost", pending.pk])).status_code, 404)


class BrowseTests(Base):
    def setUp(self):
        today = timezone.localdate()
        for i in range(12):
            self.make_lost(title=f"Item {i:02d}", lost_date=today - datetime.timedelta(days=i), approval_status="approved")
        self.make_lost(title="Special umbrella", category=self.idcat, location=self.far, approval_status="approved",
                       lost_date=today - datetime.timedelta(days=20))

    def get(self, **params):
        return self.client.get(reverse("items:list", args=["lost"]), params)

    def test_pagination(self):
        resp = self.get()
        self.assertEqual(len(resp.context["page_obj"]), 9)
        self.assertEqual(len(self.get(page=2).context["page_obj"]), 4)

    def test_search_filter_sort(self):
        self.assertEqual(self.get(q="umbrella").context["total"], 1)
        self.assertEqual(self.get(category=self.idcat.pk).context["total"], 1)
        self.assertEqual(self.get(location=self.far.pk).context["total"], 1)
        today = timezone.localdate()
        df = (today - datetime.timedelta(days=3)).isoformat()
        self.assertEqual(self.get(date_from=df).context["total"], 4)
        self.assertEqual(self.get(date_to=(today - datetime.timedelta(days=10)).isoformat()).context["total"], 3)
        titles = [i.title for i in self.get(sort="title").context["page_obj"]]
        self.assertEqual(titles, sorted(titles))

    def test_empty_state_message(self):
        self.assertContains(self.get(q="zzzzzz"), "No items match your search")

    def test_found_page_public(self):
        self.assertEqual(self.client.get(reverse("items:list", args=["found"])).status_code, 200)

    def test_invalid_kind_404(self):
        self.assertEqual(self.client.get("/items/stolen/").status_code, 404)


class MatchingTests(Base):
    def test_identical_reports_score_high(self):
        score, reasons = matching.score_pair(self.make_lost(), self.make_found())
        self.assertGreaterEqual(score, 85)
        self.assertEqual(sum(r["points"] for r in reasons), score)
        self.assertEqual({r["label"] for r in reasons}, {"Item name", "Category", "Location", "Date", "Description keywords"})

    def test_unrelated_reports_score_low(self):
        lost = self.make_lost()
        found = self.make_found(title="Yellow umbrella", category=self.idcat, location=self.far,
                                description="Large yellow umbrella", found_date=timezone.localdate() - datetime.timedelta(days=60))
        found.refresh_from_db()
        score, _ = matching.score_pair(lost, found)
        self.assertLess(score, matching.THRESHOLD)

    def test_found_before_lost_gets_no_date_points(self):
        lost = self.make_lost(lost_date=timezone.localdate() - datetime.timedelta(days=1))
        found = self.make_found(found_date=timezone.localdate() - datetime.timedelta(days=5))
        date_reason = [r for r in matching.score_pair(lost, found)[1] if r["label"] == "Date"][0]
        self.assertEqual(date_reason["points"], 0)

    def test_same_area_gets_partial_location_points(self):
        lost, found = self.make_lost(), self.make_found(location=self.loc2)
        loc = [r for r in matching.score_pair(lost, found)[1] if r["label"] == "Location"][0]
        self.assertEqual(loc["points"], 10)

    def test_approval_creates_match_and_notification(self):
        lost, found = self.make_lost(), self.make_found()
        services.approve_report(lost, self.admin)
        self.assertEqual(ItemMatch.objects.count(), 0)  # nothing to compare yet
        services.approve_report(found, self.admin)
        match = ItemMatch.objects.get()
        self.assertGreaterEqual(match.score, matching.THRESHOLD)
        self.assertTrue(Notification.objects.filter(user=self.alice, kind="match").exists())
        services.approve_report(found, self.admin)  # re-running must not duplicate
        self.assertEqual(ItemMatch.objects.count(), 1)
        self.assertEqual(Notification.objects.filter(kind="match").count(), 1)

    def test_users_are_never_matched_with_their_own_reports(self):
        lost = self.make_lost(user=self.alice)
        found = self.make_found(user=self.alice, title="Black phone!")
        services.approve_report(found, self.admin)
        services.approve_report(lost, self.admin)
        self.assertEqual(ItemMatch.objects.count(), 0)

    def test_matches_page_shows_disclaimer_only_to_owner(self):
        lost, found = self.make_lost(), self.make_found()
        services.approve_report(lost, self.admin)
        services.approve_report(found, self.admin)
        self.client.login(username="alice", password=PW)
        resp = self.client.get(reverse("items:matches"))
        self.assertContains(resp, "not proof of ownership")
        self.assertEqual(len(resp.context["matches"]), 1)
        self.client.login(username="bob", password=PW)
        self.assertEqual(len(self.client.get(reverse("items:matches")).context["matches"]), 0)
