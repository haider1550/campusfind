# Put CampusFind on GitHub and online (macOS)

## Part A. Push to GitHub
In the VS Code terminal, inside the `campusfind` folder (the `(venv)` prefix is fine):

```
git init -b main
git add .
git status
```
Check the list: `.env`, `db.sqlite3` and `venv/` must **not** appear (they are ignored on purpose). Then:

```
git commit -m "CampusFind: smart campus lost and found portal"
```
If Git asks who you are, run this once and repeat the commit:
```
git config --global user.name "Your Name"
git config --global user.email "you@example.com"
```

**Easiest way to create the repository (GitHub CLI):**
```
brew install gh
gh auth login
gh repo create campusfind --public --source=. --push
```
Follow the prompts in the browser. The last command creates the repository and uploads your code.

**Without the CLI:** create an empty repository named `campusfind` on github.com (no README), then:
```
git remote add origin https://github.com/YOUR-USERNAME/campusfind.git
git push -u origin main
```
GitHub asks for a Personal Access Token instead of a password (github.com > Settings > Developer settings > Personal access tokens).

Add your teammates under the repository's Settings > Collaborators. Your repository link is `https://github.com/YOUR-USERNAME/campusfind`.

## Part B. Make it live on PythonAnywhere (free, SQLite)
New free PythonAnywhere accounts have no MySQL and the free web app must be renewed every month, so the live site uses SQLite. Your local project can keep using MySQL.

1. Sign up for a free "Beginner" account at pythonanywhere.com. Your username becomes your address: `https://USERNAME.pythonanywhere.com`.
2. Open **Consoles > Bash** and run (use your own GitHub link; the repository must be public, or use a token):
```
git clone https://github.com/YOUR-USERNAME/campusfind.git
cd campusfind
mkvirtualenv campusfind-venv --python=/usr/bin/python3.12
pip install -r requirements.txt
```
If `python3.12` is not found, try `python3.11` or `python3.10`. Remember which one you used.
3. Create the settings file: `nano .env` and type this (replace the capitalised parts). Generate the key with `python -c "import secrets;print(secrets.token_urlsafe(50))"`:
```
DEBUG=False
SECRET_KEY=PASTE-A-LONG-RANDOM-KEY
ALLOWED_HOSTS=USERNAME.pythonanywhere.com
CSRF_TRUSTED_ORIGINS=https://USERNAME.pythonanywhere.com
DB_ENGINE=sqlite
```
Save with Ctrl+O, Enter, Ctrl+X.
4. Create the database, demo data and static files. **Choose your own strong passwords** (the default demo passwords are public in the README):
```
python manage.py migrate
python manage.py seed_demo --admin-password 'YOUR-ADMIN-PASSWORD' --student-password 'YOUR-STUDENT-PASSWORD'
python manage.py collectstatic --noinput
```
5. Open the **Web** tab > **Add a new web app** > **Manual configuration** > the same Python version as above. Then set:
   - **Source code:** `/home/USERNAME/campusfind`
   - **Virtualenv:** `/home/USERNAME/.virtualenvs/campusfind-venv`
   - **Static files:** URL `/static/` and directory `/home/USERNAME/campusfind/staticfiles`
   - **WSGI configuration file** (click the link, delete everything, paste):
```python
import os
import sys

path = "/home/USERNAME/campusfind"
if path not in sys.path:
    sys.path.insert(0, path)
os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings"

from django.core.wsgi import get_wsgi_application
application = get_wsgi_application()
```
6. Press the green **Reload** button and open `https://USERNAME.pythonanywhere.com`.

**Free-account notes:** on the Web tab press "Run until 1 month from today" every month (also right before your presentation). Uploaded photos are saved in the app's `media/` folder on PythonAnywhere and are lost only if you delete them.

**Updating the live site after code changes:** push to GitHub, then in a PythonAnywhere Bash console run `cd campusfind && git pull && python manage.py migrate && python manage.py collectstatic --noinput`, then press Reload.
