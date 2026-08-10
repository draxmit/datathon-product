# -*- coding: utf-8 -*-
"""Uji A/B bertahap seluruh fitur yang baru diporting ke model kabupaten.

Empat blok fitur ditambahkan satu per satu, masing-masing pada sampel, benih,
dan lipatan yang identik, sehingga tiap baris tabel menjawab satu pertanyaan
tunggal: apakah blok ini layak dibawa ke produk?

  1. terrain baru   -- aspect (northness/eastness) + plan/profile curvature,
                       dihitung dari ubin DEM yang sudah ada di disk
  2. tanah & lahan  -- clay/sand SoilGrids + fraksi kelas ESA WorldCover,
                       diagregasi zonal ke 519 kabupaten
  3. hujan sub-harian -- maksimum bergulir 1/3/6 jam, dari arsip Open-Meteo
                       hourly yang ternyata tersedia tanpa kredensial

Yang memutuskan tetap RECALL pada anggaran verifikasi, bukan AUC. Pelajaran
Bagian 4.7 masih berlaku: pernah ada blok fitur yang menaikkan AUC sambil
menurunkan recall operasional, dan blok seperti itu tidak boleh diporting.

    python skrip/kab_uji_lengkap.py
"""
import json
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

import geopandas as gpd
import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.model_selection import GroupKFold

import hujan_fitur

warnings.filterwarnings("ignore")
ROOT = _os.path.join(_PROJ, "data")
SEED, NEG_PER_POS, N_KAB = 42, 15, 519
RADIUS_KM, JENDELA_HARI = 200.0, 3
ANGGARAN = [3, 5, 8, 25]

# Mode cepat hanya untuk memeriksa bahwa pipa datanya utuh -- angkanya TIDAK
# boleh dikutip. Dipakai supaya kesalahan bentuk data ketahuan dalam satu menit,
# bukan setelah lipatan kelima selesai dua puluh menit kemudian.
CEPAT = "--cepat" in sys.argv
N_POHON, N_LIPATAN = (60, 2) if CEPAT else (500, 5)
if CEPAT:
    print("!! MODE CEPAT -- angka tidak sahih, hanya uji integritas pipa !!\n")

# --------------------------------------------------------------- fitur statis
fit = pd.read_csv(_os.path.join(ROOT, "kab_fitur_statis.csv"))
lama = pd.read_csv(_os.path.join(ROOT, "kab_fitur_statis_LAMA.csv"))
STAT_LAMA = [c for c in lama.columns if c != "kode"]
STAT_BARU = [c for c in fit.columns if c != "kode" and c not in STAT_LAMA]

# Kolom bervarians nol dibuang. northness_max dan eastness_max bernilai persis
# 1,0 di seluruh 519 kabupaten -- setiap kabupaten pasti memuat sekurangnya
# satu piksel yang menghadap tepat ke utara atau timur, jadi maksimumnya selalu
# jenuh. Kolom seperti itu tidak menyesatkan model, tetapi membuat daftar fitur
# terlihat lebih kaya daripada kenyataannya.
mati = [c for c in STAT_BARU if fit[c].nunique(dropna=True) <= 1]
if mati:
    STAT_BARU = [c for c in STAT_BARU if c not in mati]
    print(f"dibuang (varians nol): {mati}")
print(f"terrain: {len(STAT_LAMA)} kolom lama + {len(STAT_BARU)} baru -> {STAT_BARU}")

# Tanah dan tutupan lahan dipisah, bukan satu blok. `lc_terbangun` adalah
# fraksi wilayah terbangun -- proksi kepadatan permukiman, sumbu yang sama
# dengan `jarak ke jalan` yang Bagian 3.3 keluarkan eksplisit sebagai bias
# pelaporan. Ia diuji sebagai PROBE dan tidak ikut diporting, betapa pun
# angkanya menggoda.
TANAH, LAHAN, BIAS, LITO = [], [], [], []
jalur_tanah = _os.path.join(ROOT, "kab_fitur_tanah.csv")
if _os.path.exists(jalur_tanah):
    tanah = pd.read_csv(jalur_tanah)
    TANAH = [c for c in tanah.columns if c.startswith(("clay_", "sand_"))]
    LAHAN = [c for c in tanah.columns
             if c.startswith("lc_") and c != "lc_terbangun"]
    BIAS = [c for c in tanah.columns if c == "lc_terbangun"]
    fit = fit.merge(tanah, on="kode", how="left")
print(f"tanah: {len(TANAH)} | tutupan lahan alami: {len(LAHAN)} | probe bias: {BIAS}")

# Litologi dan umur batuan dipisah karena mutunya jauh berbeda: umur
# terklasifikasi 99,9%, jenis batuan hanya 59%. Sisanya masuk `lit_lain`.
#
# `lit_lain` sengaja DIBUANG, bukan sekadar tidak berguna. Poligon yang tak
# terklasifikasi adalah yang deskripsinya memuat nama formasi alih-alih jenis
# batuan, dan pilihan penamaan itu mengikuti lembar peta geologi -- artinya
# `lit_lain` menandai lembar peta mana yang menutupi suatu kabupaten. Itu
# sidik jari lokasi, jenis pintasan geografi yang justru sedang diukur dan
# dihindari di Bagian 3.6. Fraksinya juga komplemen kelas lain, jadi tidak ada
# informasi yang hilang.
LITO, UMUR_B = [], []
jalur_lito = _os.path.join(ROOT, "kab_fitur_litologi.csv")
if _os.path.exists(jalur_lito):
    lito = pd.read_csv(jalur_lito)
    LITO = [c for c in lito.columns
            if c.startswith("lit_") and c != "lit_lain"]
    UMUR_B = [c for c in lito.columns
              if c.startswith("umur_") and c != "umur_umur_lain"]
    fit = fit.merge(lito, on="kode", how="left")
print(f"litologi: {len(LITO)} kelas batuan | umur batuan: {len(UMUR_B)} kelas "
      f"(lit_lain dibuang: penanda lembar peta)")

# Blok fitur yang ditambahkan setelah model 60-fitur dikirim ke produk.
SESAR, VEG = [], []
for berkas, wadah, label in (("kab_fitur_sesar.csv", "SESAR", "jarak ke sesar"),
                             ("kab_fitur_vegetasi.csv", "VEG", "vegetasi")):
    j = _os.path.join(ROOT, berkas)
    if _os.path.exists(j):
        t = pd.read_csv(j)
        kolom = [c for c in t.columns if c != "kode"]
        if wadah == "SESAR":
            SESAR = kolom
        else:
            VEG = kolom
        fit = fit.merge(t, on="kode", how="left")
        print(f"{label}: {len(kolom)} kolom -> {kolom}")
    else:
        print(f"{label}: belum ada")

# ------------------------------------------------------------- kabupaten
kab = gpd.read_file(_os.path.join(ROOT, "kabupaten_idn.geojson"))
kab["kode"] = kab.shapeID.astype(str)
kab = kab.merge(fit, on="kode", how="left")
c = kab.geometry.representative_point()
kab["plon"], kab["plat"] = c.x, c.y
prov = gpd.read_file(_os.path.join(ROOT, "provinsi_idn.geojson"))
pt = gpd.GeoDataFrame(kab[["kode"]], geometry=c, crs="EPSG:4326")
pt = gpd.sjoin(pt, prov[["shapeName", "geometry"]], how="left", predicate="within")
pt = pt[~pt.index.duplicated(keep="first")]
kab["provinsi"] = pt.shapeName.values

hujan = json.load(open(_os.path.join(ROOT, "hujan_kabupaten.json")))
dates = pd.date_range("2018-01-01", "2024-12-31", freq="D")
didx = {str(d.date()): k for k, d in enumerate(dates)}
seri = {k: np.nan_to_num(np.array([np.nan if v is None else v for v in s],
                                  dtype=np.float64)) for k, s in hujan.items()}
print("menghitung klimatologi ...", flush=True)
klim = {k: hujan_fitur.klimatologi(s) for k, s in seri.items()}

# ------------------------------------------------------- hujan sub-harian
# Cakupan minimum sebelum sub-harian boleh ikut diuji. Dengan cakupan
# separuh, kabupaten yang belum terunduh akan diisi median dan model akan
# membaca "nilai median" itu sebagai sinyal tersendiri -- perbandingannya
# lalu mengukur pola keterunduhan, bukan pengaruh intensitas hujan.
MIN_CAKUPAN = 0.95
jalur_jam = _os.path.join(ROOT, "hujan_jam_fitur.npz")
SUBJAM, jam = [], {}
if _os.path.exists(jalur_jam):
    z = np.load(jalur_jam)
    kunci = {k.split("__")[0] for k in z.files}
    for kd in kunci:
        jam[kd] = {w: z[f"{kd}__{w}"] for w in (1, 3, 6)}
    cakup = len(jam) / len(kab)
    if cakup >= MIN_CAKUPAN:
        SUBJAM = ["maxjam_1h", "maxjam_3h", "maxjam_6h"]
        print(f"hujan sub-harian: {len(jam)}/{len(kab)} ({cakup:.0%}) -- ikut diuji")
    else:
        print(f"hujan sub-harian: {len(jam)}/{len(kab)} ({cakup:.0%}) -- DILEWATI, "
              f"cakupan di bawah {MIN_CAKUPAN:.0%}")
else:
    print("hujan sub-harian: BELUM ADA (jalankan skrip/hujan_jam_kabupaten.py)")

# --------------------------------------------------------- label positif
pv = pd.read_csv(_os.path.join(ROOT, "pvmbg_field_reports.csv"))
pv["date"] = pd.to_datetime(pv["date_occurred"], errors="coerce")
pv = pv.dropna(subset=["date"])
pv = pv[(pv.date >= "2018-01-01") & (pv.date <= "2024-12-31")]
pv = pv[pv.lat.between(-11.5, 7.0) & pv["long"].between(94.0, 141.5)]
g = gpd.GeoDataFrame(pv, geometry=gpd.points_from_xy(pv["long"], pv.lat), crs="EPSG:4326")
j = gpd.sjoin(g, kab[["kode", "geometry"]], how="left", predicate="within")
j = j[~j.index.duplicated(keep="first")].dropna(subset=["kode"])
pos = j.drop_duplicates(subset=["kode", "date"])[["kode", "date"]].copy()
pos["tgl"] = pos.date.dt.strftime("%Y-%m-%d")

eq = pd.read_csv(_os.path.join(ROOT, "gempa_usgs.csv"))
eq["waktu"] = pd.to_datetime(eq["waktu"])
kk = kab.set_index("kode")
posdate = pd.to_datetime(pos.tgl)
plat, plon = kk.loc[pos.kode, "plat"].values, kk.loc[pos.kode, "plon"].values
ko = np.zeros(len(pos), dtype=bool)
for e in eq.itertuples():
    dt = (posdate - e.waktu.normalize()).dt.total_seconds().values / 86400.0
    dekat = (dt >= 0) & (dt <= JENDELA_HARI)
    if not dekat.any():
        continue
    dx = (plon - e.lon) * 111.32 * np.cos(np.radians(e.lat))
    dy = (plat - e.lat) * 110.54
    ko |= dekat & (np.hypot(dx, dy) <= RADIUS_KM)
pos = pos[~ko].reset_index(drop=True)
print(f"positif dipakai: {len(pos)} ({pos.kode.nunique()} kabupaten)")


def baris(kode, tgl, y):
    k = didx[tgl]
    r = {"kode": kode, "tgl": tgl, "y": y,
         **hujan_fitur.fitur_satu(seri[kode], k, klim[kode], dates[k].dayofyear)}
    if SUBJAM and kode in jam:
        for w, nm in zip((1, 3, 6), SUBJAM):
            r[nm] = float(jam[kode][w][k])
    return r


rows_pos = [baris(r.kode, r.tgl, 1) for r in pos.itertuples() if r.kode in seri]
n_pos = len(rows_pos)

# Rantai kumulatif: tiap baris menambah satu blok ke baris sebelumnya,
# sehingga selisihnya menjawab "apakah blok INI layak dibawa".
#
# Basisnya adalah set yang BENAR-BENAR DIPAKAI PRODUK saat ini, dibaca dari
# fitur_kandidat.json, bukan set lama. Mengulang rantai dari awal tiap kali
# ada fitur baru membuat tabelnya makin panjang tanpa menjawab pertanyaan
# yang sedang diajukan: apakah blok BARU ini menambah sesuatu di atas yang
# sudah dikirim ke pengguna.
_spek = _os.path.join(ROOT, "fitur_kandidat.json")
if _os.path.exists(_spek):
    _s = json.load(open(_spek, encoding="utf-8"))
    jalan = list(_s["STAT"]) + list(_s["RAIN"])
    nama_basis = "produk sekarang (60)"
else:
    jalan = STAT_LAMA + hujan_fitur.NAMA
    nama_basis = "dasar"

VARIAN = {nama_basis: list(jalan)}
for nama_blok, blok in [("+ jarak ke sesar", SESAR),
                        ("+ vegetasi (tutupan/deforestasi)", VEG),
                        ("+ hujan sub-harian", SUBJAM)]:
    if blok:
        jalan = jalan + blok
        VARIAN[nama_blok] = list(jalan)
KANDIDAT = list(VARIAN)[-1]        # set terakhir = calon yang diporting
# Probe, bukan kandidat: dijalankan agar besarnya bias pelaporan terukur dan
# dapat dilaporkan, bukan agar ikut dipakai.
if BIAS:
    VARIAN["[probe] + lc_terbangun"] = jalan + BIAS


def ens(Xtr, ytr, Xte):
    a = pd.Series(RandomForestClassifier(
        n_estimators=N_POHON, min_samples_leaf=3, class_weight="balanced_subsample",
        random_state=SEED, n_jobs=-1).fit(Xtr, ytr).predict_proba(Xte)[:, 1]).rank(pct=True)
    b = pd.Series(lgb.LGBMClassifier(
        objective="binary", is_unbalance=True, verbose=-1, num_leaves=15,
        min_child_samples=20, learning_rate=0.05, n_estimators=N_POHON, subsample=0.8,
        subsample_freq=1, colsample_bytree=0.8, random_state=SEED,
        n_jobs=-1).fit(Xtr, ytr).predict_proba(Xte)[:, 1]).rank(pct=True)
    return ((a + b) / 2).values


pool_konfig = {
    "A_semua_kabupaten": [k for k in kab.kode.tolist() if k in seri],
    "B_hanya_pernah_longsor": [k for k in sorted(pos.kode.unique()) if k in seri],
}

print("\n" + "=" * 78)
print("A/B bertahap -- sampel, benih, dan lipatan identik antar varian")
print("=" * 78)

r = np.random.RandomState(SEED)      # urutan sama dengan kab_model.py
ringkas, oof_A = [], {}
for nama_cfg, pool in pool_konfig.items():
    neg_kode = r.choice(pool, size=NEG_PER_POS * n_pos, replace=True)
    neg_k = r.randint(60, len(dates), size=len(neg_kode))
    rows_neg = [baris(kd, str(dates[i].date()), 0) for kd, i in zip(neg_kode, neg_k)]

    df = pd.DataFrame(rows_pos + rows_neg)
    kolom = ["kode", "provinsi"] + STAT_LAMA + STAT_BARU + TANAH + LAHAN + BIAS + UMUR_B + LITO + SESAR + VEG
    df = df.merge(kab[kolom], on="kode", how="left")
    df = df.dropna(subset=STAT_LAMA).reset_index(drop=True)
    for c_ in STAT_BARU + TANAH + LAHAN + BIAS + UMUR_B + LITO + SESAR + VEG + SUBJAM:
        if c_ in df:
            df[c_] = df[c_].fillna(df[c_].median())
    y, grup = df.y.values, df.kode.values
    if nama_cfg.startswith("A"):
        df.to_csv(_os.path.join(ROOT, "kab_samples_lengkap_A.csv"), index=False)
    lipatan = list(GroupKFold(n_splits=min(N_LIPATAN, df.kode.nunique())).split(df, y, grup))

    print(f"\n[{nama_cfg}]  n={len(df)}  pos={int(y.sum())}  "
          f"kabupaten={df.kode.nunique()}")
    dasar = None
    for nama_var, feat in VARIAN.items():
        feat = [c_ for c_ in feat if c_ in df.columns]
        X = df[feat].values.astype(np.float32)
        oof = np.full(len(df), np.nan)
        for tri, tei in lipatan:
            oof[tei] = ens(X[tri], y[tri], X[tei])
        auc = roc_auc_score(y, oof)
        if dasar is None:
            dasar = auc
        print(f"  {nama_var:26s} k={len(feat):3d}  AUC {auc:.4f} ({auc-dasar:+.4f})"
              f"   AUPRC {average_precision_score(y, oof):.4f}")
        ringkas.append({"konfig": nama_cfg, "varian": nama_var, "n_fitur": len(feat),
                        "auc": auc, "delta_auc": auc - dasar})
        if nama_cfg.startswith("A"):
            oof_A[nama_var] = (oof, y)

# ------------------------------------------------- metrik yang menentukan
print("\n" + "=" * 78)
print("RECALL out-of-fold pada anggaran verifikasi (Konfig A, ambang tetap)")
print("=" * 78)
print(f"\n{'varian':26s}" + "".join(f"{n:>9d}/hr" for n in ANGGARAN))
dasar_rec = None
for nama_var, (oof, y) in oof_A.items():
    pp, pn = oof[y == 1], oof[y == 0]
    rec = [float((pp >= np.quantile(pn, 1 - n / N_KAB)).mean()) for n in ANGGARAN]
    if dasar_rec is None:
        dasar_rec = rec
        print(f"{nama_var:26s}" + "".join(f"{v*100:>10.1f}%" for v in rec))
    else:
        print(f"{nama_var:26s}" + "".join(f"{v*100:>10.1f}%" for v in rec))
        print(f"{'  selisih':26s}" + "".join(f"{(v-d)*100:>+10.1f}"
                                             for v, d in zip(rec, dasar_rec)))
    for n, v in zip(ANGGARAN, rec):
        ringkas.append({"konfig": "recall_A", "varian": nama_var,
                        "n_fitur": n, "auc": v, "delta_auc": np.nan})

pd.DataFrame(ringkas).to_csv(_os.path.join(ROOT, "kab_uji_lengkap.csv"), index=False)

# Daftar fitur pemenang ditulis ke berkas, lalu dibaca bangun_bundel.py.
# Menyalinnya dengan tangan ke dua tempat adalah cara paling mudah membuat
# model yang diuji dan model yang dikirim ke pengguna diam-diam berbeda --
# tepat kesalahan yang sedang diperbaiki oleh seluruh latihan ini.
kandidat = {
    "nama": KANDIDAT,
    "STAT": [c for c in VARIAN[KANDIDAT] if c not in hujan_fitur.NAMA + SUBJAM],
    "RAIN": [c for c in VARIAN[KANDIDAT] if c in hujan_fitur.NAMA + SUBJAM],
    "dikecualikan": {"lc_terbangun": "proksi kepadatan permukiman; sumbu bias "
                                     "pelaporan yang sama dengan jarak-ke-jalan "
                                     "(Bagian 3.3)"},
}
with open(_os.path.join(ROOT, "fitur_kandidat.json"), "w", encoding="utf-8") as fh:
    json.dump(kandidat, fh, indent=2, ensure_ascii=False)

print(f"\ndisimpan: data/kab_uji_lengkap.csv, data/fitur_kandidat.json")
print(f"kandidat porting = '{KANDIDAT}' "
      f"({len(kandidat['STAT'])} statis + {len(kandidat['RAIN'])} hujan)")
print("\nPorting hanya dibenarkan bila baris recall ikut naik, bukan AUC saja.")
