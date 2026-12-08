# Backup and recovery planning

Use an approved administrative backup login with read access to application schemas. Supply connection credentials using an access-controlled PostgreSQL password file and verified TLS. Export a custom-format pg_dump to encrypted access-controlled storage. Keep secrets separately in an approved secret store. Record the dump checksum and verify the archive contents with pg_restore --list.

Restore to a newly created isolated PostgreSQL database using pg_restore --exit-on-error --no-owner. Reapply runtime grants, compare row counts and check tenant boundaries with synthetic or authorized verification. Never overwrite active production without explicit authorization.

Back up private Storage separately, preserve object IDs and metadata, then check representative restored objects via authorized access. Recover source from an approved Git repository and rebuild from the checkpoint. Backup automation, production retention and restoration drills are scheduled for Phase 8.
