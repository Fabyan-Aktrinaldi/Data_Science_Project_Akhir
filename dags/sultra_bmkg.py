"""DAG ETL prakiraan cuaca BMKG (tiap 6 jam). Arsip prakiraan terkumpul untuk pertanyaan 6.

Extract  : extract_bmkg    (tarik JSON per wilayah, simpan mentah)
Transform: transform_bmkg  (parse, tipe data, cek provinsi, buang duplikat)
Load     : load_bmkg       (tambah baris baru ke bersih.bmkg_prakiraan, duplikat dilewati)
Sumber data: BMKG (wajib dicantumkan).
"""
import sys
from datetime import datetime, timedelta

from airflow.sdk import dag, task

sys.path.append("/usr/local/airflow")


@dag(
    dag_id="sultra_bmkg",
    start_date=datetime(2026, 11, 23),
    schedule="0 */6 * * *",
    catchup=False,
    max_active_runs=1,
    tags=["sultra", "bmkg", "etl"],
    default_args={"retries": 2, "retry_delay": timedelta(minutes=3)},
)
def sultra_bmkg():

    @task
    def extract_bmkg() -> list:
        from include.sultra import bmkg
        return bmkg.unduh()

    @task
    def transform_bmkg(paths: list) -> str:
        import os
        from include.sultra import bmkg, config as C
        df = bmkg.transform(paths)
        folder = os.path.join(C.RAW_DIR, "bmkg_staging")
        os.makedirs(folder, exist_ok=True)
        out = os.path.join(folder, "bmkg_terakhir.csv")
        df.to_csv(out, index=False)
        return out

    @task
    def load_bmkg(path: str) -> str:
        import pandas as pd
        from include.sultra import db
        df = pd.read_csv(path, parse_dates=["analysis_date", "utc_datetime", "local_datetime"])
        engine = db.get_engine()
        db.siapkan_schema(engine)
        return db.upsert_bmkg(df, engine)

    load_bmkg(transform_bmkg(extract_bmkg()))


sultra_bmkg()
