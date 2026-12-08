import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st
from sqlalchemy import create_engine

st.set_page_config(page_title="Air, Sanitasi, dan Kesehatan", layout="wide")

LABEL = {
    "air_minum_layak": "Air minum layak (%)",
    "sanitasi_layak": "Sanitasi layak (%)",
    "keluhan_kesehatan": "Keluhan kesehatan (%)",
}


@st.cache_data(ttl=600)
def muat_data():
    engine = create_engine("postgresql+psycopg2://postgres:postgres@localhost:5432/btc_market")
    return pd.read_sql("SELECT * FROM bps_bersih", engine)


def tanya(no, teks):
    st.subheader(f"Pertanyaan {no}")
    st.write(teks)


def jawab(teks):
    st.info(teks)


def kekuatan(r):
    """Ubah angka korelasi jadi kata: kekuatan dan arah."""
    a = abs(r)
    kuat = ("sangat lemah" if a < 0.2 else "lemah" if a < 0.4 else
            "sedang" if a < 0.6 else "kuat" if a < 0.8 else "sangat kuat")
    arah = ("negatif (akses naik, keluhan cenderung turun)" if r < 0
            else "positif (akses naik, keluhan cenderung ikut naik)")
    return kuat, arah


df = muat_data()
prov = df[df["tingkat"] == "Provinsi"]
nas = df[df["tingkat"] == "Nasional"].sort_values("tahun")
tahun_awal, tahun_akhir = int(df["tahun"].min()), int(df["tahun"].max())

st.title("Akses Air Minum, Sanitasi, dan Keluhan Kesehatan Antar Provinsi")
st.caption("Sumber: BPS (Susenas), ditarik otomatis lewat Airflow, disimpan di PostgreSQL")

tahun = st.sidebar.selectbox("Tahun", sorted(df["tahun"].unique(), reverse=True))
st.sidebar.caption("Pilihan tahun berlaku untuk pertanyaan 1, 4, 5, dan 6. "
                   "Pertanyaan 2 dan 3 memakai seluruh rentang tahun.")

d = prov[prov["tahun"] == tahun]
n = nas[nas["tahun"] == tahun].iloc[0]

k1, k2, k3 = st.columns(3)
k1.metric("Air minum layak (nasional)", f"{n['air_minum_layak']:.2f}%")
k2.metric("Sanitasi layak (nasional)", f"{n['sanitasi_layak']:.2f}%")
k3.metric("Keluhan kesehatan (nasional)", f"{n['keluhan_kesehatan']:.2f}%")

tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
    "1. Tertinggi & terendah", "2. Tren nasional", "3. Paling membaik",
    "4. Keluhan kesehatan", "5. Hubungan", "6. Prioritas",
])

# ---------- Pertanyaan 1 ----------
with tab1:
    tanya(1, "Provinsi mana yang akses air minum layak dan sanitasi layaknya "
             "tertinggi dan terendah?")
    k = st.radio("Indikator", ["air_minum_layak", "sanitasi_layak"],
                 format_func=LABEL.get, horizontal=True, key="r1")
    ekstrem = pd.concat([d.nlargest(5, k), d.nsmallest(5, k)]).sort_values(k)
    fig = px.bar(ekstrem, x=k, y="provinsi", orientation="h", text=k,
                 labels={k: LABEL[k], "provinsi": ""},
                 title=f"5 tertinggi dan 5 terendah, {tahun}")
    fig.add_vline(x=n[k], line_dash="dash", annotation_text="Nasional")
    st.plotly_chart(fig)

    tinggi = d.loc[d[k].idxmax()]
    rendah = d.loc[d[k].idxmin()]
    di_bawah = int((d[k] < n[k]).sum())
    jawab(f"**Jawaban ({tahun}):** {LABEL[k]} tertinggi di {tinggi['provinsi']} "
          f"({tinggi[k]:.2f}%) dan terendah di {rendah['provinsi']} ({rendah[k]:.2f}%). "
          f"Nilai nasional {n[k]:.2f}%, dan {di_bawah} dari {len(d)} provinsi berada di bawahnya.")
    st.dataframe(
        ekstrem[["provinsi", k]].sort_values(k, ascending=False).rename(columns={k: LABEL[k]}),
        hide_index=True,
    )
    if tahun >= 2024:
        st.caption("Catatan: 2024 ke atas memuat 4 provinsi baru Papua yang baru berdiri.")

# ---------- Pertanyaan 2 ----------
with tab2:
    tanya(2, f"Bagaimana tren akses air minum layak dan sanitasi layak secara nasional "
             f"dari {tahun_awal} sampai {tahun_akhir}?")
    fig = px.line(nas, x="tahun", y=["air_minum_layak", "sanitasi_layak"], markers=True,
                  labels={"value": "Persen", "variable": "Indikator", "tahun": "Tahun"},
                  title="Tren nasional air minum layak dan sanitasi layak")
    st.plotly_chart(fig)

    awal, akhir = nas.iloc[0], nas.iloc[-1]
    kalimat = []
    for kk in ["air_minum_layak", "sanitasi_layak"]:
        kalimat.append(
            f"{LABEL[kk]} berubah dari {awal[kk]:.2f}% ({tahun_awal}) menjadi "
            f"{akhir[kk]:.2f}% ({tahun_akhir}), selisih {akhir[kk] - awal[kk]:+.2f} poin persen."
        )
    jawab("**Jawaban:** " + " ".join(kalimat))
    st.dataframe(
        nas[["tahun", "air_minum_layak", "sanitasi_layak", "keluhan_kesehatan"]]
        .rename(columns=LABEL),
        hide_index=True,
    )

# ---------- Pertanyaan 3 ----------
with tab3:
    tanya(3, f"Provinsi mana yang paling banyak membaik sejak {tahun_awal}? "
             "(hanya provinsi yang punya data di tahun awal dan akhir)")
    k = st.radio("Indikator", ["air_minum_layak", "sanitasi_layak"],
                 format_func=LABEL.get, horizontal=True, key="r3")
    p = prov.pivot(index="provinsi", columns="tahun", values=k)[[tahun_awal, tahun_akhir]].dropna()
    p["perubahan"] = p[tahun_akhir] - p[tahun_awal]
    p = p.sort_values("perubahan", ascending=False).reset_index()

    fig = px.bar(p.head(10).sort_values("perubahan"), x="perubahan", y="provinsi",
                 orientation="h", text="perubahan",
                 labels={"perubahan": "Kenaikan (poin persen)", "provinsi": ""},
                 title=f"10 provinsi paling membaik, {tahun_awal} sampai {tahun_akhir}")
    st.plotly_chart(fig)

    teratas = ", ".join(f"{r.provinsi} ({r.perubahan:+.2f} poin)" for r in p.head(3).itertuples())
    turun = int((p["perubahan"] < 0).sum())
    jawab(f"**Jawaban ({LABEL[k]}):** tiga provinsi yang paling membaik adalah {teratas}. "
          f"Dari {len(p)} provinsi yang punya data lengkap, {turun} provinsi justru turun.")
    st.dataframe(
        p.head(10).rename(columns={tahun_awal: str(tahun_awal), tahun_akhir: str(tahun_akhir)}),
        hide_index=True,
    )

# ---------- Pertanyaan 4 ----------
with tab4:
    tanya(4, "Provinsi mana yang keluhan kesehatannya tertinggi dan terendah, "
             "dan bagaimana sebarannya?")
    k = "keluhan_kesehatan"
    ekstrem = pd.concat([d.nlargest(5, k), d.nsmallest(5, k)]).sort_values(k)
    kiri, kanan = st.columns(2)
    fig1 = px.bar(ekstrem, x=k, y="provinsi", orientation="h", text=k,
                  labels={k: LABEL[k], "provinsi": ""},
                  title=f"5 tertinggi dan 5 terendah, {tahun}")
    fig1.add_vline(x=n[k], line_dash="dash", annotation_text="Nasional")
    kiri.plotly_chart(fig1)
    fig2 = px.histogram(d, x=k, nbins=10, labels={k: LABEL[k]},
                        title="Sebaran keluhan kesehatan antar provinsi")
    kanan.plotly_chart(fig2)

    tinggi = d.loc[d[k].idxmax()]
    rendah = d.loc[d[k].idxmin()]
    jawab(f"**Jawaban ({tahun}):** keluhan kesehatan tertinggi di {tinggi['provinsi']} "
          f"({tinggi[k]:.2f}%) dan terendah di {rendah['provinsi']} ({rendah[k]:.2f}%), "
          f"selisih {tinggi[k] - rendah[k]:.2f} poin. Rata-rata antar provinsi "
          f"{d[k].mean():.2f}%, nilai nasional {n[k]:.2f}%.")
    st.dataframe(
        ekstrem[["provinsi", k]].sort_values(k, ascending=False).rename(columns={k: LABEL[k]}),
        hide_index=True,
    )

# ---------- Pertanyaan 5 ----------
with tab5:
    tanya(5, "Seberapa kuat hubungan akses air minum dan sanitasi dengan keluhan "
             "kesehatan antar provinsi?")
    k = st.radio("Tampilkan grafik untuk", ["air_minum_layak", "sanitasi_layak"],
                 format_func=LABEL.get, horizontal=True, key="r5")
    fig = px.scatter(d, x=k, y="keluhan_kesehatan", hover_name="provinsi",
                     labels={k: LABEL[k], "keluhan_kesehatan": LABEL["keluhan_kesehatan"]},
                     title=f"{LABEL[k]} vs keluhan kesehatan, {tahun}")
    koef = np.polyfit(d[k], d["keluhan_kesehatan"], 1)
    xs = np.linspace(d[k].min(), d[k].max(), 50)
    fig.add_scatter(x=xs, y=np.polyval(koef, xs), mode="lines", name="garis tren")
    st.plotly_chart(fig)

    baris, kalimat = [], []
    for kk in ["air_minum_layak", "sanitasi_layak"]:
        r = d[[kk, "keluhan_kesehatan"]].corr().iloc[0, 1]
        kuat, arah = kekuatan(r)
        baris.append({"Pasangan": f"{LABEL[kk]} vs keluhan kesehatan",
                      "Korelasi (r)": round(r, 2), "Kekuatan": kuat, "Arah": arah})
        kalimat.append(f"{LABEL[kk]} dengan keluhan kesehatan berkorelasi {kuat} (r = {r:.2f}), "
                       f"arahnya {arah}.")
    jawab(f"**Jawaban ({tahun}):** " + " ".join(kalimat))
    st.dataframe(pd.DataFrame(baris), hide_index=True)
    st.caption("Korelasi hanya menunjukkan hubungan antar angka, bukan sebab-akibat.")

# ---------- Pertanyaan 6 ----------
with tab6:
    tanya(6, "Provinsi mana yang perlu jadi prioritas intervensi, yaitu akses air minum "
             "dan sanitasi di bawah nasional tetapi keluhan kesehatan di atas nasional?")
    d = d.copy()
    d["prioritas"] = (
        (d["air_minum_layak"] < n["air_minum_layak"])
        & (d["sanitasi_layak"] < n["sanitasi_layak"])
        & (d["keluhan_kesehatan"] > n["keluhan_kesehatan"])
    )
    fig = px.scatter(d, x="sanitasi_layak", y="keluhan_kesehatan", color="prioritas",
                     hover_name="provinsi", labels=LABEL,
                     title="Sanitasi layak vs keluhan kesehatan")
    fig.add_vline(x=n["sanitasi_layak"], line_dash="dash")
    fig.add_hline(y=n["keluhan_kesehatan"], line_dash="dash")
    st.plotly_chart(fig)

    hasil = d[d["prioritas"]].sort_values("keluhan_kesehatan", ascending=False)
    if len(hasil) > 0:
        jawab(f"**Jawaban ({tahun}):** {len(hasil)} provinsi jadi prioritas: "
              f"{', '.join(hasil['provinsi'])}. Ketiganya memenuhi syarat: air minum dan "
              "sanitasi di bawah nilai nasional, keluhan kesehatan di atas nilai nasional.")
        st.dataframe(
            hasil[["provinsi", "air_minum_layak", "sanitasi_layak", "keluhan_kesehatan"]]
            .rename(columns=LABEL),
            hide_index=True,
        )
    else:
        jawab(f"**Jawaban ({tahun}):** tidak ada provinsi yang memenuhi ketiga syarat di tahun ini.")