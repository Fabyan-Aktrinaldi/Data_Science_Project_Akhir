-- =====================================================================
-- QUERY DASHBOARD METABASE: Inflasi Pangan dan Cuaca Sulawesi Tenggara
-- Database di Metabase: sultra_inflasi (schema bersih)
-- Cara pakai: Baru -> Kueri SQL -> pilih database -> tempel SATU blok query
--             -> jalankan -> atur visualisasi -> Simpan.
-- Bagian [[ ... ]] adalah filter opsional Metabase (variabel {{wilayah}}).
-- Sumber data: BPS, NASA POWER, BMKG.
-- =====================================================================


-- ---------- Q1a. Tren inflasi makanan bulanan (MtM) ----------
-- Visualisasi: Garis | X = periode | Y = inflasi_makanan_mtm | Series = wilayah
SELECT periode, wilayah, inflasi_makanan_mtm
FROM bersih.gabungan_bulanan
WHERE 1 = 1
  [[AND wilayah = {{wilayah}}]]
ORDER BY periode, wilayah;


-- ---------- Q1b. Tren inflasi makanan tahunan (YoY) ----------
-- Visualisasi: Garis | X = periode | Y = inflasi_makanan_yoy | Series = wilayah
SELECT periode, wilayah, inflasi_makanan_yoy
FROM bersih.gabungan_bulanan
WHERE 1 = 1
  [[AND wilayah = {{wilayah}}]]
ORDER BY periode, wilayah;


-- ---------- Q1c. Tiga bulan inflasi makanan tertinggi per wilayah ----------
-- Visualisasi: Tabel
SELECT wilayah, periode_str AS bulan, inflasi_makanan_mtm AS inflasi_makanan_persen
FROM (
  SELECT *, ROW_NUMBER() OVER (PARTITION BY wilayah ORDER BY inflasi_makanan_mtm DESC) AS urutan
  FROM bersih.gabungan_bulanan
) t
WHERE urutan <= 3
ORDER BY wilayah, urutan;


-- ---------- Q2a. Pola curah hujan menurut bulan kalender ----------
-- Visualisasi: Garis | X = bulan | Y = rata_curah_hujan_mm | Series = wilayah
SELECT EXTRACT(MONTH FROM periode)::int AS bulan,
       wilayah,
       ROUND(AVG(curah_hujan_total)::numeric, 1) AS rata_curah_hujan_mm
FROM bersih.gabungan_bulanan
WHERE 1 = 1
  [[AND wilayah = {{wilayah}}]]
GROUP BY 1, 2
ORDER BY 1, 2;


-- ---------- Q2b. Rata-rata suhu dan kelembapan per wilayah ----------
-- Visualisasi: Tabel atau Batang
SELECT wilayah,
       ROUND(AVG(suhu_rata)::numeric, 2)       AS suhu_rata_celsius,
       ROUND(AVG(kelembapan_rata)::numeric, 1) AS kelembapan_rata_persen
FROM bersih.gabungan_bulanan
GROUP BY wilayah
ORDER BY wilayah;


-- ---------- Q2c. Curah hujan bulanan sepanjang waktu ----------
-- Visualisasi: Batang | X = periode | Y = curah_hujan_total | Series = wilayah
SELECT periode, wilayah, curah_hujan_total
FROM bersih.gabungan_bulanan
WHERE 1 = 1
  [[AND wilayah = {{wilayah}}]]
ORDER BY periode, wilayah;


-- ---------- Q3a. Korelasi cuaca dengan inflasi makanan (urut terkuat) ----------
-- Visualisasi: Tabel
SELECT wilayah, cuaca, lag_bulan, n, pearson, spearman, melewati_ambang
FROM bersih.korelasi_cuaca_inflasi
ORDER BY ABS(pearson) DESC;


-- ---------- Q3b. Peta korelasi (kombinasi cuaca x wilayah) ----------
-- Visualisasi: Tabel Pivot | Baris = kombinasi | Kolom = wilayah | Nilai = pearson
SELECT cuaca || ' (lag ' || lag_bulan || ')' AS kombinasi,
       wilayah,
       pearson
FROM bersih.korelasi_cuaca_inflasi
ORDER BY 1, 2;


-- ---------- Q4. Variasi cuaca antarwilayah ----------
-- Visualisasi: Tabel atau Batang
SELECT wilayah,
       ROUND(AVG(curah_hujan_total)::numeric, 1)  AS hujan_rata_mm,
       ROUND((STDDEV_SAMP(curah_hujan_total) / NULLIF(AVG(curah_hujan_total), 0))::numeric, 3)
                                                   AS koefisien_variasi_hujan,
       ROUND(MAX(hujan_maks_harian)::numeric, 1)   AS hujan_harian_maks_mm,
       ROUND(STDDEV_SAMP(suhu_rata)::numeric, 3)   AS simpangan_baku_suhu
FROM bersih.gabungan_bulanan
GROUP BY wilayah
ORDER BY koefisien_variasi_hujan DESC;


-- ---------- Q5. Hujan ekstrem dan inflasi makanan bulan berikutnya ----------
-- Visualisasi: Batang | X = kondisi_hujan | Y = rata_inflasi_bulan_depan
-- Kondisi dihitung per wilayah: basah = 25% bulan terbasah, kering = 25% bulan terkering.
WITH d AS (
  SELECT wilayah, periode, curah_hujan_total,
         LEAD(inflasi_makanan_mtm) OVER (PARTITION BY wilayah ORDER BY periode) AS inflasi_bulan_depan,
         PERCENT_RANK() OVER (PARTITION BY wilayah ORDER BY curah_hujan_total) AS peringkat
  FROM bersih.gabungan_bulanan
)
SELECT CASE WHEN peringkat >= 0.75 THEN 'basah (kuartil atas)'
            WHEN peringkat <= 0.25 THEN 'kering (kuartil bawah)'
            ELSE 'normal' END                              AS kondisi_hujan,
       COUNT(inflasi_bulan_depan)                          AS jumlah_bulan,
       ROUND(AVG(inflasi_bulan_depan)::numeric, 3)         AS rata_inflasi_bulan_depan
FROM d
WHERE inflasi_bulan_depan IS NOT NULL
GROUP BY 1
ORDER BY 1;


-- ---------- Q6. Status pengumpulan prakiraan BMKG (perbandingan menunggu data) ----------
-- Visualisasi: Tabel
SELECT wilayah,
       COUNT(*)           AS baris_prakiraan,
       MIN(analysis_date) AS prakiraan_pertama,
       MAX(analysis_date) AS prakiraan_terakhir
FROM bersih.bmkg_prakiraan
GROUP BY wilayah
ORDER BY wilayah;


-- ---------- K1. Laporan assessing (bukti kualitas data) ----------
-- Visualisasi: Tabel
SELECT waktu, tahap, pemeriksaan, nilai, lulus
FROM bersih.laporan_assessing
ORDER BY waktu DESC, tahap, pemeriksaan;