# StayWise Backend

Django REST Framework backend for **StayWise**, a revenue-intelligence platform for independent hotels. It models the operational data a pricing/forecasting system needs — hotels, room types, and bookings — alongside the ML lifecycle around it: predictions, model performance, drift alerts, features, and A/B tests.

## What it does

- **Hotel management** — each manager owns one hotel; occupancy and daily revenue stats are computed from bookings.
- **Room types & bookings** — room inventory with base prices; bookings with guest type (leisure / business / group) and confirmed/cancelled status.
- **Prediction records** — stored demand/price predictions linked to hotels and bookings.
- **Model monitoring** — model performance metrics and drift alerts, so a forecasting model can be watched after deployment, not just trained.
- **Experimentation** — A/B tests and assignments for comparing pricing strategies.
- **Feature registry** — feature definitions used by the prediction pipeline.

All endpoints require authentication, and hotel data is scoped to the owning manager.

## Tech stack

- Python · Django · Django REST Framework
- SQLite for local development (PostgreSQL-ready via Django settings)

## API overview

Routes are registered with a DRF router under `api/`:

| Resource | Endpoint |
|---|---|
| Hotels | `GET/POST /api/hotels/` · `GET /api/hotels/{id}/stats/` |
| Room types | `GET/POST /api/room-types/?hotel_id={id}` |
| Bookings | `GET/POST /api/bookings/` |
| Predictions | `GET/POST /api/predictions/` |
| Model performance | `GET/POST /api/model-performance/` |
| Drift alerts | `GET/POST /api/drift-alerts/` |
| A/B tests | `GET/POST /api/ab-tests/` |
| Features | `GET/POST /api/features/` |

## Running locally

```bash
python -m venv .venv && source .venv/bin/activate
pip install django djangorestframework
python manage.py migrate
python manage.py runserver
```

## Project structure

```text
hotels/        Core domain: models, serializers, viewsets, routes
predictions/   Prediction app (scaffold)
monitoring/    Monitoring app (scaffold)
ml/            ML package placeholder
```

## Roadmap

- [ ] Demand-forecasting model (baseline → gradient boosting) served behind the predictions API
- [ ] `requirements.txt` and environment-based settings
- [ ] Remove the committed `db.sqlite3` and `__pycache__` from version control
- [ ] Tests for occupancy/revenue calculations and permission scoping
- [ ] Docker Compose with PostgreSQL

## Related

- [StayWise](https://github.com/Mubeen16/staywise) — product concept and ML roadmap
