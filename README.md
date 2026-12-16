# Store Transfer Capacity Visibility Tool

[![Tests](https://github.com/MishaGeg/store-transfer-capacity-tool/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/MishaGeg/store-transfer-capacity-tool/actions/workflows/tests.yml)

How many more pairs of shoes can a store receive? Each brand group has its own floor space, and recent inbound plans already reserve some of it. This Flask application combines stock from Excel with those plans and shows the remaining capacity as a supply chain specialist plans a transfer. Store managers can sign in to see what is coming. The CRM records the actual stock movement.

![Transfer planner with a saved transfer of 5 pairs from West Store to East Store and 85 spaces remaining at East Store](docs/transfer-planner.png)

The **5** in the West Store row is the saved plan. The green **85** above the East Store column is the space left at the destination. Location labels are fictional. [Watch the 9-second demo](docs/transfer-planner-demo.gif)

**Stack:** Python · Flask · PostgreSQL · SQLAlchemy · Alembic · Redis · Gunicorn · Caddy · Docker Compose · React (planner grid) · pytest · GitHub Actions · AWS (EC2, S3, CloudFormation)

## Features

- **Live free space** per destination: brand group capacity minus the group's current footwear stock minus its inbound plans from the last five days. [How it works](docs/how-it-works.md#available-space)
- **Excel stock import** with per-row validation and skipped-row reasons.
- **Three roles:** supply chain specialists plan and manage; an admin can also set store total capacities; store managers view incoming plans read-only.
- **Secure by default:** session login with CSRF tokens, per-IP login rate limiting in Redis, one-hour idle timeout, and a restricted database role for the app.
- **Operated in production** on EC2 behind HTTPS, with nightly S3 backups, a five-minute readiness check, and a [runbook](docs/runbook.md) for alerts.

## Architecture

```text
Browser ──HTTPS──▶ Caddy ──▶ Gunicorn ──▶ Flask ──▶ PostgreSQL
                                            └─────▶ Redis (login rate limits)
```

Flask renders Jinja pages and serves the React planner's API. The web app connects with a restricted database role; a separate on-demand migration service uses the owner role to change the schema. [compose.yaml](compose.yaml)

## Quick start

Follow the [local setup guide](docs/setup.md) with a fresh, disposable database, then try the [sample workbook](samples/stock_sample.xlsx) (six synthetic rows; importing it overwrites matching quantities):

1. **Import.** Sign in as a supply chain user and upload the workbook on the import page. Expect **6 accepted rows**.
2. **Set capacity.** Find the retail store with **10** pairs of adult ECCO footwear (column E). On the capacities page, set its `ECCO / Adults` capacity to **100**. Select **Adults** and **ECCO** on the planner: the destination shows **90** free.
3. **Plan a transfer.** Enter **5** where the row of the store with **40** pairs meets that destination column and submit. The cell locks and free space drops to **85**.
4. **View the plan.** Sign in as a store manager and open `/public-transfers`. The plan shows the same source, destination and quantity.

## Testing

243 pytest tests run against PostgreSQL. GitHub Actions lints with Ruff, upgrades an empty database to the latest migration, and runs the suite on every push. A sample integration test covers the import, the drop from 90 to 85 free spaces, and the manager's view. [Testing guide](docs/testing.md)

## Documentation

| Guide | Contents |
| --- | --- |
| [Local setup](docs/setup.md) | Running the stack with Docker Compose |
| [How it works](docs/how-it-works.md) | Pages, capacity rules, Excel import, design decisions, limitations |
| [API reference](docs/api.md) | Authentication, CSRF, endpoints, transfer submission |
| [Testing](docs/testing.md) | Running the test suite |
| [Backup and restore](docs/backup-and-restore.md) | Manual database backup and recovery drill |
| [Runbook](docs/runbook.md) | What to check when a production alert fires |

<details>
<summary>Project structure</summary>

| Component | Responsibility |
| --- | --- |
| `app.py` | Configuration, extensions, blueprint registration, and shared error handlers |
| `models.py` | Database models and constraints |
| `catalog.py` | Brand groups for capacities and transfers |
| `transfers.py` | Transfer APIs, grid options, and available-space calculation |
| `capacities.py` | Capacity listing and updates |
| `stock_snapshot.py` | Excel loading, validation, aggregation, and stock persistence |
| `stores.py` / `user.py` | Store listing, session authentication, and account CLI commands |
| `permissions.py` | Supply-chain route permission checks |
| `seed.py` | Location seeding |
| `templates/` | Jinja pages with inline styles and JavaScript |
| `migrations/` | Alembic database schema history |
| `infra/` | Production Caddy and Compose config, backup and health-check scripts, systemd units, S3 CloudFormation template |
| `tests/` | pytest tests and database fixtures |

</details>
