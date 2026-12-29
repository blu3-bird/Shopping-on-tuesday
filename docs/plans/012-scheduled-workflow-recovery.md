# Recover the scheduled workflows on `main`

## Findings from December 27, 2026

| Check on `8472bb8` | Observed result |
| --- | --- |
| [Tests](https://github.com/blu3-bird/Shopping-on-tuesday/actions/runs/51819243805) | The PostgreSQL pytest job passed. |
| [Send queued order emails](https://github.com/blu3-bird/Shopping-on-tuesday/actions/runs/52087965263) | PostgreSQL reported that `email_outbox` does not exist. |
| [Release stale orders](https://github.com/blu3-bird/Shopping-on-tuesday/actions/runs/52066514457) | PostgreSQL reported that `order.payment_method` does not exist. |
| [Uptime ping](https://github.com/blu3-bird/Shopping-on-tuesday/actions/runs/52077556106) | Both requests returned HTTP 503. A direct request reproduced the 503 and Render reported `x-render-routing: suspend-by-user`. |

[Migration `h5c6d7e8f9a0`](../../migrations/versions/h5c6d7e8f9a0_business_logic_repairs.py) creates both missing objects. The workflow logs establish that the schema reached by the jobs is missing those objects. Render's deployed revision, migration history, and database target still need to be checked. The [pytest fixture](../../tests/conftest.py) creates tables from the models, so the green test run does not cover upgrades from an older schema.

On disposable local PostgreSQL 16, the migration reached `h5c6d7e8f9a0` and both Flask commands completed with no rows to process. The email command required an SMTP host setting, so its empty-queue check used a loopback address. The 24 focused order and email tests passed with UTF-8 after the initial SQL_ASCII database caused encoding failures.

## Recovery plan

1. **Confirm the production database target and schema.** Compare the Neon project, branch, database, and schema configured in Render with the target of GitHub Actions' `DATABASE_URL`, keeping connection strings out of logs. Check `alembic_version` and the presence of both missing objects. Inspect the last Render deploy and its build log for `db upgrade`, which is part of the [Render build command](../../render.yaml).
2. **Apply the migration where the jobs actually connect.** Verify a restorable Neon backup before the upgrade. Rehearse the upgrade on a disposable database from the observed revision, including the migration's cart-line merge and order-item backfill. If the production target is behind and correct, run the normal `flask --app run.py db upgrade` once through the approved deployment or maintenance path. Confirm the applied revision and both schema objects afterward. If the revision is already at `h5c6d7e8f9a0` but either object is missing, investigate the target schema and migration history before changing anything.
3. **Handle Render suspension according to the store's intended status.** If the store should be live, have the owner resume Render, confirm the intended `main` revision is deployed, and verify HTTP 200 on the homepage. If the suspension is intentional, pause the uptime workflow for the maintenance window and record when to re-enable it.
4. **Verify the scheduled jobs after recovery.** Use a fresh run from the intended `main` revision or observe the next scheduled run. Check the final CLI output for both database jobs. On a safe test order, confirm an eligible unpaid prepaid order releases its stock once and a queued message is delivered once via the configured SMTP service. Check the next uptime ping for HTTP 200 if the site is active.
5. **Cover the upgrade path in CI.** Add a check to the [Tests workflow](../../.github/workflows/tests.yml) that uses a dedicated PostgreSQL database, upgrades from the previous Alembic revision, and runs both Flask commands against the migrated schema. Use a loopback SMTP setting for an empty outbox or a local SMTP sink for queued test messages. This exercises the same migration entry point used by Render before future changes reach `main`.

## Results on December 29, 2026

- Production Neon was backed up and upgraded to `h5c6d7e8f9a0`. `email_outbox` and `order.payment_method` are both present in `public`.
- `Release stale orders` and `Send queued order emails` passed on `main`. The email relay accepted the SMTP credentials; actual delivery is still unverified because the outbox was empty.
- Render suspended the free web service on December 25 for `Monthly Quota Exceeded`. The homepage still returns HTTP 503, so the uptime ping fails until the monthly quota resets on January 1, 2027 or the workspace adds billing.
- The CI upgrade check was added to the Tests workflow and run locally on disposable PostgreSQL 16.
