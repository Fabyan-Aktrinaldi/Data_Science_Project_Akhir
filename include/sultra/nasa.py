"""Extract + parse cuaca harian NASA POWER."""
import json
import time
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import requests

from . import config as C


def tanggal_selesai(hari_ini=None, jeda=None):
    """Tanggal akhir pengambilan (YYYYMMDD) = hari ini dikurangi jeda.

    NASA POWER menyediakan data dengan keterlambatan 2 sampai 7 hari, jadi jeda 7 hari
    menjamin tanggal terakhir sudah tersedia.
    """
    hari_ini = hari_ini or date.today()
    jeda = C.NASA_JEDA_HARI if jeda is None else jeda
    return (hari_ini - timedelta(days=jeda)).strftime("%Y%m%d")


def _minta(lat, lon, selesai):
    return requests.get(C.NASA_URL, params={
        "parameters": ",".join(C.PARAM_NASA), "community": "AG",
        "latitude": lat, "longitude": lon,
        "start": C.NASA_MULAI, "end": selesai, "format": "JSON"}, timeout=120)


def unduh(raw_dir=None, selesai=None, maks_mundur=5):
    """Tarik data harian 4 lokasi. Bila NASA menolak tanggal akhir (data belum tersedia),
    mundur satu hari dan coba lagi, sampai `maks_mundur` kali. Semua lokasi memakai tanggal akhir yang sama."""
    folder = Path(raw_dir or C.RAW_DIR) / "nasa"
    folder.mkdir(parents=True, exist_ok=True)
    kandidat = [selesai] if selesai else [
        tanggal_selesai(jeda=C.NASA_JEDA_HARI + k) for k in range(maks_mundur + 1)]

    (nama0, (lat0, lon0)), *sisa = list(C.LOKASI.items())
    for sel in kandidat:
        r0 = _minta(lat0, lon0, sel)
        if r0.status_code < 400:
            break
    else:
        r0.raise_for_status()

    hasil = {nama0: r0}
    for nama, (lat, lon) in sisa:
        time.sleep(1)
        r = _minta(lat, lon, sel)
        r.raise_for_status()
        hasil[nama] = r
    for nama, r in hasil.items():
        (folder / f"nasa_{nama}.json").write_text(r.text, encoding="utf-8")
    return f"NASA: {len(C.LOKASI)} lokasi, {C.NASA_MULAI} sampai {sel}"


def parse(raw_dir=None):
    folder = Path(raw_dir or C.RAW_DIR) / "nasa"
    bagian = []
    for nama in C.LOKASI:
        js = json.loads((folder / f"nasa_{nama}.json").read_text(encoding="utf-8"))
        df = pd.DataFrame(js["properties"]["parameter"])
        df.index.name = "tanggal"
        df = df.reset_index()
        df["tanggal"] = pd.to_datetime(df["tanggal"], format="%Y%m%d")
        df["wilayah"] = nama
        bagian.append(df)
    return pd.concat(bagian, ignore_index=True)
