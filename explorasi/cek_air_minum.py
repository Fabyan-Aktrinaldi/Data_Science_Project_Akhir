import os
import time
import requests
import pandas as pd
from dotenv import load_dotenv

load_dotenv()
KEY = os.getenv("BPS_API_KEY")
BASE = "https://webapi.bps.go.id/v1/api"


def minta(url):
    for percobaan in range(1, 6):
        resp = requests.get(url, timeout=30)
        if resp.status_code == 429:
            time.sleep(10 * percobaan)
            continue
        data = resp.json()
        if resp.status_code != 200 or data.get("status") != "OK":
            raise RuntimeError(f"Gagal ({resp.status_code})")
        return data
    raise RuntimeError("Tetap 429")


def tahun_tersedia(var_id):
    tahun, halaman, total = [], 1, 1
    while halaman <= total:
        data = minta(f"{BASE}/list/model/th/domain/0000/var/{var_id}/page/{halaman}/key/{KEY}/")
        total = data["data"][0]["pages"]
        tahun += [int(x["th"]) for x in data["data"][1]]
        halaman += 1
        time.sleep(1.5)
    return sorted(tahun)


df = pd.read_csv("daftar_variabel_bps.csv")
judul = df["title"].str.lower()
kandidat = df[judul.str.contains("air minum") & judul.str.contains("provinsi")]
kandidat = kandidat[~kandidat["title"].str.contains("40%")]
print(f"{len(kandidat)} kandidat\n")

for _, r in kandidat.iterrows():
    th = tahun_tersedia(r["var_id"])
    print(f"var {r['var_id']}: {r['title']}")
    print(f"   {len(th)} tahun, {th[0]} sampai {th[-1]}")
    print(f"   2011-2020 tersedia: {[t for t in th if 2011 <= t <= 2020]}\n")