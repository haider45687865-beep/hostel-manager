-- Create the runtime role in the Neon SQL Editor as the database owner
-- (neondb_owner), before applying Alembic migrations.
--
-- Do not create this role in the Neon Console. Console-created roles receive
-- neon_superuser, which bypasses row-level security and would expose data
-- across hostels.
--
-- Replace <strong-password> before running. `neondb` is Neon's default
-- database name.

CREATE ROLE hostel_manager_app WITH LOGIN PASSWORD '<strong-password>';
GRANT CONNECT ON DATABASE neondb TO hostel_manager_app;
GRANT USAGE ON SCHEMA public TO hostel_manager_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO hostel_manager_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO hostel_manager_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO hostel_manager_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO hostel_manager_app;
