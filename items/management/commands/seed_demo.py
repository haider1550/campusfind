"""Creates realistic sample data:  python manage.py seed_demo"""
import datetime
import io

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.utils import timezone
from PIL import Image, ImageDraw

from accounts.models import User
from claims import services as claim_services
from claims.models import Claim
from items import services
from items.models import CampusLocation, Category, FoundItem, LostItem

CATEGORIES = [
    ("ID Card", "bi-person-vcard", True), ("Documents", "bi-file-earmark-text", True),
    ("Electronics", "bi-phone", False), ("Wallets & Bags", "bi-bag", False), ("Keys", "bi-key", False),
    ("Books & Stationery", "bi-book", False), ("Accessories", "bi-watch", False),
    ("Bottles & Lunch Boxes", "bi-cup-straw", False), ("Clothing", "bi-handbag", False),
    ("Sports Equipment", "bi-trophy", False), ("Other", "bi-box-seam", False),
]
LOCATIONS = [
    ("Main Library", "Academic Block"), ("Computer Lab", "Academic Block"), ("Classroom Block A", "Academic Block"),
    ("Cafeteria", "Student Center"), ("Prayer Hall", "Student Center"), ("Admin Block", "Administration"),
    ("Sports Ground", "Sports Complex"), ("Parking Area", "Entrance"), ("Auditorium", "Student Center"),
]
PASSWORD_ADMIN = "Admin@12345"
PASSWORD_STUDENT = "Student@12345"


def placeholder(text, color):
    img = Image.new("RGB", (640, 420), color)
    draw = ImageDraw.Draw(img)
    draw.rectangle([20, 20, 620, 400], outline="white", width=4)
    draw.text((50, 190), text, fill="white")
    buf = io.BytesIO()
    img.save(buf, "JPEG")
    return ContentFile(buf.getvalue(), name="sample.jpg")


class Command(BaseCommand):
    help = "Create demo categories, locations, users, reports and claims."

    def add_arguments(self, parser):
        parser.add_argument("--admin-password", default=PASSWORD_ADMIN, help="Password for the demo 'admin' user")
        parser.add_argument("--student-password", default=PASSWORD_STUDENT, help="Password for the demo students")

    def handle(self, *args, **opts):
        PASSWORD_ADMIN, PASSWORD_STUDENT = opts["admin_password"], opts["student_password"]
        cats = {n: Category.objects.get_or_create(name=n, defaults={"icon": i, "is_sensitive": s})[0] for n, i, s in CATEGORIES}
        locs = {n: CampusLocation.objects.get_or_create(name=n, defaults={"area": a})[0] for n, a in LOCATIONS}

        admin, created = User.objects.get_or_create(username="admin", defaults={
            "email": "admin@campusfind.local", "first_name": "Campus", "last_name": "Admin",
            "role": User.Role.ADMIN, "is_staff": True})
        if created:
            admin.set_password(PASSWORD_ADMIN)
            admin.save()

        def student(username, first, last, sid, dept):
            u, made = User.objects.get_or_create(username=username, defaults={
                "email": f"{username}@campusfind.local", "first_name": first, "last_name": last})
            if made:
                u.set_password(PASSWORD_STUDENT)
                u.save()
                u.profile.student_id, u.profile.department = sid, dept
                u.profile.save()
            return u

        ayesha = student("ayesha", "Ayesha", "Khan", "BSE-21-001", "Software Engineering")
        bilal = student("bilal", "Bilal", "Ahmed", "BSE-21-002", "Software Engineering")
        sara = student("sara", "Sara", "Malik", "BBA-22-014", "Business Administration")
        hamza = student("hamza", "Hamza", "Raza", "BCS-20-031", "Computer Science")

        if LostItem.objects.exists():
            self.stdout.write(self.style.WARNING("Sample reports already exist; skipping report creation."))
            return

        today = timezone.localdate()
        day = lambda n: today - datetime.timedelta(days=n)

        def lost(user, title, cat, loc, desc, secret, ago, color):
            item = LostItem(reporter=user, title=title, category=cats[cat], location=locs[loc], description=desc,
                            identifying_details=secret, lost_date=day(ago))
            item.image.save("x.jpg", placeholder(title, color), save=False)
            item.save()
            services.log_status("lost", item, "", "pending", user, "Report submitted")
            return item

        def found(user, title, cat, loc, desc, secret, ago, color, kept="With me"):
            item = FoundItem(reporter=user, title=title, category=cats[cat], location=locs[loc], description=desc,
                             identifying_details=secret, found_date=day(ago), currently_kept_at=kept)
            item.image.save("x.jpg", placeholder(title, color), save=False)
            item.save()
            services.log_status("found", item, "", "pending", user, "Report submitted")
            return item

        l_id = lost(ayesha, "University ID Card", "ID Card", "Main Library", "Blue university ID card with a red lanyard.", "Roll number ends with 001; photo has glasses.", 6, "#13315c")
        l_watch = lost(ayesha, "Black Casio Watch", "Accessories", "Cafeteria", "Black digital Casio wristwatch with a rubber strap.", "Small scratch on the glass, strap has an extra hole.", 4, "#2c3e50")
        l_phone = lost(sara, "Samsung Galaxy Phone", "Electronics", "Computer Lab", "Black Samsung Galaxy phone in a clear case.", "Lock screen is a mountain photo; sticker inside the case.", 9, "#1b4f72")
        l_bottle = lost(hamza, "Blue Water Bottle", "Bottles & Lunch Boxes", "Sports Ground", "Blue steel water bottle with a dent near the bottom.", "", 3, "#2874a6")
        l_pending = lost(ayesha, "Red Notebook", "Books & Stationery", "Classroom Block A", "Red hard-cover notebook with lecture notes.", "Name written on page 1.", 1, "#922b21")

        f_id = found(bilal, "Student ID Card", "ID Card", "Main Library", "University ID card with a red lanyard found on a reading table.", "Roll number BSE-21-001, student wears glasses in the photo.", 5, "#13315c", "Library help desk")
        f_watch = found(bilal, "Casio Wrist Watch Black", "Accessories", "Cafeteria", "Black Casio digital watch left on a cafeteria table.", "Scratch on the glass.", 3, "#2c3e50")
        f_bottle = found(sara, "Blue Steel Water Bottle", "Bottles & Lunch Boxes", "Sports Ground", "Blue steel bottle with a dent, found near the cricket nets.", "", 2, "#2874a6", "Sports office")
        f_phone = found(hamza, "Black Samsung Phone", "Electronics", "Computer Lab", "Black Samsung phone with transparent case found under a desk.", "Mountain wallpaper on lock screen.", 8, "#1b4f72", "Computer lab desk")
        f_keys = found(bilal, "Set of Keys with Blue Keychain", "Keys", "Parking Area", "Three keys on a blue keychain.", "Honda key fob.", 2, "#7d6608")

        # Everything except the red notebook is approved by the administrator (this also runs smart matching).
        for item in (l_id, l_watch, l_phone, l_bottle, f_id, f_watch, f_bottle, f_phone, f_keys):
            services.approve_report(item, admin, "Verified by administrator")

        # Claim 1: completed recovery (Sara gets her phone back)
        c1 = Claim.objects.create(found_item=f_phone, claimant=sara, lost_item=l_phone,
                                  explanation="This is my phone, I lost it in the computer lab last week.",
                                  private_details="Lock screen is a mountain photo and there is a sticker inside the case.")
        claim_services.submit_claim(c1)
        claim_services.start_review(c1, admin)
        claim_services.approve_claim(c1, admin, "Private details match the finder's record.")
        claim_services.record_handover(c1, admin, "Sara Malik", "BBA-22-014", "ID card checked at admin office.")

        # Claim 2: pending (Ayesha claims the watch)
        c2 = Claim.objects.create(found_item=f_watch, claimant=ayesha, lost_item=l_watch,
                                  explanation="This is my Casio watch, lost on Friday in the cafeteria.",
                                  private_details="The glass has a small scratch and the strap has an extra hole I made.")
        claim_services.submit_claim(c2)

        # Claim 3: under review (Hamza claims the bottle that Sara found)
        c3 = Claim.objects.create(found_item=f_bottle, claimant=hamza, lost_item=l_bottle,
                                  explanation="Dented blue steel bottle, I lost it near the sports ground.",
                                  private_details="Dent near the bottom and my initials HR scratched under the lid.")
        claim_services.submit_claim(c3)
        claim_services.start_review(c3, admin)

        self.stdout.write(self.style.SUCCESS("Demo data created."))
        self.stdout.write(f"  Admin:    admin / {PASSWORD_ADMIN}")
        self.stdout.write(f"  Students: ayesha, bilal, sara, hamza / {PASSWORD_STUDENT}")
