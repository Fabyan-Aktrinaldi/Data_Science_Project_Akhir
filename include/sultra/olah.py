"""Assessing + Cleaning + analisis. Fungsi murni (tanpa database) supaya mudah diuji."""
import numpy as np
import pandas as pd

from . import config as C


# ============================== ASSESSING ==============================
def _baris(tahap, pemeriksaan, nilai, lulus=None):
    return {"tahap": tahap, "pemeriksaan": pemeriksaan, "nilai": str(nilai), "lulus": lulus}


def assess_awal(bps: pd.DataFrame, nasa: pd.DataFrame):
    """Pemeriksaan data mentah. Hanya mengukur, tidak mengubah apa pun."""
    t = "assessing_awal"
    kunci = ["var_id", "vervar", "turvar", "tahun", "turtahun"]
    nilai_num = pd.to_numeric(bps["nilai"], errors="coerce")
    hasil = [
        _baris(t, "bps: jumlah baris", len(bps)),
        _baris(t, "bps: jumlah tabel sumber", bps["var_id"].nunique()),
        _baris(t, "bps: tahun terawal sampai terakhir", f"{bps['tahun'].min()} sampai {bps['tahun'].max()}"),
        _baris(t, "bps: baris 'Tahunan' tercampur data bulanan", int((bps["turtahun"] == "Tahunan").sum())),
        _baris(t, "bps: baris dengan kode kategori tanpa label",
               int(bps["vervar"].astype(str).str.startswith("(tanpa label").sum())),
        _baris(t, "bps: nilai non-numerik", int(nilai_num.isna().sum())),
        _baris(t, "bps: baris duplikat", int(bps.duplicated(kunci).sum())),
    ]
    hari_harapan = len(pd.date_range(nasa["tanggal"].min(), nasa["tanggal"].max()))
    per_wil = nasa.groupby("wilayah")["tanggal"].nunique()
    hasil += [
        _baris(t, "nasa: jumlah baris", len(nasa)),
        _baris(t, "nasa: hari per wilayah (terkecil) vs harapan", f"{per_wil.min()} dari {hari_harapan}"),
        _baris(t, "nasa: nilai -999 (data hilang)", int((nasa[C.PARAM_NASA] == -999).sum().sum())),
        _baris(t, "nasa: curah hujan negatif", int((nasa["PRECTOTCORR"] < 0).sum())),
        _baris(t, "nasa: kelembapan di luar 0-100", int(((nasa["RH2M"] < 0) | (nasa["RH2M"] > 100)).sum())),
    ]
    return hasil


def assess_ulang(gabungan: pd.DataFrame, cuaca_harian: pd.DataFrame):
    """Pemeriksaan setelah cleaning. Mengembalikan daftar hasil lulus/gagal."""
    t = "assessing_ulang"
    cek = {
        "tidak ada duplikat (wilayah, periode)": not gabungan.duplicated(["wilayah", "periode_str"]).any(),
        "jumlah wilayah = jumlah lokasi di konfigurasi": gabungan["wilayah"].nunique() == len(C.BPS_TABEL),
        "jumlah bulan sama di tiap wilayah": gabungan.groupby("wilayah").size().nunique() == 1,
        "inflasi umum/makanan (mtm) tidak kosong":
            not gabungan[["inflasi_umum_mtm", "inflasi_makanan_mtm"]].isna().any().any(),
        "cuaca bulanan tidak kosong":
            not gabungan[["curah_hujan_total", "suhu_rata", "kelembapan_rata"]].isna().any().any(),
        "curah hujan tidak negatif": bool((gabungan["curah_hujan_total"] >= 0).all()),
        "tidak ada nilai -999 tersisa": not (cuaca_harian[C.PARAM_NASA] == -999).any().any(),
    }
    return [_baris(t, k, "lulus" if v else "GAGAL", bool(v)) for k, v in cek.items()]


# ============================== CLEANING ==============================
def bersihkan_bps(bps: pd.DataFrame) -> pd.DataFrame:
    """Pisahkan baris Tahunan, saring kategori, ubah tipe, lebarkan per (wilayah, periode)."""
    b = bps.copy()
    b["vervar"] = b["vervar"].astype(str).str.strip()
    b["nilai"] = pd.to_numeric(b["nilai"], errors="coerce")
    b = b[b["turtahun"].isin(C.BULAN) & b["vervar"].isin(C.KATEGORI)].copy()
    b["kategori"] = b["vervar"].map(C.KATEGORI)
    b["periode"] = pd.to_datetime({"year": b["tahun"].astype(int),
                                   "month": b["turtahun"].map(C.BULAN), "day": 1})
    lebar = b.pivot_table(index=["wilayah", "periode"], columns=["kategori", "jenis"],
                          values="nilai", aggfunc="first")
    lebar.columns = [f"inflasi_{kat}_{jenis}" for kat, jenis in lebar.columns]
    lebar = lebar.reset_index()
    lebar["periode_str"] = lebar["periode"].dt.strftime("%Y-%m")
    return lebar


def bersihkan_nasa(nasa: pd.DataFrame):
    """-999 menjadi kosong; hitung ringkasan bulanan. Mengembalikan (harian, bulanan).

    Ringkasan bulanan hanya dibuat untuk bulan yang LENGKAP (semua hari ada datanya), supaya
    total curah hujan bulan yang baru berjalan tidak terhitung terlalu kecil.
    """
    n = nasa.copy()
    n[C.PARAM_NASA] = n[C.PARAM_NASA].mask(n[C.PARAM_NASA] == -999)
    n = n.sort_values(["wilayah", "tanggal"]).reset_index(drop=True)
    n["periode_str"] = n["tanggal"].dt.strftime("%Y-%m")
    n["hari_dlm_bulan"] = n["tanggal"].dt.days_in_month
    bulanan = (n.groupby(["wilayah", "periode_str"])
                 .agg(curah_hujan_total=("PRECTOTCORR", "sum"),
                      hari_hujan=("PRECTOTCORR", lambda s: int((s >= C.HARI_HUJAN_MM).sum())),
                      hujan_maks_harian=("PRECTOTCORR", "max"),
                      suhu_rata=("T2M", "mean"),
                      kelembapan_rata=("RH2M", "mean"),
                      hari_data=("PRECTOTCORR", "count"),
                      hari_dlm_bulan=("hari_dlm_bulan", "first"))
                 .reset_index())
    bulanan = bulanan[bulanan["hari_data"] == bulanan["hari_dlm_bulan"]]
    bulanan = bulanan.drop(columns=["hari_data", "hari_dlm_bulan"]).reset_index(drop=True)
    return n.drop(columns=["hari_dlm_bulan"]), bulanan


def gabung(inflasi: pd.DataFrame, cuaca_bulanan: pd.DataFrame) -> pd.DataFrame:
    return (inflasi.merge(cuaca_bulanan, on=["wilayah", "periode_str"], how="inner")
                   .sort_values(["wilayah", "periode_str"]).reset_index(drop=True))


# ============================== ANALISIS ==============================
CUACA = ["curah_hujan_total", "hari_hujan", "hujan_maks_harian", "suhu_rata", "kelembapan_rata"]
TARGET = "inflasi_makanan_mtm"


def r_kritis(n, t=2.04):
    """Batas |r| pada taraf 5% dua sisi (pendekatan)."""
    return t / np.sqrt(n - 2 + t ** 2)


def hitung_korelasi(df: pd.DataFrame) -> pd.DataFrame:
    hasil = []
    for wil, g in df.groupby("wilayah"):
        g = g.sort_values("periode_str")
        for c in CUACA:
            for lag in (0, 1, 2):
                ok = pd.concat([g[c].shift(lag), g[TARGET]], axis=1).dropna()
                if len(ok) < 10:
                    continue
                r = ok.iloc[:, 0].corr(ok.iloc[:, 1])
                hasil.append({"wilayah": wil, "cuaca": c, "lag_bulan": lag, "n": len(ok),
                              "pearson": round(float(r), 3),
                              "spearman": round(float(ok.rank().iloc[:, 0].corr(ok.rank().iloc[:, 1])), 3),
                              "melewati_ambang": bool(abs(r) > r_kritis(len(ok)))})
    return pd.DataFrame(hasil)
