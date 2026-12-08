"""Akses database (Postgres lewat koneksi Airflow)."""
import pandas as pd
from sqlalchemy import text

from . import config as C


def get_engine():
    from airflow.providers.postgres.hooks.postgres import PostgresHook
    return PostgresHook(postgres_conn_id=C.CONN_ID).get_sqlalchemy_engine()


def siapkan_schema(engine):
    if engine.dialect.name == "postgresql":
        with engine.begin() as c:
            for s in (C.SCHEMA_RAW, C.SCHEMA_BERSIH):
                c.execute(text(f"CREATE SCHEMA IF NOT EXISTS {s}"))


def simpan(df, tabel, schema, engine, mode="replace"):
    df.to_sql(tabel, engine, schema=schema, if_exists=mode, index=False)
    return f"{schema}.{tabel}: {len(df)} baris"


def baca(tabel, schema, engine, parse_dates=None):
    return pd.read_sql(text(f"SELECT * FROM {schema}.{tabel}"), engine, parse_dates=parse_dates)


DDL_BMKG = """
CREATE TABLE IF NOT EXISTS {s}.bmkg_prakiraan (
    wilayah text, adm4 text, desa text, kecamatan text, kotkab text, provinsi text,
    lat double precision, lon double precision, diambil_utc text,
    analysis_date timestamp, utc_datetime timestamp, local_datetime timestamp,
    t double precision, hu double precision, tp double precision, tcc double precision,
    ws double precision, wd text, weather_desc text,
    PRIMARY KEY (wilayah, analysis_date, utc_datetime)
)"""

KOLOM_BMKG = ["wilayah", "adm4", "desa", "kecamatan", "kotkab", "provinsi", "lat", "lon",
              "diambil_utc", "analysis_date", "utc_datetime", "local_datetime",
              "t", "hu", "tp", "tcc", "ws", "wd", "weather_desc"]


def upsert_bmkg(df, engine):
    """Tambah baris baru; baris yang sudah ada (kunci sama) dilewati."""
    s = C.SCHEMA_BERSIH
    d = df[KOLOM_BMKG].astype(object).where(df[KOLOM_BMKG].notna(), None)
    rows = [{k: (v.to_pydatetime() if hasattr(v, "to_pydatetime") else v) for k, v in r.items()}
            for r in d.to_dict("records")]
    kol = ", ".join(KOLOM_BMKG)
    par = ", ".join(f":{k}" for k in KOLOM_BMKG)
    with engine.begin() as c:
        c.execute(text(DDL_BMKG.format(s=s)))
        sebelum = c.execute(text(f"SELECT count(*) FROM {s}.bmkg_prakiraan")).scalar()
        c.execute(text(f"INSERT INTO {s}.bmkg_prakiraan ({kol}) VALUES ({par}) "
                       f"ON CONFLICT (wilayah, analysis_date, utc_datetime) DO NOTHING"), rows)
        sesudah = c.execute(text(f"SELECT count(*) FROM {s}.bmkg_prakiraan")).scalar()
    return f"bmkg_prakiraan: +{sesudah - sebelum} baris baru (total {sesudah})"
