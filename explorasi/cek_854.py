import os
import time
import requests
import pandas as pd
from dotenv import load_dotenv

load_dotenv()
KEY = os.getenv("BPS_API_KEY")
BASE = "https://webapi.bps.go.id/v1/api"
VAR_ID = 854


def minta(url):
    for percobaan in range(1, 6):
        resp = requests.get(url, timeout=30)
        if resp.status_code == 429:
            time.sleep(10 * percobaan)
            continue
        data = resp.json()
        if resp.status_code != 200 or data.get("status") != "OK":
            raise RuntimeError(f"Gagal ({resp.status_code}): {data.get('message', '')}")
        return data
    raise RuntimeError("Tetap 429")


# 1) daftar tahun tersedia, ambil 2011 ke atas
tahun, halaman, total = [], 1, 1
while halaman <= total:
    data = minta(f"{BASE}/list/model/th/domain/0000/var/{VAR_ID}/page/{halaman}/key/{KEY}/")
    total = data["data"][0]["pages"]
    tahun += [int(x["th"]) for x in data["data"][1]]
    halaman += 1
    time.sleep(1.5)
th_ids = sorted(t - 1900 for t in tahun if t >= 2011)

# 2) tarik data, maksimal 3 tahun per permintaan
baris = []
for i in range(0, len(th_ids), 3):
    th = ";".join(str(t) for t in th_ids[i:i + 3])
    data = minta(f"{BASE}/list/model/data/lang/ind/domain/0000/var/{VAR_ID}/th/{th}/key/{KEY}/")
    isi = data["datacontent"] if isinstance(data["datacontent"], dict) else {}
    for v in data["vervar"]:
        for tv in data["turvar"]:
            for t in data["tahun"]:
                for tt in data["turtahun"]:
                    kunci = f"{v['val']}{VAR_ID}{tv['val']}{t['val']}{tt['val']}"
                    baris.append({
                        "kode_provinsi": v["val"],
                        "provinsi": v["label"],
                        "kategori": tv["label"],
                        "tahun": int(t["label"]),
                        "nilai": isi.get(kunci),
                    })
    time.sleep(1.5)

baru = pd.DataFrame(baris)
baru.to_csv("mentah_air_minum_854.csv", index=False, encoding="utf-8-sig")
print("Baris:", len(baru))
print("Kategori:", baru["kategori"].unique().tolist())

# 3) bandingkan tiap kategori dengan tabel 845 di tahun yang beririsan
lama = pd.read_csv("mentah_air_minum_layak.csv")
lama = lama[lama["tahun"] >= 2021][["kode_provinsi", "tahun", "nilai"]]
lama = lama.rename(columns={"nilai": "nilai_845"})

print("\nSelisih rata-rata mutlak terhadap tabel 845 (2021 sampai 2025):")
selisih = {}
for k in baru["kategori"].unique():
    gabung = baru[baru["kategori"] == k].merge(lama, on=["kode_provinsi", "tahun"])
    gabung = gabung.dropna(subset=["nilai", "nilai_845"])
    selisih[k] = (gabung["nilai"] - gabung["nilai_845"]).abs().mean()
    print(f"  {k}: {selisih[k]:.3f} (dari {len(gabung)} pasang data)")

# 4) kategori dengan selisih terkecil dianggap total, cek kelengkapan per tahun
total_kat = min(selisih, key=selisih.get)
print("\nKategori yang paling cocok sebagai total:", total_kat)
print("Nilai terisi per tahun untuk kategori itu:")
print(baru[baru["kategori"] == total_kat].groupby("tahun")["nilai"].count().to_string())