# Store Transfer Capacity Tool

[![Tests](https://github.com/MishaGeg/store-transfer-capacity-tool/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/MishaGeg/store-transfer-capacity-tool/actions/workflows/tests.yml)

How many more pairs of shoes can a store receive? Each store has a limited capacity, and recent inbound plans already reserve some of it. This Flask application combines stock from Excel with those plans and shows the remaining capacity as a supply chain specialist plans a transfer. Store managers can sign in to see what is coming. The CRM records the actual stock movement.

![Transfer planner with a saved transfer of 5 pairs from West Store to East Store, 180 spaces left in East Store overall and 85 for the selected brand](docs/transfer-planner.png)

The **5** in the West Store row is the saved plan. The green badges above the East Store column show the space left at the destination: **180** pairs in the whole store (`ჯამური`) and **85** for the selected brand (`ბრენდი`). Location labels are fictional. [Watch the 9-second demo](docs/transfer-planner-demo.gif)

**Stack:** Python · Flask · PostgreSQL · SQLAlchemy · Alembic · Redis · Gunicorn · Caddy · Docker Compose · React (planner grid) · pytest · GitHub Actions · AWS (EC2, S3, CloudFormation)

## Features

- **Live free space** per destination: capacity minus current footwear stock minus inbound plans from the last three days, shown for the whole store and for the selected brand group. [How it works](docs/how-it-works.md#available-space)
- **Excel stock import** that replaces the stored stock, with per-row validation and skipped-row reasons.
- **Replenishment files:** the planner reads warehouse replenishment workbooks in the browser and fills in draft quantities to review before saving.
- **Three roles:** supply chain specialists plan and manage, and can be limited to their own brands; an admin can also set store total capacities; store managers view incoming plans read-only.
- **Secure by default:** session login with CSRF tokens, per-IP login rate limiting in Redis, one-hour idle timeout, and a restricted database role for the app.
- **Operated in production** on EC2 behind HTTPS, with nightly S3 backups, a five-minute readiness check, and a [runbook](docs/runbook.md) for alerts.

## Architecture

```text
Browser ──HTTPS──▶ Caddy ──▶ Gunicorn ──▶ Flask ──▶ PostgreSQL
                                            └─────▶ Redis (login rate limits)
```

Flask renders Jinja pages and serves the React planner's API. The web app connects with a restricted database role; a separate on-demand migration service uses the owner role to change the schema. [compose.yaml](compose.yaml)

## Quick start

Follow the [local setup guide](docs/setup.md) with a fresh, disposable database, then try the [sample workbook](samples/stock_sample.xlsx) (six synthetic rows; importing it replaces all stored stock):

1. **Import.** Sign in as a supply chain user and upload the workbook on the import page. Expect **6 accepted rows**.
2. **Set capacity.** Find the retail store with **10** pairs of adult ECCO footwear (column E). On the capacities page, set its `ECCO ADULTS` capacity to **100**. Select **ECCO ADULTS** on the planner: the destination's brand badge (`ბრენდი`) shows **90** free. The store total badge (`ჯამური`) shows `-` until an admin sets the store's total capacity.
3. **Plan a transfer.** Enter **5** where the row of the store with **40** pairs meets that destination column and submit. The plan is saved and the brand's free space drops to **85**.
4. **View the plan.** Sign in as a store manager and open `/public-transfers`. The plan shows the same source, destination and quantity.

## Testing and CI

290 pytest tests run against PostgreSQL. On every pull request and push to `main`, [GitHub Actions](.github/workflows/tests.yml) lints with Ruff, upgrades an empty database to the latest migration, and runs the suite; a separate job builds the production Docker image and checks that the app imports inside it. Production releases are started manually. A sample integration test covers the import, the drop from 90 to 85 free spaces, and the manager's view. [Testing guide](docs/testing.md)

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
