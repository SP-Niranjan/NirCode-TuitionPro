-- Review and execute as the authorized V2 administrator using psql.
-- Create LOGIN roles transactionally without passwords. Set passwords afterwards with \password.
-- This script owns/grants only the allowlisted Django objects in public.
-- Update the allowlist and rerun after future migrations before returning traffic.
\set ON_ERROR_STOP on
BEGIN;

DO $roles$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'tuitionpro_migrate') THEN
        CREATE ROLE tuitionpro_migrate LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'tuitionpro_runtime') THEN
        CREATE ROLE tuitionpro_runtime LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
    END IF;
    IF EXISTS (
        SELECT 1 FROM pg_roles
        WHERE rolname IN ('tuitionpro_migrate', 'tuitionpro_runtime')
          AND (rolsuper OR rolcreatedb OR rolcreaterole OR rolreplication OR rolbypassrls OR NOT rolcanlogin)
    ) OR EXISTS (
        SELECT 1 FROM pg_auth_members
        WHERE member IN ('tuitionpro_migrate'::regrole, 'tuitionpro_runtime'::regrole)
    ) THEN
        RAISE EXCEPTION 'Review existing application roles before continuing';
    END IF;
    EXECUTE format('GRANT CONNECT ON DATABASE %I TO tuitionpro_migrate, tuitionpro_runtime', current_database());
    EXECUTE format('GRANT tuitionpro_migrate TO %I', current_user);
END
$roles$;

GRANT USAGE, CREATE ON SCHEMA public TO tuitionpro_migrate;
GRANT USAGE ON SCHEMA public TO tuitionpro_runtime;
REVOKE CREATE ON SCHEMA public FROM tuitionpro_runtime;
ALTER DEFAULT PRIVILEGES FOR ROLE tuitionpro_migrate
    REVOKE ALL ON TABLES FROM PUBLIC, anon, authenticated, service_role;
ALTER DEFAULT PRIVILEGES FOR ROLE tuitionpro_migrate
    REVOKE ALL ON SEQUENCES FROM PUBLIC, anon, authenticated, service_role;
ALTER DEFAULT PRIVILEGES FOR ROLE tuitionpro_migrate IN SCHEMA public
    REVOKE ALL ON TABLES FROM PUBLIC, anon, authenticated, service_role;
ALTER DEFAULT PRIVILEGES FOR ROLE tuitionpro_migrate IN SCHEMA public
    REVOKE ALL ON SEQUENCES FROM PUBLIC, anon, authenticated, service_role;

DO $objects$
DECLARE
    table_name text;
    sequence_name text;
    api_role text;
BEGIN
    IF has_schema_privilege('tuitionpro_runtime', 'public', 'CREATE') THEN
        RAISE EXCEPTION 'Runtime inherits schema CREATE. Review public schema access.';
    END IF;

    FOREACH table_name IN ARRAY ARRAY[
        'attendance_correction', 'attendance_record', 'attendance_session',
        'auth_group', 'auth_group_permissions', 'auth_permission', 'auth_user',
        'auth_user_groups', 'auth_user_user_permissions',
        'billing_billcharge', 'billing_billingrun', 'billing_feeadjustment', 'billing_feerevision',
        'billing_feerule', 'billing_monthlybill', 'billing_payment', 'billing_paymentallocation',
        'django_admin_log', 'django_content_type', 'django_migrations', 'django_session',
        'notifications_notice', 'notifications_template',
        'students_academicoption', 'students_batch', 'students_guardian',
        'students_photodeletion', 'students_student',
        'token_blacklist_blacklistedtoken', 'token_blacklist_outstandingtoken',
        'workspace_auditevent', 'workspace_centre', 'workspace_loginsession',
        'workspace_loginwindow', 'workspace_membership'
    ] LOOP
        EXECUTE format('ALTER TABLE public.%I OWNER TO tuitionpro_migrate', table_name);
        EXECUTE format('REVOKE ALL ON TABLE public.%I FROM PUBLIC, anon, authenticated, service_role, tuitionpro_runtime', table_name);
        IF table_name = 'django_migrations' THEN
            EXECUTE format('GRANT SELECT ON TABLE public.%I TO tuitionpro_runtime', table_name);
        ELSIF left(table_name, 8) = 'billing_' THEN
            -- Financial reversals and adjustments preserve their original rows.
            EXECUTE format('GRANT SELECT, INSERT, UPDATE ON TABLE public.%I TO tuitionpro_runtime', table_name);
        ELSE
            EXECUTE format('GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.%I TO tuitionpro_runtime', table_name);
        END IF;

        FOREACH api_role IN ARRAY ARRAY['anon', 'authenticated', 'service_role'] LOOP
            IF has_any_column_privilege(api_role, format('public.%I', table_name), 'SELECT,INSERT,UPDATE,REFERENCES')
               OR has_table_privilege(api_role, format('public.%I', table_name), 'DELETE,TRUNCATE,TRIGGER,MAINTAIN') THEN
                RAISE EXCEPTION 'Unexpected inherited Data API access on %', table_name;
            END IF;
        END LOOP;

        FOR sequence_name IN
            SELECT pg_get_serial_sequence(format('public.%I', table_name), attname)
            FROM pg_attribute
            WHERE attrelid = format('public.%I', table_name)::regclass AND attnum > 0 AND NOT attisdropped
        LOOP
            IF sequence_name IS NULL THEN
                CONTINUE;
            END IF;
            EXECUTE format('REVOKE ALL ON SEQUENCE %s FROM PUBLIC, anon, authenticated, service_role, tuitionpro_runtime', sequence_name);
            IF table_name <> 'django_migrations' THEN
                EXECUTE format('GRANT USAGE ON SEQUENCE %s TO tuitionpro_runtime', sequence_name);
            END IF;
            FOREACH api_role IN ARRAY ARRAY['anon', 'authenticated', 'service_role'] LOOP
                IF has_sequence_privilege(api_role, sequence_name, 'USAGE,SELECT,UPDATE') THEN
                    RAISE EXCEPTION 'Unexpected inherited Data API sequence access';
                END IF;
            END LOOP;
        END LOOP;
    END LOOP;
END
$objects$;
COMMIT;
