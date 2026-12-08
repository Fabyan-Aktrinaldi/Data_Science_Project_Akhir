"""Extract + parse data inflasi BPS WebAPI."""
import json
import re
import time
from datetime import date
from pathlib import Path

import pandas as pd
import requests

from . import config as C


def minta(url):
    """GET dengan retry kalau kena 429. Mengembalikan JSON."""
    for percobaan in range(1, 6):
        resp = requests.get(url, timeout=30)
        if resp.status_code == 429:
            time.sleep(10 * percobaan)
            continue
        data = resp.json()
        if resp.status_code != 200 or data.get("status") != "OK":
            raise RuntimeError(f"Gagal ({resp.status_code}): {data.get('message', data)}")
        return data
    raise RuntimeError("Tetap 429 setelah 5 percobaan")


def unduh(key, raw_dir=None, tahun_akhir=None):
    """Tarik semua tabel inflasi per tahun; simpan JSON mentah (snapshot baru menggantikan yang lama)."""
    folder = Path(raw_dir or C.RAW_DIR) / "bps"
    folder.mkdir(parents=True, exist_ok=True)
    for f in folder.glob("var_*.json"):
        f.unlink()

    tahun_akhir = tahun_akhir or date.today().year
    tersimpan, kosong = 0, []
    for wil, tabel in C.BPS_TABEL.items():
        for jenis, vid in tabel.items():
            for th in range(C.BPS_TAHUN_MULAI, tahun_akhir + 1):
                url = (f"{C.BPS_BASE}/list/model/data/lang/ind/domain/{C.BPS_DOMAIN}"
                       f"/var/{vid}/th/{th - 1900}/key/{key}/")
                js = minta(url)
                if not js.get("datacontent"):
                    kosong.append(f"{vid}/{th}")
                    continue
                (folder / f"var_{vid}_{th}.json").write_text(
                    json.dumps(js, ensure_ascii=False), encoding="utf-8")
                tersimpan += 1
                time.sleep(1.0)
    return f"BPS: {tersimpan} file tersimpan; kosong: {kosong or 'tidak ada'}"


def _peta(lst):
    return {str(x["val"]): x["label"] for x in (lst or [])}


def parse(raw_dir=None):
    """Ubah JSON mentah menjadi tabel panjang (satu baris per nilai). Belum dibersihkan."""
    folder = Path(raw_dir or C.RAW_DIR) / "bps"
    per_var = {}
    for f in sorted(folder.glob("var_*_*.json")):
        _, vid, _th = f.stem.split("_")
        if int(vid) in C.ID_KE_WILAYAH:
            per_var.setdefault(int(vid), []).append(json.loads(f.read_text(encoding="utf-8")))

    baris, gagal = [], 0
    for vid, daftar in per_var.items():
        label_gabungan = {}
        for js in daftar:
            for k, v in _peta(js.get("vervar")).items():
                label_gabungan.setdefault(k, v)
        pola = re.compile(rf"^(\d+?){vid}(\d+?)(1\d{{2}})(\d{{1,2}})$")
        wil, jenis = C.ID_KE_WILAYAH[vid]

        for js in daftar:
            m_v = {**label_gabungan, **_peta(js.get("vervar"))}
            m_tv, m_t, m_tt = _peta(js.get("turvar")), _peta(js.get("tahun")), _peta(js.get("turtahun"))
            judul = (js.get("var") or [{}])[0].get("label", "")
            isi = js.get("datacontent")
            isi = isi if isinstance(isi, dict) else {}
            for kunci, nilai in isi.items():
                m = pola.match(kunci)
                if not m:
                    gagal += 1
                    continue
                v, tv, t, tt = m.groups()
                baris.append({
                    "wilayah": wil, "jenis": jenis, "var_id": vid, "judul": judul,
                    "vervar": m_v.get(v, f"(tanpa label, kode={v})"),
                    "turvar": m_tv.get(tv, tv), "tahun": m_t.get(t, t),
                    "turtahun": m_tt.get(tt, tt), "nilai": nilai,
                })
    if gagal:
        raise RuntimeError(f"{gagal} kunci datacontent gagal diurai; struktur BPS mungkin berubah")
    df = pd.DataFrame(baris)
    if df.empty:
        raise RuntimeError("Tidak ada data BPS yang terbaca; cek folder data mentah")
    df["nilai"] = df["nilai"].astype(str)   # simpan apa adanya (teks); dikonversi saat cleaning
    return df
