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

## V2 Windows backup rehearsal

Run `python deploy/backup_v2_windows.py <PostgreSQL-bin-directory>` from the authorized workstation with the private V2 configuration. The helper uses a direct TLS connection and a read-only repeatable-read snapshot shared by the baseline and `pg_dump`. It checks the Storage inventory and stops if objects need a separate encrypted export. The rehearsal found no objects in V2. If objects are added later, archive the private object bytes and manifest separately before considering a recovery point complete.

The helper stores the custom archive encrypted with Windows DPAPI CurrentUser in an ACL-restricted directory under `.local/v2-backups/`. It writes a ciphertext checksum, decrypts the archive in memory, restores it into a fresh ACL-restricted PostgreSQL instance bound only to loopback, compares all table counts, migration identities, constraint and index counts, and exact billing, payment, reversal and allocation aggregates, then shuts down and removes its temporary cluster. It skips creating the built-in public schema during restore. Application objects and data remain in the archive.

The verified DPAPI archive supports recovery under this Windows profile. Before public deployment create an independently recoverable, encrypted copy with an approved recovery key stored separately, and verify that copy on a second authorized machine. Retain the verified checksum separately from the backup.

Run `python deploy/portable_v2_backup.py <verified-archive> --gpg <gpg-executable> --pg-restore <pg_restore-executable>` to convert the verified DPAPI archive to AES-256 OpenPGP. The helper reopens the result and verifies the exact PostgreSQL archive bytes and restore catalog. It generates a random recovery passphrase and stores it separately in an ACL-restricted, user-bound DPAPI file. With `--prompt`, it uses a passphrase entered through a hidden prompt. Use that mode with a high-entropy passphrase held in an independent recovery vault before relying on off-machine recovery. Test a second-machine restore using the separate key and the ciphertext checksum. Keep any decrypted data within the protected recovery environment.
