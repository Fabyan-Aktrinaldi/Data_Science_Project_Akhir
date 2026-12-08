"""Extract + parse prakiraan cuaca BMKG (per kelurahan/desa).

Sumber: BMKG (https://data.bmkg.go.id/prakiraan-cuaca). Wajib mencantumkan BMKG sebagai sumber.
Batas akses 60 permintaan/menit per IP.
"""
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

from . import config as C

KOLOM = ["wilayah", "adm4", "desa", "kecamatan", "kotkab", "provinsi", "lat", "lon",
         "diambil_utc", "analysis_date", "utc_datetime", "local_datetime",
         "t", "hu", "tp", "tcc", "ws", "wd", "weather_desc"]


def _ambil(adm4, percobaan=3):
    for i in range(percobaan):
        try:
            r = requests.get(C.BMKG_URL, params={"adm4": adm4}, timeout=30)
            if r.status_code == 404:
                raise RuntimeError(f"Kode adm4 {adm4} tidak ditemukan (404)")
            r.raise_for_status()
            return r.json()
        except (requests.RequestException, ValueError):
            if i == percobaan - 1:
                raise
            time.sleep(2 * (i + 1))


def unduh(raw_dir=None):
    """Tarik prakiraan 4 wilayah, simpan JSON mentah bercap waktu. Mengembalikan daftar path."""
    folder = Path(raw_dir or C.RAW_DIR) / "bmkg"
    folder.mkdir(parents=True, exist_ok=True)
    cap = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    hasil = []
    for wil, kode in C.ADM4.items():
        js = _ambil(kode)
        path = folder / f"{wil}_{cap}.json"
        path.write_text(json.dumps(js, ensure_ascii=False), encoding="utf-8")
        hasil.append(str(path))
        time.sleep(1.5)
    return hasil


def parse_file(path):
    p = Path(path)
    wilayah, cap = p.stem.rsplit("_", 1)
    js = json.loads(p.read_text(encoding="utf-8"))
    lok = js.get("lokasi", {})
    baris = []
    for blok in js.get("data", []):
        for hari in blok.get("cuaca", []):
            for x in hari:
                baris.append({
                    "wilayah": wilayah, "adm4": lok.get("adm4"), "desa": lok.get("desa"),
                    "kecamatan": lok.get("kecamatan"), "kotkab": lok.get("kotkab"),
                    "provinsi": lok.get("provinsi"), "lat": lok.get("lat"), "lon": lok.get("lon"),
                    "diambil_utc": cap, "analysis_date": x.get("analysis_date"),
                    "utc_datetime": x.get("utc_datetime"), "local_datetime": x.get("local_datetime"),
                    "t": x.get("t"), "hu": x.get("hu"), "tp": x.get("tp"), "tcc": x.get("tcc"),
                    "ws": x.get("ws"), "wd": x.get("wd"), "weather_desc": x.get("weather_desc"),
                })
    return pd.DataFrame(baris, columns=KOLOM)


def transform(paths):
    """Gabungkan semua file, ubah tipe data, periksa lokasi, buang duplikat."""
    df = pd.concat([parse_file(p) for p in paths], ignore_index=True)
    if df.empty:
        raise RuntimeError("Respons BMKG kosong untuk semua wilayah")
    salah = df.loc[df["provinsi"] != C.PROVINSI_SEHARUSNYA, "wilayah"].unique().tolist()
    if salah:
        raise RuntimeError(f"Provinsi bukan {C.PROVINSI_SEHARUSNYA} untuk: {salah}; cek kode adm4")
    for c in ("analysis_date", "utc_datetime", "local_datetime"):
        df[c] = pd.to_datetime(df[c])
    for c in ("lat", "lon", "t", "hu", "tp", "tcc", "ws"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df.drop_duplicates(["wilayah", "analysis_date", "utc_datetime"], keep="first")
