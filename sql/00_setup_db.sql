-- ============ LANGKAH A: jalankan sambil terhubung ke database "postgres" ============
-- (DBeaver: koneksi localhost:5432, user postgres, password postgres)
CREATE DATABASE sultra_inflasi;

-- ============ LANGKAH B: sambung ke database "sultra_inflasi", lalu jalankan sisanya ============
CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS bersih;

-- User baca-saja untuk Metabase (user di database kampus tidak berlaku di sini)
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'metabase_ro') THEN
    CREATE ROLE metabase_ro WITH LOGIN PASSWORD 'BacaSaja123';
  END IF;
END $$;

GRANT CONNECT ON DATABASE sultra_inflasi TO metabase_ro;
GRANT USAGE ON SCHEMA bersih TO metabase_ro;
GRANT SELECT ON ALL TABLES IN SCHEMA bersih TO metabase_ro;
-- tabel yang dibuat DAG di kemudian hari otomatis bisa dibaca
ALTER DEFAULT PRIVILEGES IN SCHEMA bersih GRANT SELECT ON TABLES TO metabase_ro;
