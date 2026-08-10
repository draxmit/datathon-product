# -*- coding: utf-8 -*-
"""Model kabupaten-hari se-Indonesia, dua konfigurasi negatif.

Unit sampel berubah dari titik-piksel (Jawa Barat) menjadi kabupaten-hari
(nasional). Fitur statis adalah statistik teragregasi per kabupaten dari
kab_fitur_statis.py (mean/p90/max lereng, relief, TWI, elevasi); fitur hujan
dari hujan_kabupaten.json.

Dua konfigurasi negatif dijalankan dan dilaporkan BERDAMPINGAN, bukan dipilih
salah satu:
  A. Negatif dari SEMUA 519 kabupaten -- skenario deployment nyata (sistem
     memang menskor semua kabupaten tiap hari).
  B. Negatif HANYA dari 102 kabupaten yang pernah tercatat longsor -- mengunci
     faktor geografi supaya yang terukur murni "kapan", bukan "di mana".

Selisih AUC(A) - AUC(B) adalah diagnostik: makin besar, makin banyak skor
model yang berasal dari menghafal identitas kabupaten, bukan meramalkan hari.

Ko-seismik: label kabupaten-hari yang tanggalnya berhimpit dengan gempa
M>=6.0 dalam 200 km & 3 hari (aturan sama seperti tandai_koseismik.py)
disaring sebelum evaluasi, dengan alasan yang sama: itu bukan longsor
pemicu-hujan dan mengukur sistem terhadapnya mengukur hal yang salah.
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

sys.path.insert(0, _os.path.join(_PROJ, "produk"))

import geopandas as gpd
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import GroupKFold
from sklearn.metrics import roc_auc_score, average_precision_score
import lightgbm as lgb

import hujan_fitur

warnings.filterwarnings("ignore")
ROOT = _os.path.join(_PROJ, "data")
SEED, MIN_POS_LOPO = 42, 15
NEG_PER_POS, MAG_MIN, RADIUS_KM, JENDELA_HARI = 15, 6.0, 200.0, 3
rng = np.random.RandomState(SEED)

# --------------------------------------------------------------- kabupaten
kab = gpd.read_file(_os.path.join(ROOT, "kabupaten_idn.geojson"))
kab["kode"] = kab.shapeID.astype(str)
# Fitur statis digabung dari semua sumber, lalu kolom yang dipakai dibatasi
# oleh daftar kandidat yang sama dengan yang dikirim ke produk. Satu daftar,
# dua pemakai -- supaya angka yang dilaporkan makalah dan model yang dipakai
# petugas tidak dapat menyimpang.
fit = pd.read_csv(_os.path.join(ROOT, "kab_fitur_statis.csv"))
for _t in ("kab_fitur_tanah.csv", "kab_fitur_litologi.csv",
           "kab_fitur_vegetasi.csv"):
    _j = _os.path.join(ROOT, _t)
    if _os.path.exists(_j):
        fit = fit.merge(pd.read_csv(_j), on="kode", how="left")
_spek = _os.path.join(ROOT, "fitur_kandidat.json")
_pilih = json.load(open(_spek, encoding="utf-8"))["STAT"] if _os.path.exists(_spek) else None
kab = kab.merge(fit, on="kode", how="left")
print(f"kabupaten total: {len(kab)}  |  punya fitur terrain: {fit.kode.nunique()}")

prov = gpd.read_file(_os.path.join(ROOT, "provinsi_idn.geojson"))
c = kab.geometry.representative_point()
kab["plon"], kab["plat"] = c.x, c.y
kab_pt = gpd.GeoDataFrame(kab[["kode"]], geometry=c, crs="EPSG:4326")
kab_pt = gpd.sjoin(kab_pt, prov[["shapeName", "geometry"]], how="left", predicate="within")
kab_pt = kab_pt[~kab_pt.index.duplicated(keep="first")]
kab["provinsi"] = kab_pt.shapeName.values

hujan = json.load(open(_os.path.join(ROOT, "hujan_kabupaten.json")))
dates = pd.date_range("2018-01-01", "2024-12-31", freq="D")
didx = {str(d.date()): k for k, d in enumerate(dates)}
series = {k: np.nan_to_num(np.array([np.nan if v is None else v for v in s]))
          for k, s in hujan.items()}
print(f"deret hujan kabupaten: {len(series)}/{len(kab)}")

# --------------------------------------------------------- label positif
pv = pd.read_csv(_os.path.join(ROOT, "pvmbg_field_reports.csv"))
pv["date"] = pd.to_datetime(pv["date_occurred"], errors="coerce")
pv = pv.dropna(subset=["date"])
pv = pv[(pv.date >= "2018-01-01") & (pv.date <= "2024-12-31")]
pv = pv[pv.lat.between(-11.5, 7.0) & pv["long"].between(94.0, 141.5)]
g = gpd.GeoDataFrame(pv, geometry=gpd.points_from_xy(pv["long"], pv.lat), crs="EPSG:4326")
j = gpd.sjoin(g, kab[["kode", "geometry"]], how="left", predicate="within")
j = j[~j.index.duplicated(keep="first")]
j = j.dropna(subset=["kode"])
pos = j.drop_duplicates(subset=["kode", "date"])[["kode", "date"]].copy()
pos["tgl"] = pos.date.dt.strftime("%Y-%m-%d")
print(f"pasangan kabupaten-hari positif: {len(pos)}  |  "
      f"kabupaten pernah longsor: {pos.kode.nunique()}/{len(kab)}")

# ------------------------------------------------------------ ko-seismik
eq = pd.read_csv(_os.path.join(ROOT, "gempa_usgs.csv"))
eq["waktu"] = pd.to_datetime(eq["waktu"])
kk = kab.set_index("kode")
lat0 = np.radians(kk.loc[pos.kode, "plat"].values)
ko = np.zeros(len(pos), dtype=bool)
posdate = pd.to_datetime(pos.tgl)
poslat = kk.loc[pos.kode, "plat"].values
poslon = kk.loc[pos.kode, "plon"].values
for e in eq.itertuples():
    dt = (posdate - e.waktu.normalize()).dt.total_seconds().values / 86400.0
    dekat = (dt >= 0) & (dt <= JENDELA_HARI)
    if not dekat.any():
        continue
    dx = (poslon - e.lon) * 111.32 * np.cos(np.radians(e.lat))
    dy = (poslat - e.lat) * 110.54
    ko |= dekat & (np.hypot(dx, dy) <= RADIUS_KM)
pos["koseismik"] = ko
print(f"positif ko-seismik disaring: {int(ko.sum())}/{len(pos)}")
pos_bersih = pos[~pos.koseismik].reset_index(drop=True)
print(f"positif dipakai model: {len(pos_bersih)}  "
      f"({pos_bersih.kode.nunique()} kabupaten unik)")

# ------------------------------------------------------------- fitur
STAT_COLS = ([c for c in _pilih if c in fit.columns] if _pilih
             else [c for c in fit.columns if c != "kode"])
for _c in STAT_COLS:
    if kab[_c].isna().any():
        kab[_c] = kab[_c].fillna(kab[_c].median())
print(f"fitur statis dipakai: {len(STAT_COLS)}")
WINDOWS = hujan_fitur.WINDOWS

# Definisi fitur hujan dibagi dengan produk (produk/hujan_fitur.py) supaya
# model yang dievaluasi di sini dan model yang menjalankan dasbor tidak
# mungkin memakai kolom berbeda. Sebelumnya berbeda: 8 kolom di sini, 18 di
# jalur titik-level nasional, dan makalah melaporkan fitur yang sebenarnya
# tidak dimiliki model kabupaten.
print("menghitung klimatologi per kabupaten ...", flush=True)
klim = {k: hujan_fitur.klimatologi(s) for k, s in series.items()}


def rainfeat(s, k, kode):
    return hujan_fitur.fitur_satu(s, k, klim[kode], dates[k].dayofyear)


def build(pairs, label):
    rows = []
    for r in pairs.itertuples():
        if r.kode not in series:
            continue
        k = didx[r.tgl]
        row = {"kode": r.kode, "tgl": r.tgl, "y": 1, **rainfeat(series[r.kode], k, r.kode)}
        rows.append(row)
    print(f"  [{label}] positif terpakai (hujan tersedia): {len(rows)}/{len(pairs)}")
    return rows


rows_pos = build(pos_bersih, "positif")
n_pos = len(rows_pos)

kode_pool = {
    "A_semua_kabupaten": kab.kode.tolist(),
    "B_hanya_pernah_longsor": sorted(pos_bersih.kode.unique()),
}
hasil_konfig = {}
for nama, pool in kode_pool.items():
    pool = [k for k in pool if k in series]
    neg_kode = rng.choice(pool, size=NEG_PER_POS * n_pos, replace=True)
    neg_k = rng.randint(60, len(dates), size=len(neg_kode))
    rows_neg = [{"kode": kd, "tgl": str(dates[kk_].date()), "y": 0,
                **rainfeat(series[kd], kk_, kd)} for kd, kk_ in zip(neg_kode, neg_k)]
    df = pd.DataFrame(rows_pos + rows_neg)
    df = df.merge(kab[["kode", "provinsi"] + STAT_COLS], on="kode", how="left")
    df = df.dropna(subset=STAT_COLS)
    df["block"] = df.kode  # blok = kabupaten itu sendiri: uji generalisasi ke kabupaten baru
    hasil_konfig[nama] = df
    print(f"\n[{nama}] sampel: {len(df)}  (pos={int(df.y.sum())}, "
          f"neg={int((1-df.y).sum())})  |  {df.kode.nunique()} kabupaten unik "
          f"|  {df.provinsi.nunique()} provinsi")

# Daftar fitur hujan diambil dari kandidat yang SAMA dengan yang dikirim ke
# produk, termasuk kolom sub-harian yang berasal dari arsip per jam. Versi
# sebelumnya memakai hujan_fitur.NAMA saja (18 kolom) sementara produk memakai
# 21, sehingga AUC yang dilaporkan lagi-lagi milik model yang berbeda dari
# yang dipakai petugas -- kesalahan yang sama dengan ketidaksesuaian ensemble.
_spek_rain = (json.load(open(_spek, encoding="utf-8"))["RAIN"]
              if _os.path.exists(_spek) else hujan_fitur.NAMA)
RAIN = [c for c in _spek_rain if c in hasil_konfig[next(iter(hasil_konfig))].columns]
_lewat = [c for c in _spek_rain if c not in RAIN]
if _lewat:
    print(f"! kolom hujan tidak tersedia di sampel, dilewati: {_lewat}")
FEAT = STAT_COLS + RAIN
print(f"fitur dipakai: {len(FEAT)} = {len(STAT_COLS)} statis + {len(RAIN)} hujan")


def ens(Xtr, ytr, Xte):
    """Gabungan RF + LightGBM, IDENTIK dengan produk/sigap.py.

    Versi sebelumnya merata-ratakan PERINGKAT kedua model sementara produksi
    merata-ratakan PROBABILITAS. Keduanya menghasilkan urutan berbeda ketika
    kedua model tidak sependapat, sehingga AUC yang dilaporkan makalah milik
    model yang tidak pernah dikirim ke pengguna. Selisihnya kecil (0,9317 vs
    0,9304 pada audit_lag_ensemble.py), tetapi tidak ada alasan menanggung
    ketidaksesuaian yang gratis diperbaiki.
    """
    a = RandomForestClassifier(n_estimators=500, min_samples_leaf=3,
                               class_weight="balanced_subsample", random_state=SEED,
                               n_jobs=-1).fit(Xtr, ytr).predict_proba(Xte)[:, 1]
    b = lgb.LGBMClassifier(objective="binary", is_unbalance=True, verbose=-1,
                           num_leaves=15, min_child_samples=20, learning_rate=0.05,
                           n_estimators=400, subsample=0.8, subsample_freq=1,
                           colsample_bytree=0.8, random_state=SEED,
                           n_jobs=-1).fit(Xtr, ytr).predict_proba(Xte)[:, 1]
    return (a + b) / 2


print("\n" + "=" * 78)
print("HASIL: model kabupaten-hari, dua konfigurasi negatif")
print("=" * 78)
for nama, df in hasil_konfig.items():
    y = df.y.values
    X = df[FEAT].values.astype(np.float32)
    groups = df.kode.values  # GroupKFold per kabupaten -> generalisasi ke kabupaten baru
    n_grp = df.kode.nunique()
    oof = np.full(len(df), np.nan)
    nsplit = min(5, n_grp)
    for tri, tei in GroupKFold(n_splits=nsplit).split(X, y, groups):
        oof[tei] = ens(X[tri], y[tri], X[tei])
    auc_m = roc_auc_score(y, oof)
    auc_b = roc_auc_score(y, df.rain_1d.values)
    print(f"\n[{nama}]")
    print(f"  spatially-blocked (per-kabupaten) : AUC {auc_m:.3f}   "
          f"AUPRC {average_precision_score(y, oof):.3f}")
    print(f"  ambang hujan 1 hari               : AUC {auc_b:.3f}")

    cnt = df[df.y == 1].provinsi.value_counts()
    uji = [p for p in cnt.index if cnt[p] >= MIN_POS_LOPO]
    if uji:
        print(f"  --- leave-one-province-out ({len(uji)} provinsi diuji) ---")
        hl = []
        for p in uji:
            te = (df.provinsi == p).values
            tr = ~te
            if len(np.unique(y[te])) < 2 or y[tr].sum() < 20:
                continue
            s = ens(X[tr], y[tr], X[te])
            hl.append((p, int(y[te].sum()), roc_auc_score(y[te], s),
                      roc_auc_score(y[te], df.rain_1d.values[te])))
        if hl:
            hh = pd.DataFrame(hl, columns=["provinsi", "pos", "auc_model", "auc_ambang"])
            w = hh.pos / hh.pos.sum()
            for r in hh.itertuples():
                print(f"    {r.provinsi:24s} pos={r.pos:3d}  model={r.auc_model:.3f}  "
                      f"ambang={r.auc_ambang:.3f}  selisih={r.auc_model-r.auc_ambang:+.3f}")
            print(f"    rata-rata tertimbang: model={((hh.auc_model*w).sum()):.3f}  "
                  f"ambang={((hh.auc_ambang*w).sum()):.3f}")
            hh.to_csv(_os.path.join(ROOT, f"kab_lopo_{nama}.csv"), index=False)
    df["skor_oof"] = oof
    df.to_csv(_os.path.join(ROOT, f"kab_samples_{nama}.csv"), index=False)

print("\n" + "=" * 78)
print("Selisih A vs B mengukur seberapa besar skor berasal dari menghafal")
print("identitas kabupaten (A lebih tinggi) vs sinyal hujan sungguhan (B).")
print("=" * 78)
print("\ndisimpan: kab_samples_A_*.csv, kab_samples_B_*.csv, kab_lopo_*.csv")
