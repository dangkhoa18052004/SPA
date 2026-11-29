
set -o errexit

pip install -r requirements.txt

npm --prefix frontend ci --no-fund
npm --prefix frontend run build

python scripts/upgrade_database.py

if [ -n "${ADMIN_INITIAL_PASSWORD:-}" ]; then
    python create_admin.py
fi
