"""Langkah database yang dipakai bersama oleh beberapa DAG."""
import pandas as pd

from . import db, olah


def transform_nasa_ke_gabungan(engine):
    """Bersihkan NASA dari schema raw, lalu gabungkan ulang dengan inflasi yang sudah ada."""
    raw = db.baca("nasa_harian", "raw", engine, parse_dates=["tanggal"])
    harian, bulanan = olah.bersihkan_nasa(raw)
    inflasi = db.baca("inflasi_bulanan", "bersih", engine, parse_dates=["periode"])
    gabungan = olah.gabung(inflasi, bulanan)
    hasil = [
        db.simpan(harian, "cuaca_harian", "bersih", engine),
        db.simpan(bulanan, "cuaca_bulanan", "bersih", engine),
        db.simpan(gabungan, "gabungan_bulanan", "bersih", engine),
    ]
    return "; ".join(hasil)


def assess_ulang(engine):
    """Pemeriksaan setelah cleaning; simpan laporan; gagalkan task bila ada yang tidak lolos."""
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


def korelasi(engine):
    gabungan = db.baca("gabungan_bulanan", "bersih", engine)
    return db.simpan(olah.hitung_korelasi(gabungan), "korelasi_cuaca_inflasi", "bersih", engine)
