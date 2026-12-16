# CampusFind – Smart Campus Lost & Found Management Portal

A Django web application where students report lost and found items, get explainable match suggestions, submit ownership claims, and recover belongings through administrator-verified handovers.

**Stack:** Python, Django 5, HTML5/CSS3/JavaScript, Bootstrap 5 + Bootstrap Icons, Chart.js, Pillow, qrcode, MySQL (SQLite works for a quick start).

## Features
- Student registration, login, logout, profile; role-based access (Student / Administrator / Django superuser)
- Lost and found reports with validated photo upload; owner-only edit/delete; duplicate protection
- Public Lost / Found pages with search, category/location/date/status filters, sorting, pagination
- Smart matching (name, category, location, date, keywords) with a visible, explainable percentage
- Ownership claims (private details + optional evidence) with Pending / Under Review / Approved / Rejected
- Admin verification: review claims, add notes, approve/reject, record handover, full status history
- Notifications with unread counter, admin announcements
- QR code per report (public link only, no private data)
- Student dashboard and admin analytics with Chart.js
- Privacy: ID-card/document photos hidden from the public, evidence never publicly reachable, claims visible only to claimant and admins

## Setup on macOS (VS Code terminal)
Unzip the project, open the `campusfind` folder in VS Code, and open its terminal (Terminal > New Terminal):
```
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```
Then open http://127.0.0.1:8000 (stop the server with Ctrl+C; next time just run `source venv/bin/activate` and `python manage.py runserver`).
This quick start uses SQLite and needs nothing else. `python3` comes with macOS developer tools; if it is missing, install it from python.org or `brew install python`.

### Switch to MySQL (final project)
1. Install MySQL and the build tools with Homebrew: `brew install mysql pkg-config` then `brew services start mysql`
2. Install the Python driver: `pip install mysqlclient`
3. Create the database: `mysql -u root -e "CREATE DATABASE campusfind CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"`
   (if your root user has a password, add `-p`)
4. In `.env` set `DB_ENGINE=mysql` and fill in `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST=127.0.0.1`, `DB_PORT=3306`
5. Run `python manage.py migrate` and `python manage.py seed_demo` again.

If `pip install mysqlclient` fails with a "mysql_config not found" or "pkg-config" error, make sure step 1 finished, then reopen the terminal and retry.

## Demo logins
| Role | Username | Password |
|------|----------|----------|
| Administrator | `admin` | `Admin@12345` |
| Students | `ayesha`, `bilal`, `sara`, `hamza` | `Student@12345` |

These demo passwords are for local testing only. Create a real superuser with `python manage.py createsuperuser` (Django admin at `/django-admin/`).

## Deployment
See `DEPLOY.md` for pushing to GitHub and publishing on PythonAnywhere.

## Tests
```
python manage.py test
```
61 automated tests cover registration/login, role protection, report submission, image validation, search/filter/pagination, matching, claims, privacy, admin approval/rejection, handover, notifications, QR codes and page rendering.

## Project structure
```
config/         settings, root URLs
accounts/       User (role), StudentProfile, auth views, decorators
items/          Category, CampusLocation, LostItem, FoundItem, ItemMatch, StatusHistory,
                matching.py, qr.py, private file storage, seed_demo command
claims/         Claim, Handover, claim workflow services
notifications/  Notification model, pages, unread counter
dashboard/      public pages, student dashboard, admin panel views, chart data
templates/      base.html, app_base.html (sidebar layout), includes/, one folder per app
static/         css/main.css, js/main.js, js/charts.js, images/
media/          private uploads (item_images/, evidence/), never served directly
docs/ERD.md     ERD, model explanations, matching rules
```

## Security notes
CSRF on every form, hashed passwords + validators, `@login_required` / `admin_required`, logout via POST, uploads checked (extension, size, Pillow verification) and stored under random names, files served only through permission-checked views, secrets read from `.env`, secure cookies/SSL redirect when `DEBUG=False`.

## Known limitations
Email is printed to the terminal (console backend); real-time notifications (Django Channels) are not included; the pages load Bootstrap and Chart.js from a CDN, so an internet connection is needed for styling and charts.
