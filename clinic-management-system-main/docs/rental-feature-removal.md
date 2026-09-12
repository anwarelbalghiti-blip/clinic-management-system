# Rental feature removal

The office rental feature has been removed from the application. Its page,
navigation, dashboard statistics, APIs, Django app/admin registration, and
chatbot tools and suggestions are no longer available. Cached menu entries are
filtered against the remaining sidebar destinations. Old frontend URLs fall
back to the dashboard; the removed backend endpoints return 404.

## Database impact

No database migration was created or applied. No tables, columns, records,
content types, permissions, or migration-history entries were removed.

These existing tables remain stored but are no longer used by the application:

- `location_bureaux_bureau`
- `location_bureaux_locationbureau`
- `location_bureaux_paiementlocation`

The retained foreign keys are contract `bureau_id` to the office table,
contract `medecin_id` to `medecins_medecin`, and payment `contrat_id` to the
contract table. There are no incoming foreign keys from other features to
these rental tables. Existing database constraints remain intact.

No remaining app or migration depends on the removed app. Its source models and
migration files were removed; fresh installations therefore do not create rental
tables. Do not unapply old migrations or remove stale content types as part of
deploying this change. Dropping legacy tables is not required.

## Files modified

- `accounts/views.py`
- `accounts/tests.py`
- `clinique/settings.py`
- `clinique/urls.py`
- `chatbot/services.py`
- `chatbot/tools.py`
- `chatbot/prompts.py`
- `frontend/src/App.jsx`
- `frontend/src/api/client.js`
- `frontend/src/data/roles.js`
- `frontend/src/components/Sidebar.jsx`
- `frontend/src/pages/Dashboard.jsx`
- `frontend/src/pages/Assistant.jsx`
- `frontend/src/styles/global.css`

## Files added

- `frontend/src/utils/featureRemoval.test.js`
- `docs/rental-feature-removal.md`

## Files deleted

- `frontend/src/pages/LocationBureaux.jsx`
- `location_bureaux/__init__.py`
- `location_bureaux/apps.py`
- `location_bureaux/models.py`
- `location_bureaux/views.py`
- `location_bureaux/urls.py`
- `location_bureaux/serializers.py`
- `location_bureaux/services.py`
- `location_bureaux/admin.py`
- `location_bureaux/migrations/__init__.py`
- `location_bureaux/migrations/0001_initial.py`
- `location_bureaux/migrations/0002_remove_locationbureau_unique_contrat_actif_par_bureau_and_more.py`

## Validation

- `python manage.py check`: no issues.
- `python manage.py makemigrations --check --dry-run`: no changes detected.
- `python manage.py test --noinput`: all 98 tests passed in an isolated test database.
- Frontend Node tests: all 5 tests passed, including archive tests.
- `npm run build`: passed.
- Before/after row fingerprints matched for all 22 development database tables.

Backend tests cover login for all three roles, retained clinical endpoints,
removed rental endpoints, chatbot tools, appointments, consultations, and archive
behavior. No changes were made to patient, doctor, room, consultation, appointment,
or shared authentication models. This change does not alter archive rules.

Restart the backend and refresh the frontend after deploying. No database
cleanup, reset, or migration is needed for this removal.
