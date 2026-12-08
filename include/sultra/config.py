"""Konfigurasi proyek: Analisis Keterkaitan Variabilitas Cuaca dengan Inflasi Pangan di Sulawesi Tenggara."""
import os

# Folder data mentah (di dalam container Astro; ter-mount ke folder include/ di komputermu)
RAW_DIR = os.getenv("SULTRA_RAW_DIR", "/usr/local/airflow/include/data_sultra")

# Koneksi Airflow ke database proyek ini (didefinisikan lewat .env, lihat ENV_TAMBAHAN.txt)
CONN_ID = "postgres_sultra"
SCHEMA_RAW = "raw"
SCHEMA_BERSIH = "bersih"

# ---------------- BPS WebAPI ----------------
BPS_BASE = "https://webapi.bps.go.id/v1/api"
BPS_DOMAIN = "7400"          # Provinsi Sulawesi Tenggara
BPS_TAHUN_MULAI = 2024       # seri inflasi 2022=100 baru tersedia mulai 2024
# Tabel inflasi (2022=100) per wilayah: MtM = bulan ke bulan, YoY = tahun ke tahun
BPS_TABEL = {
    "Kendari": {"mtm": 595, "yoy": 599},
    "Baubau":  {"mtm": 606, "yoy": 600},
    "Konawe":  {"mtm": 607, "yoy": 601},
    "Kolaka":  {"mtm": 608, "yoy": 605},
}
ID_KE_WILAYAH = {vid: (wil, jenis) for wil, t in BPS_TABEL.items() for jenis, vid in t.items()}
KATEGORI = {"0. UMUM": "umum", "011. Makanan": "makanan"}
BULAN = {"Januari": 1, "Februari": 2, "Maret": 3, "April": 4, "Mei": 5, "Juni": 6, "Juli": 7,
         "Agustus": 8, "September": 9, "Oktober": 10, "November": 11, "Desember": 12}

# ---------------- NASA POWER ----------------
NASA_URL = "https://power.larc.nasa.gov/api/temporal/daily/point"
NASA_MULAI = "20240101"
PARAM_NASA = ["T2M", "RH2M", "PRECTOTCORR"]
# Koordinat perkiraan pusat wilayah (lihat hasil cari_adm4.py: jaraknya 0,5 sampai 4 km dari titik BMKG)
LOKASI = {
    "Kendari": (-3.97, 122.51),
    "Baubau":  (-5.47, 122.62),
    "Konawe":  (-3.93, 122.08),
    "Kolaka":  (-4.05, 121.60),
}
HARI_HUJAN_MM = 1.0          # ambang hari hujan (asumsi)
NASA_JEDA_HARI = 3           # NASA tertinggal 2 sampai 7 hari; kode otomatis mundur bila tanggal akhir ditolak

# ---------------- BMKG ----------------
BMKG_URL = "https://api.bmkg.go.id/publik/prakiraan-cuaca"
ADM4 = {
    "Kendari": "74.71.01.1005",   # Mandonga
    "Baubau":  "74.72.02.1004",   # Wangkanapi, Wolio
    "Konawe":  "74.02.01.1001",   # Lambuya
    "Kolaka":  "74.01.04.1001",   # Lamokato
}
PROVINSI_SEHARUSNYA = "Sulawesi Tenggara"
