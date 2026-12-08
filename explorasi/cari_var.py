import os
import json
import time
import requests
import pandas as pd
from dotenv import load_dotenv

load_dotenv()
KEY = os.getenv("BPS_API_KEY")
BASE = "https://webapi.bps.go.id/v1/api"
FILE_PROGRES = "progres_variabel.json"

# --- muat progres lama kalau ada (supaya bisa lanjut) ---
if os.path.exists(FILE_PROGRES):
    with open(FILE_PROGRES, encoding="utf-8") as f:
        simpan = json.load(f)
    semua = simpan["semua"]
    halaman = simpan["halaman_berikut"]
    print(f"Lanjut dari halaman {halaman} ({len(semua)} variabel sudah ada)")
else:
    semua = []
    halaman = 1

total_halaman = 177


def ambil_halaman(no):
    """Ambil satu halaman. Kalau kena 429, tunggu lalu coba lagi."""
    url = f"{BASE}/list/model/var/domain/0000/page/{no}/key/{KEY}/"
    for percobaan in range(1, 6):
        resp = requests.get(url, timeout=30)
        if resp.status_code == 200:
            return resp.json()
        if resp.status_code == 429:
            tunggu = 10 * percobaan
            print(f"  429 di halaman {no}, tunggu {tunggu} detik...")
            time.sleep(tunggu)
            continue
        # error lain: berhenti tanpa mencetak URL (ada key di dalamnya)
        raise RuntimeError(f"Gagal di halaman {no}, status {resp.status_code}")
    raise RuntimeError(f"Halaman {no} tetap 429 setelah 5 percobaan")


while halaman <= total_halaman:
    data = ambil_halaman(halaman)
    info = data["data"][0]
    isi = data["data"][1]
    total_halaman = info["pages"]

    for v in isi:
        semua.append({
            "var_id": v["var_id"],
            "title": v["title"],
            "subjek": v["sub_name"],
        })

    halaman += 1
    print(f"Halaman {halaman - 1}/{total_halaman} selesai")

    # simpan progres tiap halaman
    with open(FILE_PROGRES, "w", encoding="utf-8") as f:
        json.dump({"semua": semua, "halaman_berikut": halaman}, f, ensure_ascii=False)

    time.sleep(1.5)

# --- selesai: simpan CSV dan saring ---
df = pd.DataFrame(semua)
df.to_csv("daftar_variabel_bps.csv", index=False, encoding="utf-8-sig")
print("Total variabel:", len(df))

kata_kunci = ["air minum layak", "sanitasi layak", "keluhan kesehatan"]
for kata in kata_kunci:
    hasil = df[df["title"].str.contains(kata, case=False, na=False)]
    print(f"\n=== {kata} ({len(hasil)} tabel) ===")
    print(hasil[["var_id", "title"]].to_string(index=False))