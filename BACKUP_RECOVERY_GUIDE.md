# Backup and recovery planning

Use an approved administrative backup login with read access to application schemas. Supply connection credentials using an access-controlled PostgreSQL password file and verified TLS. Export a custom-format pg_dump to encrypted access-controlled storage. Keep secrets separately in an approved secret store. Record the dump checksum and verify the archive contents with pg_restore --list.

Restore to a newly created isolated PostgreSQL database using pg_restore --exit-on-error --no-owner. Reapply runtime grants, compare row counts and check tenant boundaries with synthetic or authorized verification. Never overwrite active production without explicit authorization.

Back up private Storage separately, preserve object IDs and metadata, then check representative restored objects via authorized access. Recover source from an approved Git repository and rebuild from the checkpoint. Backup automation, production retention and restoration drills are scheduled for Phase 8.

## Local recovery drill

Use a throwaway loopback PostgreSQL cluster with the source database named tuitionpro_test. Set the test connection privately, apply migrations and seed synthetic recovery data with config.test_settings. Supply PostgreSQL authentication through a private password file or the local test environment.

```powershell
pg_dump -Fc -h 127.0.0.1 -p 55431 -U postgres -f .local/recovery.dump tuitionpro_test
createdb -h 127.0.0.1 -p 55431 -U postgres tuitionpro_recovery
pg_restore --exit-on-error --no-owner --no-privileges -h 127.0.0.1 -p 55431 -U postgres -d tuitionpro_recovery .local/recovery.dump
psql -X -h 127.0.0.1 -p 55431 -U postgres -d tuitionpro_recovery -v ON_ERROR_STOP=1 -f backend/tests/verify_recovery.sql
```

For Supabase Storage, independently list and download the private student image and centre-logo prefixes through the official Storage tooling. Write files to an encrypted backup destination, recording each bucket, object key, MIME type, size and checksum in a manifest. Restore objects to a new private bucket in an isolated project with the original keys, reconcile against the restored database, then sample authorized reads and denial for unauthorized users. Keep temporary credentials out of scripts and shell history. [Supabase object backup options](https://supabase.com/docs/guides/storage/management/download-objects)
