import datetime
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from items import services as item_services
from items.models import FoundItem, ItemStatus, LostItem
from items.tests import PW, Base, png_bytes
from notifications.models import Notification

from .models import Claim, Handover

MEDIA = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=MEDIA)
class ClaimTests(Base):
    def setUp(self):
        self.carol = User.objects.create_user("carol", "carol@x.com", PW)
        self.found = self.make_found(identifying_details="FINDER-SECRET-77", approval_status="approved")
        self.lost = self.make_lost(approval_status="approved")

    def claim_url(self):
        return reverse("claims:create", args=[self.found.pk])

    def submit(self, user="alice", **extra):
        self.client.login(username=user, password=PW)
        data = {"explanation": "It is my phone", "private_details": "Lock screen is a cat photo", "lost_item": self.lost.pk}
        data.update(extra)
        return self.client.post(self.claim_url(), data)

    def test_claim_submission_creates_pending_claim_and_notifications(self):
        resp = self.submit()
        claim = Claim.objects.get()
        self.assertRedirects(resp, claim.get_absolute_url(), fetch_redirect_response=False)
        self.assertEqual(claim.status, "pending")
        self.assertTrue(Notification.objects.filter(user=self.alice, kind="claim_submitted").exists())
        self.assertTrue(Notification.objects.filter(user=self.admin, kind="new_claim").exists())

    def test_login_required_and_cannot_claim_own_found_item(self):
        self.assertEqual(self.client.get(self.claim_url()).status_code, 302)
        self.client.login(username="bob", password=PW)  # bob reported it as found
        self.client.post(self.claim_url(), {"explanation": "x", "private_details": "long enough detail"})
        self.assertFalse(Claim.objects.exists())

    def test_duplicate_active_claim_blocked(self):
        self.submit()
        self.submit()
        self.assertEqual(Claim.objects.count(), 1)

    def test_cannot_link_someone_elses_lost_report(self):
        other = self.make_lost(user=self.carol, title="Carol's thing", approval_status="approved")
        resp = self.submit(lost_item=other.pk)
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(Claim.objects.exists())

    def test_short_private_details_rejected(self):
        self.assertEqual(self.submit(private_details="short").status_code, 200)
        self.assertFalse(Claim.objects.exists())

    def test_evidence_upload_validated(self):
        bad = SimpleUploadedFile("proof.exe", b"MZ....", content_type="application/octet-stream")
        self.assertEqual(self.submit(evidence=bad).status_code, 200)
        self.assertFalse(Claim.objects.exists())
        good = SimpleUploadedFile("proof.png", png_bytes(), content_type="image/png")
        self.submit(evidence=good)
        self.assertTrue(Claim.objects.get().evidence.name.startswith("evidence/"))

    def test_claim_privacy(self):
        self.submit(evidence=SimpleUploadedFile("proof.png", png_bytes(), content_type="image/png"))
        claim = Claim.objects.get()
        detail, evidence = claim.get_absolute_url(), reverse("claims:evidence", args=[claim.pk])
        for who in ("bob", "carol"):  # bob is the finder: he must NOT see the claimant's private info
            self.client.login(username=who, password=PW)
            self.assertEqual(self.client.get(detail).status_code, 404, who)
            self.assertEqual(self.client.get(evidence).status_code, 404, who)
        self.client.logout()
        self.assertEqual(self.client.get(detail).status_code, 302)
        for who in ("alice", "boss"):
            self.client.login(username=who, password=PW)
            self.assertEqual(self.client.get(detail).status_code, 200)
            self.assertEqual(self.client.get(evidence).status_code, 200)

    def test_my_claims_lists_only_own(self):
        self.submit()
        self.client.login(username="carol", password=PW)
        self.assertEqual(len(self.client.get(reverse("claims:list")).context["claims"]), 0)

    def test_finder_private_details_not_public_but_visible_to_admin_review(self):
        self.submit()
        self.client.login(username="carol", password=PW)
        self.assertNotContains(self.client.get(self.found.get_absolute_url()), "FINDER-SECRET-77")
        self.client.login(username="boss", password=PW)
        claim = Claim.objects.get()
        self.assertContains(self.client.get(reverse("admin_panel:claim_review", args=[claim.pk])), "FINDER-SECRET-77")

    def test_evidence_file_has_no_public_url(self):
        self.submit(evidence=SimpleUploadedFile("proof.png", png_bytes(), content_type="image/png"))
        with self.assertRaises(ValueError):
            Claim.objects.get().evidence.url


@override_settings(MEDIA_ROOT=MEDIA)
class AdminVerificationTests(Base):
    def setUp(self):
        self.found = self.make_found(approval_status="approved")
        self.lost = self.make_lost(approval_status="approved")
        self.claim = Claim.objects.create(found_item=self.found, claimant=self.alice, lost_item=self.lost,
                                          explanation="mine", private_details="cat photo lock screen")
        self.url = reverse("admin_panel:claim_review", args=[self.claim.pk])
        self.client.login(username="boss", password=PW)

    def act(self, action, **data):
        return self.client.post(self.url, {"action": action, **data})

    def test_full_workflow_to_handover(self):
        self.act("review")
        self.claim.refresh_from_db()
        self.assertEqual(self.claim.status, "under_review")
        self.act("approve", notes="Details match.")
        self.claim.refresh_from_db(); self.found.refresh_from_db()
        self.assertEqual(self.claim.status, "approved")
        self.assertEqual(self.claim.reviewed_by, self.admin)
        self.assertEqual(self.found.status, ItemStatus.CLAIMED)
        self.assertTrue(Notification.objects.filter(user=self.alice, kind="claim_approved").exists())
        self.act("handover", **{"h-received_by_name": "Alice A", "h-received_student_id": "A-1", "h-notes": "ID checked"})
        self.assertTrue(Handover.objects.filter(claim=self.claim).exists())
        self.found.refresh_from_db(); self.lost.refresh_from_db()
        self.assertEqual(self.found.status, ItemStatus.RETURNED)
        self.assertEqual(self.lost.status, ItemStatus.RETURNED)
        self.assertTrue(Notification.objects.filter(user=self.alice, kind="recovered").exists())
        self.assertTrue(Notification.objects.filter(user=self.bob, kind="recovered").exists())
        from items.models import StatusHistory
        self.assertGreaterEqual(StatusHistory.objects.filter(object_type="claim", object_id=self.claim.pk).count(), 3)

    def test_reject_requires_note_and_notifies(self):
        self.act("reject", notes="")
        self.claim.refresh_from_db()
        self.assertEqual(self.claim.status, "pending")
        self.act("reject", notes="Details do not match.")
        self.claim.refresh_from_db()
        self.assertEqual(self.claim.status, "rejected")
        self.assertTrue(Notification.objects.filter(user=self.alice, kind="claim_rejected").exists())

    def test_cannot_handover_unapproved_claim_or_twice(self):
        self.act("handover", **{"h-received_by_name": "X"})
        self.assertFalse(Handover.objects.exists())
        self.act("approve")
        self.act("handover", **{"h-received_by_name": "Alice"})
        self.act("handover", **{"h-received_by_name": "Alice again"})
        self.assertEqual(Handover.objects.count(), 1)

    def test_approving_one_claim_rejects_competing_claims(self):
        other = Claim.objects.create(found_item=self.found, claimant=User.objects.create_user("dan", "d@x.com", PW),
                                     explanation="no mine", private_details="something something")
        self.act("approve")
        other.refresh_from_db()
        self.assertEqual(other.status, "rejected")

    def test_student_cannot_decide_on_claims(self):
        self.client.login(username="alice", password=PW)
        self.assertEqual(self.act("approve").status_code, 403)
        self.claim.refresh_from_db()
        self.assertEqual(self.claim.status, "pending")


class AdminPanelTests(Base):
    def setUp(self):
        self.client.login(username="boss", password=PW)

    def test_all_admin_pages_render(self):
        found = self.make_found(approval_status="approved")
        Claim.objects.create(found_item=found, claimant=self.alice, explanation="x", private_details="1234567890 abc")
        for name, args in [("dashboard", []), ("analytics", []), ("students", []), ("claims", []), ("handovers", []),
                           ("notifications", []), ("items", ["lost"]), ("items", ["found"]),
                           ("catalog", ["categories"]), ("catalog", ["locations"]),
                           ("catalog_new", ["categories"]), ("catalog_new", ["locations"])]:
            self.assertEqual(self.client.get(reverse(f"admin_panel:{name}", args=args)).status_code, 200, name)

    def test_approve_reject_remove_reports(self):
        item = self.make_lost()
        act = lambda a, **kw: self.client.post(reverse("admin_panel:item_action", args=["lost", item.pk]), {"action": a, **kw})
        act("approve")
        item.refresh_from_db(); self.assertEqual(item.approval_status, "approved")
        self.assertTrue(Notification.objects.filter(user=self.alice, kind="report_approved").exists())
        act("reject", note="Duplicate")
        item.refresh_from_db(); self.assertEqual(item.approval_status, "rejected")
        self.assertTrue(Notification.objects.filter(user=self.alice, kind="report_rejected").exists())
        act("remove")
        self.assertFalse(LostItem.objects.filter(pk=item.pk).exists())

    def test_category_crud_and_protected_delete(self):
        self.client.post(reverse("admin_panel:catalog_new", args=["categories"]), {"name": "Umbrellas", "icon": "bi-umbrella"})
        cat = Category = __import__("items.models", fromlist=["Category"]).Category.objects.get(name="Umbrellas")
        self.client.post(reverse("admin_panel:catalog_edit", args=["categories", cat.pk]), {"name": "Umbrellas & Rain", "icon": "bi-umbrella"})
        cat.refresh_from_db(); self.assertEqual(cat.name, "Umbrellas & Rain")
        self.make_lost(category=cat)
        self.client.post(reverse("admin_panel:catalog_delete", args=["categories", cat.pk]))
        self.assertTrue(type(cat).objects.filter(pk=cat.pk).exists())  # in use -> protected
        self.assertEqual(self.client.get(reverse("admin_panel:catalog", args=["bogus"])).status_code, 404)

    def test_toggle_student_and_announcement(self):
        self.client.post(reverse("admin_panel:student_toggle", args=[self.alice.pk]))
        self.alice.refresh_from_db(); self.assertFalse(self.alice.is_active)
        self.client.post(reverse("admin_panel:student_toggle", args=[self.alice.pk]))
        self.client.post(reverse("admin_panel:notifications"), {"title": "Lost & Found Day", "message": "Visit the office."})
        self.assertTrue(Notification.objects.filter(user=self.bob, kind="announcement").exists())
        self.assertFalse(Notification.objects.filter(user=self.admin, kind="announcement").exists())

    def test_admin_cannot_toggle_non_student(self):
        self.assertEqual(self.client.post(reverse("admin_panel:student_toggle", args=[self.admin.pk])).status_code, 404)

    def test_analytics_counts(self):
        self.make_lost(); self.make_lost(title="Other thing", approval_status="approved")
        resp = self.client.get(reverse("admin_panel:dashboard"))
        self.assertEqual(resp.context["s"]["lost"], 2)
        self.assertEqual(resp.context["s"]["students"], 2)
        self.assertEqual(sum(resp.context["charts"]["monthly"]["lost"]), 2)


class NotificationAndDashboardTests(Base):
    def test_notification_pages_and_counter(self):
        Notification.objects.create(user=self.alice, title="Hello", message="m", link="/items/matches/")
        Notification.objects.create(user=self.bob, title="Bob's", message="m")
        self.client.login(username="alice", password=PW)
        resp = self.client.get(reverse("notifications:list"))
        self.assertEqual(resp.context["unread_notifications"], 1)
        self.assertNotContains(resp, "Bob&#x27;s")
        note = Notification.objects.get(user=self.alice)
        r = self.client.post(reverse("notifications:read", args=[note.pk]))
        self.assertRedirects(r, "/items/matches/", fetch_redirect_response=False)
        note.refresh_from_db(); self.assertTrue(note.is_read)
        bobs = Notification.objects.get(user=self.bob)
        self.assertEqual(self.client.post(reverse("notifications:read", args=[bobs.pk])).status_code, 404)

    def test_mark_all_read(self):
        for i in range(3):
            Notification.objects.create(user=self.alice, title=f"n{i}")
        self.client.login(username="alice", password=PW)
        self.client.post(reverse("notifications:read_all"))
        self.assertEqual(self.alice.notifications.filter(is_read=False).count(), 0)

    def test_student_dashboard_and_role_redirect(self):
        self.make_lost(); self.make_found(user=self.alice, title="Other")
        self.client.login(username="alice", password=PW)
        resp = self.client.get(reverse("dashboard:student"))
        self.assertEqual((resp.context["total_lost"], resp.context["total_found"]), (1, 1))
        self.assertRedirects(self.client.get(reverse("dashboard:redirect")), reverse("dashboard:student"))
        self.client.login(username="boss", password=PW)
        self.assertRedirects(self.client.get(reverse("dashboard:redirect")), reverse("admin_panel:dashboard"))

    def test_public_and_student_pages_render(self):
        item = self.make_lost(approval_status="approved")
        for name in ("dashboard:home", "dashboard:about", "dashboard:how_it_works", "dashboard:contact", "accounts:login", "accounts:register"):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)
        self.assertEqual(self.client.get(item.get_absolute_url()).status_code, 200)
        self.client.login(username="alice", password=PW)
        for name in ("items:my_reports", "items:matches", "items:history", "claims:list", "notifications:list", "accounts:profile",
                     "dashboard:student"):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)
        self.assertEqual(self.client.get(reverse("items:create", args=["found"])).status_code, 200)
        self.assertEqual(self.client.get(item.get_absolute_url()).status_code, 200)

    def test_contact_form_sends_email(self):
        from django.core import mail
        self.client.post(reverse("dashboard:contact"), {"name": "A", "email": "a@x.com", "subject": "Hi", "message": "Hello"})
        self.assertEqual(len(mail.outbox), 1)

    def test_custom_404(self):
        self.assertContains(self.client.get("/nope/"), "Page not found", status_code=404)
