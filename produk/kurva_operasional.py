# -*- coding: utf-8 -*-
"""Kurva recall vs beban alarm -- dihitung out-of-fold, bukan in-sample.

Ini angka terpenting bagi pengguna: "kalau saya pasang ambang X, berapa kejadian
yang tertangkap dan berapa kabupaten yang harus saya verifikasi tiap hari?"

Menghitungnya dengan model yang sudah melihat kabupaten tersebut saat latih akan
melebih-lebihkan recall. Karena itu prediksi diambil dari GroupKFold per
kabupaten: skor tiap kabupaten selalu berasal dari model yang belum pernah
melihat kabupaten itu. Ini konsisten dengan protokol evaluasi di makalah.

JEBAKAN YANG SEMPAT KAMI MASUKI. Versi pertama skrip ini memetakan skor
out-of-fold ke kuantil referensi milik model PRODUKSI. Hasilnya recall 0% pada
semua ambang operasional -- dan itu artefak, bukan temuan. Model out-of-fold
memberi peluang yang sistematis lebih rendah untuk kabupaten yang belum pernah
dilihatnya, sehingga seluruh indeks tertekan ke bawah saat dipetakan lewat
kuantil model yang sudah melihat semuanya. Membandingkan dua distribusi yang
berbeda seperti itu tidak sah.

Perbaikannya: ambang dan beban diturunkan dari skor NEGATIF out-of-fold itu
sendiri. Negatif di kab_samples_A dibangkitkan acak seragam atas kabupaten dan
hari -- konstruksinya identik dengan distribusi referensi -- sehingga kuantilnya
adalah acuan yang sah untuk model out-of-fold. Recall dan beban kini berasal
dari satu distribusi yang sama.

DUA KEBIJAKAN ALARM, BUKAN SATU. Pertanyaan "berapa kejadian tertangkap kalau
sanggup memverifikasi N kabupaten per hari" punya dua jawaban sah, tergantung
kebijakan yang dipakai:

  AMBANG TETAP  -- picu bila indeks melewati nilai tetap. Rata-rata N kabupaten
                   per hari, tapi nol di hari kering dan lebih banyak di hari
                   ekstrem. Tidak ada kelelahan alarm; kapasitas menganggur saat
                   tenang.
  TOP-N HARIAN  -- selalu verifikasi N kabupaten berperingkat teratas hari itu.
                   Kapasitas selalu terpakai penuh dan recall lebih tinggi, tapi
                   sistem berbunyi setiap hari sepanjang tahun termasuk saat
                   seluruh Indonesia kering.

Keduanya dihitung di sini dan dilaporkan berdampingan. Memilih salah satu lalu
menyebutnya "recall sistem" akan menyesatkan, karena selisihnya besar.
"""
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
# Akar dicari dengan menaiki direktori sampai menemukan penandanya, bukan
# dengan satu dirname() tetap: skrip ini pernah berada satu tingkat lebih
# dangkal, dan dirname() diam-diam menunjuk folder induk yang salah.
_PROJ = _HERE
while not _os.path.isdir(_os.path.join(_PROJ, "produk")):
    _naik = _os.path.dirname(_PROJ)
    if _naik == _PROJ:
        raise SystemExit(f"Akar proyek tidak ditemukan di atas {_HERE}.")
    _PROJ = _naik

import json
import warnings

import sys

sys.path.insert(0, _HERE)

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import GroupKFold
import lightgbm as lgb

import hujan_fitur

warnings.filterwarnings("ignore")
ROOT = _os.path.join(_PROJ, "data")
BUNDEL = _os.path.join(_HERE, "bundel")
SEED = 42

cfg = json.load(open(_os.path.join(BUNDEL, "konfig.json")))
kuantil = np.load(_os.path.join(BUNDEL, "kuantil_referensi.npy"))
FEAT = cfg["FEAT"]

# Set fitur penuh (18 kolom hujan), sama dengan yang dilatih bangun_bundel.py.
df = pd.read_csv(_os.path.join(ROOT, "kab_samples_lengkap_A.csv"))
X = df[FEAT].values.astype(np.float32)
y = df.y.values
grup = df.kode.values
print(f"{len(df)} sampel, {int(y.sum())} positif, {df.kode.nunique()} kabupaten")

oof = np.full(len(df), np.nan)
fold_of_kab, models = {}, {}
for i, (tr, te) in enumerate(GroupKFold(n_splits=5).split(X, y, grup), 1):
    rf = RandomForestClassifier(n_estimators=500, min_samples_leaf=3,
                                class_weight="balanced_subsample",
                                random_state=SEED, n_jobs=-1).fit(X[tr], y[tr])
    gb = lgb.LGBMClassifier(objective="binary", is_unbalance=True, verbose=-1,
                            num_leaves=15, min_child_samples=20, learning_rate=0.05,
                            n_estimators=400, subsample=0.8, subsample_freq=1,
                            colsample_bytree=0.8, random_state=SEED,
                            n_jobs=-1).fit(X[tr], y[tr])
    oof[te] = (rf.predict_proba(X[te])[:, 1] + gb.predict_proba(X[te])[:, 1]) / 2
    models[i] = (rf, gb)
    for kd in np.unique(grup[te]):
        fold_of_kab[kd] = i
    print(f"  lipatan {i}/5 selesai", flush=True)

p_pos, p_neg = oof[y == 1], oof[y == 0]
n_kab = cfg["n_kabupaten"]
print(f"\nskor OOF: positif median {np.median(p_pos):.4f}, "
      f"negatif median {np.median(p_neg):.4f}, negatif p99 {np.quantile(p_neg, 0.99):.4f}")

rows = []
for q in np.concatenate([np.arange(0.90, 0.999, 0.002), [0.999, 0.9995]]):
    amb = float(np.quantile(p_neg, q))
    rows.append({
        "kuantil": q,
        "ambang_p": amb,
        "kab_per_hari": (1 - q) * n_kab,
        "recall": float((p_pos >= amb).mean()),
        "n_tertangkap": int((p_pos >= amb).sum()),
        "n_positif": int(len(p_pos)),
    })
kur = pd.DataFrame(rows)
kur.to_csv(_os.path.join(BUNDEL, "kurva_operasional.csv"), index=False)

# ------------------------------------------- kebijakan kedua: top-N harian
# Untuk tiap hari yang punya longsor, skor SELURUH 519 kabupaten dengan model
# lipatan masing-masing kabupaten (sehingga tetap out-of-fold), lalu periksa
# apakah kabupaten yang benar-benar longsor masuk N peringkat teratas hari itu.
import json as _json

hujan = _json.load(open(_os.path.join(_PROJ, "data", "hujan_kabupaten.json")))
dates = pd.date_range("2018-01-01", "2024-12-31", freq="D")
didx = {str(d.date()): i for i, d in enumerate(dates)}
seri = {k: np.nan_to_num(np.asarray(v, dtype=np.float64)) for k, v in hujan.items()}
stat = df.drop_duplicates("kode").set_index("kode")[cfg["STAT_COLS"]]
kodes = [k for k in stat.index if k in seri and k in fold_of_kab]
stat = stat.loc[kodes]
W = cfg["WINDOWS"]
print(f"\nkebijakan top-N harian: menskor {len(kodes)} kabupaten "
      f"pada tiap hari kejadian...")


klim = {kd: hujan_fitur.klimatologi(seri[kd]) for kd in kodes}

# Sub-harian dibaca dari bundel, sama seperti jalur inferensi. Menghitungnya
# ulang dari deret jam di sini akan membuka peluang kedua jalur menyimpang.
_zj = _os.path.join(BUNDEL, "hujan_jam.npz")
_sub = {}
if _os.path.exists(_zj):
    _z2 = np.load(_zj)
    for _k in {f.split("__")[0] for f in _z2.files}:
        _sub[_k] = {w: _z2[f"{_k}__{w}"] for w in hujan_fitur.JENDELA_SUB}


def rainrow(s, k, kd):
    f = hujan_fitur.fitur_satu(s, k, klim[kd], dates[k].dayofyear)
    for nm, w in zip(hujan_fitur.NAMA_SUB, hujan_fitur.JENDELA_SUB):
        f[nm] = float(_sub[kd][w][k]) if kd in _sub else 0.0
    return [f[c] for c in cfg["RAIN"]]


pos = df[df.y == 1][["kode", "tgl"]].drop_duplicates()
fold_arr = np.array([fold_of_kab[k] for k in kodes])
peringkat = []
for tgl, grp in pos.groupby("tgl"):
    k = didx[tgl]
    Xd = pd.DataFrame(
        np.hstack([stat.values, np.array([rainrow(seri[kd], k, kd) for kd in kodes])]
                  ).astype(np.float32), columns=FEAT)
    p = np.zeros(len(kodes))
    for f, (rf_, gb_) in models.items():
        m = fold_arr == f
        if m.any():
            p[m] = (rf_.predict_proba(Xd[m])[:, 1] + gb_.predict_proba(Xd[m])[:, 1]) / 2
    urut = pd.Series(p, index=kodes).rank(ascending=False, method="min")
    for kd in grp.kode:
        if kd in urut.index:
            peringkat.append(int(urut[kd]))
peringkat = np.array(peringkat)
print(f"  {len(peringkat)} kejadian diperingkat; median peringkat "
      f"{int(np.median(peringkat))} dari {len(kodes)}")

kur["recall_topn"] = [float((peringkat <= max(1, round(n))).mean())
                      for n in kur.kab_per_hari]
kur.to_csv(_os.path.join(BUNDEL, "kurva_operasional.csv"), index=False)

# Titik beban bulat dihitung PERSIS pada N, bukan diambil dari titik grid
# kurva di atas. Grid kuantilnya kasar (2,08 / 3,11 / 4,15 kabupaten/hari),
# sehingga membaca "3 kabupaten/hari" dari baris terdekat meleset ~0,8 poin
# recall. Berkas terpisah ini yang dikutip makalah dan dipakai gambar, supaya
# naskah dan gambar tidak mungkin menyebut angka berbeda.
print(f"\nrecall out-of-fold, dua kebijakan (n={len(p_pos)} positif):")
print(f"  {'beban':>12s} {'ambang tetap':>14s} {'top-N harian':>14s}")
titik = []
for target in [3, 5, 8, 15, 25, 50]:
    q = 1 - target / n_kab
    r1 = float((p_pos >= np.quantile(p_neg, q)).mean())
    r2 = float((peringkat <= target).mean())
    titik.append({"kab_per_hari": target, "recall": r1, "recall_topn": r2,
                  "recall_acak": target / n_kab,
                  "lift_vs_acak": r1 / (target / n_kab)})
    print(f"  {target:6d} kab/hari {r1:13.1%} {r2:14.1%}")
pd.DataFrame(titik).to_csv(
    _os.path.join(BUNDEL, "kurva_titik_bulat.csv"), index=False)
print("\ndisimpan: bundel/kurva_operasional.csv, bundel/kurva_titik_bulat.csv")
