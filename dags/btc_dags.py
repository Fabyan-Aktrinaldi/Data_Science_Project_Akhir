from datetime import datetime
import glob
import os

import pandas as pd
from airflow.sdk import dag, task
from airflow.providers.mysql.hooks.mysql import MySqlHook
from airflow.providers.postgres.hooks.postgres import PostgresHook
from sqlalchemy import create_engine

try:
    from airflow.sdk.exceptions import AirflowSkipException
except ImportError:
    from airflow.exceptions import AirflowSkipException

DATA_DIR = "/usr/local/airflow/include/data_masuk"
GABUNGAN_PATH = "/usr/local/airflow/include/BTC-USD-gabungan.csv"
CLEAN_PATH = "/usr/local/airflow/include/BTC-USD-clean.csv"
KOLOM = ["Date", "Open", "High", "Low", "Close", "Volume"]


@dag(
    dag_id="btc_pipeline",
    start_date=datetime(2026, 10, 1),
    schedule="*/5 * * * *",
    catchup=False,
    max_active_runs=1,
    tags=["latihan"],
)
def btc_pipeline():

    @task
    def extract():
        files = sorted(glob.glob(os.path.join(DATA_DIR, "*.csv")))
        if not files:
            raise AirflowSkipException("Tidak ada file CSV di data_masuk")

        print(f"Ditemukan {len(files)} file: {files}")

        list_df = []
        for f in files:
            df_f = pd.read_csv(f)
            df_f.columns = df_f.columns.str.strip()

            kolom_hilang = [k for k in KOLOM if k not in df_f.columns]
            if kolom_hilang:
                print(
                    f"PERINGATAN: {f} dilewati. "
                    f"Kolom hilang: {kolom_hilang}. "
                    f"Kolom yang terbaca: {list(df_f.columns)}"
                )
                continue

            print(f"{f}: {len(df_f)} baris")
            list_df.append(df_f[KOLOM])

        if not list_df:
            raise ValueError("Tidak ada file dengan kolom yang sesuai")

        df = pd.concat(list_df, ignore_index=True)
        print(f"Total baris sebelum dibersihkan: {len(df)}")

        df["Date"] = pd.to_datetime(df["Date"], utc=True)
        df = df.drop_duplicates(subset="Date", keep="last")
        df = df.sort_values("Date").reset_index(drop=True)

        print(f"Total baris setelah hapus duplikat: {len(df)}")
        print(df.shape)
        print(df.head())

        df.to_csv(GABUNGAN_PATH, index=False)
        return GABUNGAN_PATH

    @task
    def transform(path):
        df = pd.read_csv(path)
        df["Date"] = pd.to_datetime(df["Date"], utc=True)

        sebelum = len(df)
        df = df.dropna()
        print(f"Baris dibuang karena kosong: {sebelum - len(df)}")

        if df.empty:
            raise ValueError("Data kosong setelah dibersihkan, cek file di data_masuk")

        df["MA7"] = df["Close"].rolling(7).mean()
        df.to_csv(CLEAN_PATH, index=False)
        print(f"Data bersih disimpan, jumlah baris: {len(df)}")
        return CLEAN_PATH

    @task
    def load(path):
        df = pd.read_csv(path)
        idx = df["Close"].idxmax()
        print(f"Jumlah data: {len(df)}")
        print(f"Tanggal terbaru: {df['Date'].iloc[-1]}")
        print(f"Close tertinggi: {df.loc[idx, 'Close']}")
        print(f"Terjadi pada: {df.loc[idx, 'Date']}")

    @task
    def simpan_mysql(path):
        df = pd.read_csv(path)
        df["Date"] = pd.to_datetime(df["Date"], utc=True).dt.tz_localize(None)

        hook = MySqlHook(mysql_conn_id="mysql_btc")
        engine = create_engine(hook.get_uri())
        df.to_sql("btc_harian", engine, if_exists="replace", index=False)
        print(f"{len(df)} baris disimpan ke MySQL, tabel btc_harian")

    @task
    def simpan_postgres(path):
        df = pd.read_csv(path)
        df["Date"] = pd.to_datetime(df["Date"], utc=True).dt.tz_localize(None)

        hook = PostgresHook(postgres_conn_id="postgres_btc")
        uri = hook.get_uri().replace("postgres://", "postgresql://", 1)
        engine = create_engine(uri)
        df.to_sql("btc_prices", engine, if_exists="replace", index=False)
        print(f"{len(df)} baris disimpan ke Postgres, tabel btc_prices")

    bersih = transform(extract())
    load(bersih)
    simpan_mysql(bersih)
    simpan_postgres(bersih)


btc_pipeline()