import os
import time
from datetime import datetime

import pandas as pd
import requests
from airflow.sdk import dag, task
from airflow.providers.postgres.hooks.postgres import PostgresHook

BASE = "https://webapi.bps.go.id/v1/api"
FOLDER = "/usr/local/airflow/include/data_bps"
TAHUN_MULAI = 2011

TABEL = {
    "air_minum_layak": 854,      # air minum layak, ada kategori Perkotaan/Perdesaan/Total
    "sanitasi_layak": 847,
    "keluhan_kesehatan": 222,
}


def minta(url):
    """GET dengan retry kalau kena 429. Mengembalikan JSON."""
    for percobaan in range(1, 6):
        resp = requests.get(url, timeout=30)
        if resp.status_code == 429:
            time.sleep(10 * percobaan)
            continue
        data = resp.json()
        if resp.status_code != 200 or data.get("status") != "OK":
            raise RuntimeError(f"Gagal ({resp.status_code}): {data.get('message', data)}")
        return data
    raise RuntimeError("Tetap 429 setelah 5 percobaan")


def daftar_periode(var_id, key):
    """Ambil semua th_id yang tersedia untuk satu variabel."""
    th_ids, halaman, total = [], 1, 1
    while halaman <= total:
        url = f"{BASE}/list/model/th/domain/0000/var/{var_id}/page/{halaman}/key/{key}/"
        data = minta(url)
        total = data["data"][0]["pages"]
        th_ids += [item["th_id"] for item in data["data"][1]]
        halaman += 1
        time.sleep(1.5)
    return sorted(th_ids)


@dag(
    dag_id="bps_air_sanitasi_kesehatan",
    start_date=datetime(2026, 11, 1),
    schedule=None,          # manual dulu; nanti bisa diganti "@weekly"
    catchup=False,
    max_active_runs=1,
    tags=["bps", "sdgs"],
)
def bps_pipeline():

    # ---------- EXTRACT ----------
    @task
    def tarik(nama: str, var_id: int) -> str:
        """Tarik data satu tabel BPS (mulai TAHUN_MULAI), simpan CSV mentah."""
        key = os.getenv("BPS_API_KEY")
        if not key:
            raise RuntimeError("BPS_API_KEY tidak terbaca, cek file .env lalu restart Astro")

        th_ids = [t for t in daftar_periode(var_id, key) if t + 1900 >= TAHUN_MULAI]
        baris = []
        for i in range(0, len(th_ids), 3):          # maksimal 3 tahun per permintaan
            th = ";".join(str(t) for t in th_ids[i:i + 3])
            url = f"{BASE}/list/model/data/lang/ind/domain/0000/var/{var_id}/th/{th}/key/{key}/"
            data = minta(url)
            isi = data["datacontent"] if isinstance(data["datacontent"], dict) else {}
            for v in data["vervar"]:
                for tv in data["turvar"]:
                    for t in data["tahun"]:
                        for tt in data["turtahun"]:
                            kunci = f"{v['val']}{var_id}{tv['val']}{t['val']}{tt['val']}"
                            baris.append({
                                "kode_provinsi": v["val"],
                                "provinsi": v["label"],
                                "kategori": tv["label"],
                                "tahun": int(t["label"]),
                                "nilai": isi.get(kunci),
                            })
            time.sleep(1.5)

        os.makedirs(FOLDER, exist_ok=True)
        path = f"{FOLDER}/mentah_{nama}.csv"
        pd.DataFrame(baris).to_csv(path, index=False)
        return path

    # ---------- LOAD (arsip data mentah) ----------
    @task
    def simpan_mentah(nama: str, path: str) -> str:
        df = pd.read_csv(path)
        engine = PostgresHook(postgres_conn_id="postgres_btc").get_sqlalchemy_engine()
        df.to_sql(f"bps_{nama}", engine, if_exists="replace", index=False)
        return f"bps_{nama}: {len(df)} baris"

    # ---------- TRANSFORM ----------
    @task
    def transform(path_air: str, path_sanitasi: str, path_keluhan: str) -> str:
        """Bersihkan dan gabungkan ketiga tabel jadi satu tabel per provinsi dan tahun."""
        air = pd.read_csv(path_air)
        air = air[air["kategori"] == "Perkotaan+Perdesaan"]     # hanya total, bukan pecahan kota/desa
        sumber = {
            "air_minum_layak": air,
            "sanitasi_layak": pd.read_csv(path_sanitasi),
            "keluhan_kesehatan": pd.read_csv(path_keluhan),
        }

        df = None
        for nama, t in sumber.items():
            kecil = t[["kode_provinsi", "provinsi", "tahun", "nilai"]].rename(columns={"nilai": nama})
            df = kecil if df is None else df.merge(
                kecil, on=["kode_provinsi", "provinsi", "tahun"], how="outer"
            )

        kolom_nilai = list(sumber.keys())
        df = df.dropna(subset=kolom_nilai, how="all")           # buang baris yang ketiga nilainya kosong
        df["tingkat"] = df["kode_provinsi"].eq(9999).map({True: "Nasional", False: "Provinsi"})
        df = df.sort_values(["kode_provinsi", "tahun"]).reset_index(drop=True)

        path = f"{FOLDER}/bps_bersih.csv"
        df.to_csv(path, index=False)
        return path

    # ---------- LOAD (data bersih) ----------
    @task
    def simpan_bersih(path: str) -> str:
        df = pd.read_csv(path)
        engine = PostgresHook(postgres_conn_id="postgres_btc").get_sqlalchemy_engine()
        df.to_sql("bps_bersih", engine, if_exists="replace", index=False)
        return f"bps_bersih: {len(df)} baris"

    # ---------- RANGKAI ----------
    paths = {}
    for nama, var_id in TABEL.items():
        paths[nama] = tarik.override(task_id=f"tarik_{nama}")(nama, var_id)
        simpan_mentah.override(task_id=f"simpan_mentah_{nama}")(nama, paths[nama])

    bersih = transform(
        paths["air_minum_layak"], paths["sanitasi_layak"], paths["keluhan_kesehatan"]
    )
    simpan_bersih(bersih)


bps_pipeline()