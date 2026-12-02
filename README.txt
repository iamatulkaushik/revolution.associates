Capp upgrade - COMPLETE change set against your main (commit 89b62ff). Copy over the repo root.
Contains every new and changed file of AI-1 Foundation, AI-3 Entry & Downloads, owner answers,
error-page wiring fix, plus docs/capp_upgrade/*. Supersedes ALL earlier zips (earlier ones were incomplete:
they lacked the Capp/direct stub package).
Migrations are gitignored: git add -f Aapp/migrations/0002_*.py Sapp/migrations/0002_*.py Sapp/migrations/0003_*.py Capp/migrations/0002_*.py Capp/migrations/0003_*.py
Then: pip install -r requirements.txt ; python manage.py migrate ; bash scripts/capp_gate.sh
