-- Runs once, when the Postgres volume is first created.
-- Superusers bypass RLS, so the API must connect as this restricted role.
-- Development password only. Table grants and policies live in the Alembic migration.
CREATE ROLE veriplace_app LOGIN PASSWORD 'veriplace_pass'
  NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE NOINHERIT;
GRANT CONNECT ON DATABASE veriplace TO veriplace_app;
