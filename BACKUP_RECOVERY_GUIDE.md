# Backup and recovery

## Before a cloud change

Obtain authorization and verify the target in the dashboard. Record the checkout commit, schema and migration inventory, database major version, owner and runtime grants, and the public API policy. During a maintenance window, pause application writes and photo cleanup so database rows and private objects can be reconciled. Capture authorized baselines for tenant row counts, bill balances, payment and reversal counts and totals, allocation totals, and orphan counts. Keep baselines and backups encrypted and access-controlled.

Configure a local libpq service entry with the approved session-pooler or direct endpoint, `sslmode=verify-full`, and the downloaded CA path. Use a private password file or prompt for password entry. Run a PostgreSQL client at least as recent as the server major version. Never pass a credential-bearing URI in shell arguments.

```sh
PGSERVICE=tuitionpro_backup pg_dump --format=custom --schema=public --file="$BACKUP_FILE"
pg_restore --list "$BACKUP_FILE"
```

Run from a protected path, encrypt the archive and preserve its SHA-256 checksum, timestamp and access list. Review the archive and retain separate permission and configuration records. This logical dump covers the Django public schema. Preserve Supabase project shell configuration separately. Archive private Storage objects and their names, MIME types, sizes and checksums in a separate encrypted object bundle. Include both photos and centre-logo prefixes. Supabase database dumps do not contain object bytes. [Supabase object backup options](https://supabase.com/docs/guides/storage/management/download-objects)

## Restore to an isolated target

Confirm the destination is a new, empty, isolated PostgreSQL database. Review the archive and verify the checksum. Use the schema owner and a dedicated libpq service name. Keep application traffic disabled throughout.

```sh
PGSERVICE=tuitionpro_recovery pg_restore --dbname=service=tuitionpro_recovery \
  --exit-on-error --single-transaction --no-owner --no-privileges "$BACKUP_FILE"
```

Restore objects separately to a private bucket in the recovery environment using their original keys. Reapply approved privileges. Compare migration history and schema, including index validity, constraints and tenant foreign keys. Reconcile bills, allocations, reversals and outstanding balances against the baseline. Verify authorized user and tenant access, denied cross-centre access, photo reads and denied anonymous media access using synthetic accounts. Keep the active database intact and seek approval before any cutover. Roll back the application to a compatible image when possible. Preserve the current data, transaction timeline and failed release logs for reconciliation.

## Local recovery drill

Apply migrations in an isolated loopback PostgreSQL cluster, and load synthetic data with `backend/tests/seed_recovery.py` using `config.test_settings`. Dump to custom format, restore to a fresh isolated database, and run `backend/tests/verify_recovery.sql`. Phase 8 exercised this drill on PostgreSQL 17.12 and verified tenant, guardian, billing, allocation, attendance and notification relationships. Run a corresponding approved object restore drill before launch. Review retention dates and run periodic restore drills. Keep database archives, test records and private environment files outside Git and container images.
