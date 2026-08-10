# -*- coding: utf-8 -*-
"""Apakah model bertahan ketika diuji ke MASA DEPAN, bukan hanya ke tempat lain?

Seluruh validasi model kabupaten sampai sekarang bersifat spasial: GroupKFold
per kabupaten, yang menjawab "apakah model bekerja di kabupaten yang belum
pernah dilihat". Itu pertanyaan yang benar tetapi tidak lengkap. Sistem ini
dijalankan ke depan: dilatih dari arsip, dipakai besok. Kalau model diam-diam
bersandar pada pola khas satu periode -- rezim iklim, perubahan cara PVMBG
mencatat, atau pergeseran mutu arsip hujan -- CV spasial tidak akan
menangkapnya sama sekali, dan angka yang kami laporkan akan optimistis dengan
cara yang tidak terlihat.

Tiga protokol dijalankan berdampingan, dari yang paling longgar ke paling
menyerupai deployment:

  1. SPASIAL      GroupKFold per kabupaten (pembanding; ini angka yang sudah
                  dilaporkan makalah)
  2. TEMPORAL     latih 2018-2022, uji 2023-2024. Kabupaten boleh sama;
                  yang ditahan adalah waktunya.
  3. ROLLING      untuk tiap tahun uji, latih hanya dari tahun-tahun
                  sebelumnya -- meniru cara sistem benar-benar dipakai.
  4. SPATIO-TEMPORAL  kabupaten asing DAN tahun masa depan sekaligus.
                  Paling ketat; kalau angka bertahan di sini, ia bertahan.

Yang dibandingkan bukan hanya AUC melainkan juga recall pada anggaran alarm,
karena itulah besaran yang dipakai memutuskan (Bagian 4.4).

    python skrip/kab_uji_temporal.py
"""
import os as _os
import sys
import warnings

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
sys.path.insert(0, _os.path.join(_PROJ, "produk"))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import json

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.model_selection import GroupKFold

warnings.filterwarnings("ignore")
ROOT = _os.path.join(_PROJ, "data")
SEED, N_KAB = 42, 519
ANGGARAN = [3, 5, 8, 25]
MIN_POS_UJI = 30          # di bawah ini, AUC satu lipatan tidak bermakna

df = pd.read_csv(_os.path.join(ROOT, "kab_samples_lengkap_A.csv"))
spek = json.load(open(_os.path.join(ROOT, "fitur_kandidat.json"), encoding="utf-8"))
FEAT = [c for c in spek["STAT"] + spek["RAIN"] if c in df.columns]
df["tahun"] = pd.to_datetime(df.tgl).dt.year
y = df.y.values
X = df[FEAT].values.astype(np.float32)
print(f"{len(df)} sampel, {int(y.sum())} positif, {len(FEAT)} fitur")
print("positif per tahun:")
print(df[df.y == 1].tahun.value_counts().sort_index().to_string())


def ens(tr, te):
    rf = RandomForestClassifier(
        n_estimators=500, min_samples_leaf=3, class_weight="balanced_subsample",
        random_state=SEED, n_jobs=-1).fit(X[tr], y[tr])
    gb = lgb.LGBMClassifier(
        objective="binary", is_unbalance=True, verbose=-1, num_leaves=15,
        min_child_samples=20, learning_rate=0.05, n_estimators=400,
        subsample=0.8, subsample_freq=1, colsample_bytree=0.8,
        random_state=SEED, n_jobs=-1).fit(X[tr], y[tr])
    return (rf.predict_proba(X[te])[:, 1] + gb.predict_proba(X[te])[:, 1]) / 2


def lapor(nama, skor, mask_uji):
    """AUC + recall pada anggaran, dihitung HANYA atas baris yang diuji.

    Ambang diturunkan dari negatif di dalam potongan uji itu sendiri, bukan
    dari negatif global: memakai ambang global akan mencampur distribusi latih
    ke dalam evaluasi dan membuat angkanya tidak dapat dibandingkan antar
    protokol.
    """
    yy = y[mask_uji]
    if yy.sum() < MIN_POS_UJI or len(np.unique(yy)) < 2:
        print(f"  {nama:34s} dilewati (positif uji {int(yy.sum())} < {MIN_POS_UJI})")
        return None
    pp, pn = skor[yy == 1], skor[yy == 0]
    rec = [float((pp >= np.quantile(pn, 1 - n / N_KAB)).mean()) for n in ANGGARAN]
    auc = roc_auc_score(yy, skor)
    ap = average_precision_score(yy, skor)
    print(f"  {nama:34s} n_pos={int(yy.sum()):3d}  AUC {auc:.3f}  AUPRC {ap:.3f}   "
          + "".join(f"{v*100:6.1f}%" for v in rec))
    return {"protokol": nama, "n_pos": int(yy.sum()), "auc": auc, "auprc": ap,
            **{f"recall_{n}": r for n, r in zip(ANGGARAN, rec)}}


hasil = []
kepala = f"  {'protokol':34s} {'':9s} {'':11s} {'':11s}" + "".join(
    f"{n:5d}/hr" for n in ANGGARAN)

# ------------------------------------------------------- 1. spasial (acuan)
print("\n" + "=" * 96)
print("1. SPASIAL — GroupKFold per kabupaten (angka yang dilaporkan makalah)")
print("=" * 96)
print(kepala)
oof = np.full(len(df), np.nan)
for tr, te in GroupKFold(n_splits=5).split(X, y, df.kode.values):
    oof[te] = ens(tr, te)
r = lapor("spasial (kabupaten asing)", oof, np.ones(len(df), dtype=bool))
if r:
    hasil.append(r)

# ------------------------------------------------------------ 2. temporal
print("\n" + "=" * 96)
print("2. TEMPORAL — latih 2018–2022, uji 2023–2024 (kabupaten boleh sama)")
print("=" * 96)
print(kepala)
tr = np.where(df.tahun <= 2022)[0]
te = np.where(df.tahun >= 2023)[0]
print(f"  latih {len(tr)} baris ({int(y[tr].sum())} positif) | "
      f"uji {len(te)} baris ({int(y[te].sum())} positif)")
m = np.zeros(len(df), dtype=bool)
m[te] = True
r = lapor("temporal (tahun masa depan)", ens(tr, te), m)
if r:
    hasil.append(r)

# ------------------------------------------------------------- 3. rolling
print("\n" + "=" * 96)
print("3. ROLLING-ORIGIN — tiap tahun diuji dengan model dari tahun sebelumnya")
print("=" * 96)
print(kepala)
for th in range(2021, 2025):
    tr = np.where(df.tahun < th)[0]
    te = np.where(df.tahun == th)[0]
    if len(te) == 0 or y[tr].sum() < 50:
        continue
    m = np.zeros(len(df), dtype=bool)
    m[te] = True
    r = lapor(f"rolling: uji {th} (latih <{th})", ens(tr, te), m)
    if r:
        hasil.append(r)

# --------------------------------------------------- 4. spatio-temporal
print("\n" + "=" * 96)
print("4. SPATIO-TEMPORAL — kabupaten asing DAN tahun masa depan sekaligus")
print("=" * 96)
print(kepala)
rng = np.random.RandomState(SEED)
kode_unik = df.kode.unique()
rng.shuffle(kode_unik)
tahan = set(kode_unik[:len(kode_unik) // 3])       # sepertiga kabupaten ditahan
tr = np.where((df.tahun <= 2022) & (~df.kode.isin(tahan)))[0]
te = np.where((df.tahun >= 2023) & (df.kode.isin(tahan)))[0]
print(f"  latih {len(tr)} baris ({int(y[tr].sum())} positif) | "
      f"uji {len(te)} baris ({int(y[te].sum())} positif) | "
      f"{len(tahan)} kabupaten ditahan")
m = np.zeros(len(df), dtype=bool)
m[te] = True
r = lapor("spatio-temporal (paling ketat)", ens(tr, te), m)
if r:
    hasil.append(r)

out = pd.DataFrame(hasil)
out.to_csv(_os.path.join(ROOT, "kab_uji_temporal.csv"), index=False)
print("\n" + "=" * 96)
print(out.to_string(index=False, float_format=lambda v: f"{v:.3f}"))
print("\ndisimpan: data/kab_uji_temporal.csv")
print("\nBila baris temporal jatuh jauh di bawah baris spasial, angka yang")
print("dilaporkan makalah optimistis untuk pemakaian sesungguhnya, dan itu")
print("harus dinyatakan -- bukan diperbaiki dengan memilih protokol termurah.")
