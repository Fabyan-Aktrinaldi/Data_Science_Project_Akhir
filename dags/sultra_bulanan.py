"""DAG ETL bulanan: inflasi BPS + cuaca NASA POWER -> database proyek.

Alur (mengikuti tugas Data Science):
  Extract  : extract_bps, extract_nasa           (Gathering)
  Load raw : load_raw_bps, load_raw_nasa         (arsip data mentah di schema raw)
  Assessing: assess_awal
  Transform: transform_cleaning                  (Cleaning)
  Assessing: assess_ulang                        (kembali ke Assessing)
  Load     : tabel bersih di schema bersih + analisis_korelasi
"""
import sys
from datetime import datetime, timedelta

from airflow.sdk import dag, task

sys.path.append("/usr/local/airflow")   # supaya "from include.sultra import ..." terbaca


@dag(
    dag_id="sultra_bulanan",
    start_date=datetime(2026, 11, 1),
    schedule="0 2 3 * *",               # tanggal 3 tiap bulan (BPS merilis inflasi di awal bulan)
    catchup=False,
    max_active_runs=1,
    tags=["sultra", "bps", "nasa", "etl"],
    default_args={"retries": 1, "retry_delay": timedelta(minutes=2)},
)
def sultra_bulanan():

    # ---------------- EXTRACT (Gathering) ----------------
    @task
    def extract_bps() -> str:
        import os
        from include.sultra import bps
        key = os.getenv("BPS_API_KEY")
        if not key:
            raise RuntimeError("BPS_API_KEY tidak terbaca, cek file .env lalu restart Astro")
        return bps.unduh(key)

    @task
    def extract_nasa() -> str:
        from include.sultra import nasa
        return nasa.unduh()

    # ---------------- LOAD RAW ----------------
    @task
    def load_raw_bps(_ekstrak: str) -> str:
        from include.sultra import bps, db
        engine = db.get_engine()
        db.siapkan_schema(engine)
        return db.simpan(bps.parse(), "bps_long", "raw", engine)

    @task
    def load_raw_nasa(_ekstrak: str) -> str:
        from include.sultra import nasa, db
        engine = db.get_engine()
        db.siapkan_schema(engine)
        return db.simpan(nasa.parse(), "nasa_harian", "raw", engine)

    # ---------------- ASSESSING (awal) ----------------
    @task
    def assess_awal(_a: str, _b: str) -> str:
        import pandas as pd
        from include.sultra import db, olah
        engine = db.get_engine()
        bps = db.baca("bps_long", "raw", engine)
        nasa = db.baca("nasa_harian", "raw", engine, parse_dates=["tanggal"])
        laporan = pd.DataFrame(olah.assess_awal(bps, nasa))
        laporan["waktu"] = pd.Timestamp.now(tz="UTC").tz_localize(None)
        for _, r in laporan.iterrows():
            print(f"{r['pemeriksaan']}: {r['nilai']}")
        return db.simpan(laporan, "laporan_assessing", "bersih", engine, mode="append")

    # ---------------- TRANSFORM (Cleaning) ----------------
    @task
    def transform_cleaning(_laporan: str) -> str:
        from include.sultra import db, olah
        engine = db.get_engine()
        bps = db.baca("bps_long", "raw", engine)
        nasa = db.baca("nasa_harian", "raw", engine, parse_dates=["tanggal"])

        inflasi = olah.bersihkan_bps(bps)
        harian, bulanan = olah.bersihkan_nasa(nasa)
        gabungan = olah.gabung(inflasi, bulanan)

        hasil = [
            db.simpan(inflasi, "inflasi_bulanan", "bersih", engine),
            db.simpan(harian, "cuaca_harian", "bersih", engine),
            db.simpan(bulanan, "cuaca_bulanan", "bersih", engine),
            db.simpan(gabungan, "gabungan_bulanan", "bersih", engine),
        ]
        return "; ".join(hasil)

    # ---------------- ASSESSING (ulang) ----------------
    @task
    def assess_ulang(_t: str) -> str:
        import pandas as pd
        from include.sultra import db, olah
        engine = db.get_engine()
        gabungan = db.baca("gabungan_bulanan", "bersih", engine)
        harian = db.baca("cuaca_harian", "bersih", engine)
        hasil = olah.assess_ulang(gabungan, harian)
        laporan = pd.DataFrame(hasil)
        laporan["waktu"] = pd.Timestamp.now(tz="UTC").tz_localize(None)
        db.simpan(laporan, "laporan_assessing", "bersih", engine, mode="append")
        gagal = [h["pemeriksaan"] for h in hasil if not h["lulus"]]
        if gagal:
            raise RuntimeError(f"Assessing ulang GAGAL: {gagal}")
        return "assessing ulang lulus semua"

    # ---------------- LOAD (analisis untuk dashboard) ----------------
    @task
    def analisis_korelasi(_ok: str) -> str:
        from include.sultra import db, olah
        engine = db.get_engine()
        gabungan = db.baca("gabungan_bulanan", "bersih", engine)
        return db.simpan(olah.hitung_korelasi(gabungan), "korelasi_cuaca_inflasi", "bersih", engine)

    # ---------------- RANGKAI ----------------
    b = load_raw_bps(extract_bps())
    n = load_raw_nasa(extract_nasa())
    laporan = assess_awal(b, n)
    bersih = transform_cleaning(laporan)
    ok = assess_ulang(bersih)
    analisis_korelasi(ok)


sultra_bulanan()
