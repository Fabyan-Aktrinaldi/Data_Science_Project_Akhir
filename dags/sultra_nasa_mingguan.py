"""DAG ETL mingguan: cuaca harian NASA POWER diperbarui tiap Senin.

Tujuan: data NASA ikut bertambah sampai (hari ini - 7 hari), sehingga perbandingan dengan
prakiraan BMKG (pertanyaan 6) bisa terisi tanpa menunggu DAG bulanan.

Extract  : extract_nasa
Load raw : load_raw_nasa
Transform: transform_nasa   (cleaning NASA, ringkasan bulanan hanya bulan lengkap, gabung ulang dengan inflasi)
Assessing: assess_ulang     (verifikasi; DAG gagal bila ada yang tidak lolos)
Load     : analisis_korelasi
Prasyarat: tabel bersih.inflasi_bulanan sudah ada (dibuat oleh DAG sultra_bulanan).
"""
import sys
from datetime import datetime, timedelta

from airflow.sdk import dag, task

sys.path.append("/usr/local/airflow")


@dag(
    dag_id="sultra_nasa_mingguan",
    start_date=datetime(2026, 11, 23),
    schedule="0 3 * * 1",               # tiap Senin pukul 03.00 UTC (11.00 WITA)
    catchup=False,
    max_active_runs=1,
    tags=["sultra", "nasa", "etl"],
    default_args={"retries": 1, "retry_delay": timedelta(minutes=2)},
)
def sultra_nasa_mingguan():

    @task
    def extract_nasa() -> str:
        from include.sultra import nasa
        return nasa.unduh()

    @task
    def load_raw_nasa(_ekstrak: str) -> str:
        from include.sultra import nasa, db
        engine = db.get_engine()
        db.siapkan_schema(engine)
        return db.simpan(nasa.parse(), "nasa_harian", "raw", engine)

    @task
    def transform_nasa(_raw: str) -> str:
        from include.sultra import db, tugas
        return tugas.transform_nasa_ke_gabungan(db.get_engine())

    @task
    def assess_ulang(_t: str) -> str:
        from include.sultra import db, tugas
        return tugas.assess_ulang(db.get_engine())

    @task
    def analisis_korelasi(_ok: str) -> str:
        from include.sultra import db, tugas
        return tugas.korelasi(db.get_engine())

    analisis_korelasi(assess_ulang(transform_nasa(load_raw_nasa(extract_nasa()))))


sultra_nasa_mingguan()
