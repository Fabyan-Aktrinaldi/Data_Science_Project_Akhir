# Analisis Keterkaitan Variabilitas Cuaca dengan Inflasi Pangan di Sulawesi Tenggara

Proyek Data Science (tema SDGs) yang mengumpulkan data dari tiga sumber resmi lewat **Apache Airflow (Astro)**, menyimpannya di **PostgreSQL**, lalu menganalisisnya di notebook dan menampilkannya di **Metabase**.

**Wilayah studi:** Kota Kendari, Kota Baubau, Kabupaten Konawe, dan Kabupaten Kolaka.

## Alur

```
BPS WebAPI ─┐
NASA POWER ─┼─> Airflow (ETL) ─> PostgreSQL (schema raw, bersih) ─┬─> Metabase (dashboard)
BMKG API ───┘                                                      └─> Notebook analisis
```

Tahapan data: Gathering → Assessing → Cleaning → Assessing ulang.

## Sumber data

| Sumber | Isi | Cakupan |
|---|---|---|
| [BPS WebAPI](https://webapi.bps.go.id) | Inflasi (IHK 2022=100), umum dan kelompok makanan, MtM dan YoY | 2024 sampai sekarang, 4 wilayah |
| [NASA POWER](https://power.larc.nasa.gov) | Cuaca harian: suhu (T2M), kelembapan (RH2M), curah hujan (PRECTOTCORR) | Sejak 1 Januari 2024 |
| [BMKG](https://api.bmkg.go.id) | Prakiraan cuaca per 3 jam, diarsipkan tiap 6 jam | Sejak 24 November 2026 |

Catatan: API BMKG hanya memberi prakiraan ke depan, bukan data historis. Folder `include/data_sultra/bmkg/` berisi arsip hasil pengambilan DAG dan tidak bisa diunduh ulang, jadi jangan dihapus.

## DAG

| DAG | Jadwal | Fungsi |
|---|---|---|
| `sultra_bulanan` | Tanggal 3 tiap bulan, 02.00 UTC | ETL inflasi BPS dan cuaca NASA ke database |
| `sultra_nasa_mingguan` | Tiap Senin, 03.00 UTC | Memperbarui cuaca harian NASA (jeda 3 hari karena NASA tertinggal beberapa hari) |
| `sultra_bmkg` | Tiap 6 jam | Mengarsipkan prakiraan cuaca BMKG |
| `bps_air_sanitasi_kesehatan` | Manual | Data air minum, sanitasi, dan keluhan kesehatan (BPS) |
| `btc_pipeline` | Tiap 5 menit | Latihan di kelas (data BTC), bukan bagian analisis utama |

## Struktur folder

```
dags/                 DAG Airflow
include/sultra/       Modul Python (config, bps, nasa, bmkg, olah, db, tugas)
include/data_sultra/  Data mentah hasil extract (BPS, NASA, arsip BMKG)
sql/                  Setup database dan query Metabase
notebooks/            Notebook analisis akhir
explorasi/            Skrip eksplorasi variabel BPS
dashboard/            Dashboard Streamlit (air, sanitasi, kesehatan)
```

## Cara menjalankan

**Prasyarat:** Docker Desktop, [Astro CLI](https://www.astronomer.io/docs/astro/cli/install-cli), Visual Studio Code.

1. Salin `.env.example` menjadi `.env`, lalu isi `BPS_API_KEY` dengan API key milikmu dari [webapi.bps.go.id](https://webapi.bps.go.id).
2. Jalankan Airflow:
   ```bash
   astro dev start
   ```
   Airflow UI: http://localhost:8080
3. Buat database proyek: jalankan `sql/00_setup_db.sql` (Langkah A di database `postgres`, lalu Langkah B di database `sultra_inflasi`).
4. Buat Airflow Connection bernama `postgres_sultra` yang mengarah ke database `sultra_inflasi` (Admin → Connections).
5. Aktifkan dan jalankan DAG `sultra_bulanan`, `sultra_bmkg`, dan `sultra_nasa_mingguan` dari Airflow UI.
6. Buka notebook `notebooks/analisis_inflasi_cuaca_sultra_final_v5.ipynb` dan jalankan selnya berurutan.

Setelah DAG berjalan, tabel gabungan `bersih.gabungan_bulanan` berisi 136 baris (4 wilayah, bulan lengkap).

## Catatan

- Hasil pertanyaan 6 (cuaca BMKG vs NASA) memakai sampel beberapa hari, jadi merupakan hasil awal untuk menunjukkan metode, bukan kesimpulan.
- Password pada `sql/00_setup_db.sql` hanya untuk database lokal.
- File `.env` tidak di-commit. Jangan pernah membagikan API key.