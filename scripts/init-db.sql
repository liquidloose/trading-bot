-- Extensions and read-only role scaffolding (password set by ensure_db_roles).
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pg_trgm;

DO $$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'trading_readonly') THEN
    CREATE ROLE trading_readonly LOGIN PASSWORD 'changeme-readonly';
  END IF;
END
$$;

GRANT CONNECT ON DATABASE trading TO trading_readonly;
GRANT USAGE ON SCHEMA public TO trading_readonly;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO trading_readonly;
