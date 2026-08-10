# -*- coding: utf-8 -*-
"""Bangun bundel model produksi untuk dasbor SIGAP-Longsor.

MASALAH YANG DIPERBAIKI DI SINI. Skrip evaluasi (kab_model.py, skor_nasional.py)
memakai rank(pct=True) sebagai skor. Untuk mengukur AUC itu tidak masalah karena
AUC invarian terhadap transformasi monoton. Tapi untuk SISTEM PERINGATAN itu
cacat: peringkat dihitung ULANG di dalam tiap hari, jadi pada hari paling kering
sekalipun tetap ada kabupaten berskor 0,99. Sistem seperti itu akan membunyikan
alarm setiap hari sepanjang tahun.

Perbaikannya: skor dipetakan ke persentil terhadap DISTRIBUSI REFERENSI
historis -- 250.000 pasangan kabupaten-hari acak dari arsip 2018-2024. Indeks
0,99 lalu berarti "kabupaten-hari ini masuk 1% teratas dibanding kondisi
historis mana pun di Indonesia", bukan "tertinggi di antara 519 hari ini".
Angka itu bisa dibandingkan antar hari, dan turun bersama-sama saat musim
kering -- yang memang seharusnya terjadi.

Ambang alarm diturunkan dari distribusi referensi yang sama, dikalibrasi ke
beban operasional yang dinyatakan di makalah (3 / 5 / 8 kabupaten per hari).

Keluaran: produk/bundel/ (model, kuantil referensi, ambang, fitur statis,
metadata kabupaten).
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

import geopandas as gpd
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
import lightgbm as lgb

import hujan_fitur

warnings.filterwarnings("ignore")
ROOT = _os.path.join(_PROJ, "data")
OUT = _os.path.join(_HERE, "bundel")
_os.makedirs(OUT, exist_ok=True)
SEED, N_REFERENSI = 42, 250_000
rng = np.random.RandomState(SEED)

# ----------------------------------------------------------------- latih
# Sampel dengan set fitur hujan penuh (18 kolom). Set lama yang 8 kolom
# tertinggal dari model titik-level nasional; uji A/B pada lipatan identik
# (skrip/kab_uji_operasional.py) menunjukkan set penuh menang di seluruh
# anggaran alarm dan pada tiga pembagian lipatan berbeda.
#
# Dengan --kandidat, daftar fitur dibaca dari data/fitur_kandidat.json yang
# ditulis skrip/kab_uji_lengkap.py. Daftar itu tidak pernah disalin dengan
# tangan: menyalinnya adalah cara termudah membuat model yang diuji dan model
# yang dikirim ke pengguna diam-diam berbeda.
jalur_kandidat = _os.path.join(ROOT, "fitur_kandidat.json")
# Dulu jalur ini menuntut flag --kandidat, dengan fallback ke daftar fitur lama
# (kab_samples_plus_A_semua_kabupaten.csv, model 26 fitur) bila flag tak ada.
# Sekarang fitur_kandidat.json SELALU ada dan MENDEFINISIKAN model produksi
# (65 fitur -- lihat RINGKASAN_MODEL.md) -- tidak ada lagi alasan menuntut
# flag eksplisit untuk memakainya, dan berkas fallback-nya sudah dipindah ke
# dump/ karena bukan bagian pipeline aktif. Deteksi otomatis dari keberadaan
# berkas, --kandidat tetap diterima sebagai alias tak berefek untuk kompatibilitas.
if not _os.path.exists(jalur_kandidat):
    raise SystemExit(f"data/fitur_kandidat.json tidak ditemukan di {jalur_kandidat}. "
                     "Ini mendefinisikan model produksi -- jalankan "
                     "skrip/kab_uji_lengkap.py dulu untuk membuatnya.")
spek = json.load(open(jalur_kandidat, encoding="utf-8"))
df = pd.read_csv(_os.path.join(ROOT, "kab_samples_lengkap_A.csv"))
STAT_COLS = [c for c in spek["STAT"] if c in df.columns]
RAIN = [c for c in spek["RAIN"] if c in df.columns]
hilang = [c for c in spek["STAT"] + spek["RAIN"] if c not in df.columns]
print(f"set kandidat '{spek['nama']}': {len(STAT_COLS)} statis + {len(RAIN)} hujan")
if hilang:
    print(f"  ! tidak ada di sampel, dilewati: {hilang}")
for c, alasan in spek.get("dikecualikan", {}).items():
    print(f"  dikecualikan {c}: {alasan}")
FEAT = STAT_COLS + RAIN
y = df.y.values
# DataFrame, bukan ndarray: model menyimpan nama kolom, sehingga urutan fitur
# yang keliru saat inferensi gagal keras alih-alih diam-diam memberi skor salah.
X = df[FEAT].astype(np.float32)
print(f"melatih model produksi: {len(df)} sampel (pos={int(y.sum())}), {len(FEAT)} fitur")
print("konfigurasi A (negatif dari semua kabupaten) -- sesuai kenyataan deployment:")
print("sistem memang harus menskor semua kabupaten tiap hari, bukan hanya yang berlabel.\n")

rf = RandomForestClassifier(n_estimators=600, min_samples_leaf=3,
                            class_weight="balanced_subsample",
                            random_state=SEED, n_jobs=-1).fit(X, y)
gb = lgb.LGBMClassifier(objective="binary", is_unbalance=True, verbose=-1,
                        num_leaves=15, min_child_samples=20, learning_rate=0.05,
                        n_estimators=400, subsample=0.8, subsample_freq=1,
                        colsample_bytree=0.8, random_state=SEED, n_jobs=-1).fit(X, y)

# ------------------------------------------------------------- fitur hujan
hujan = json.load(open(_os.path.join(ROOT, "hujan_kabupaten.json")))
dates = pd.date_range("2018-01-01", "2024-12-31", freq="D")
series = {k: np.nan_to_num(np.array([np.nan if v is None else v for v in s],
                                    dtype=np.float64))
          for k, s in hujan.items()}
WINDOWS = hujan_fitur.WINDOWS

# Persentil klimatologi menuntut sebaran hujan tiap kabupaten sepanjang arsip.
# Sebaran penuhnya puluhan MB, jadi yang disimpan ke bundel adalah grid kuantil
# (512 titik per jendela) -- galat persentilnya di bawah 0,2 poin persen.
print("menghitung klimatologi per kabupaten ...", flush=True)
klim = {k: hujan_fitur.klimatologi(s) for k, s in series.items()}


# Maksimum bergulir 1/3/6 jam per hari, hasil skrip/hujan_jam_kabupaten.py.
# Disimpan ke bundel karena inferensi harian membutuhkannya; deret jam
# mentahnya (127 MB) tidak ikut, hanya turunannya (7 MB).
_jam = _os.path.join(ROOT, "hujan_jam_fitur.npz")
subjam = {}
if _os.path.exists(_jam):
    _z = np.load(_jam)
    for _k in {f.split("__")[0] for f in _z.files}:
        subjam[_k] = {w: _z[f"{_k}__{w}"] for w in hujan_fitur.JENDELA_SUB}
    print(f"hujan sub-harian tersedia: {len(subjam)}/{len(series)} kabupaten")


def rainfeat_batch(kodes, ks):
    """Fitur hujan untuk banyak pasangan (kabupaten, indeks-hari) sekaligus."""
    out = np.zeros((len(kodes), len(RAIN)), dtype=np.float32)
    idx_sub = {nm: RAIN.index(nm) for nm in hujan_fitur.NAMA_SUB if nm in RAIN}
    for i, (kd, k) in enumerate(zip(kodes, ks)):
        f = hujan_fitur.fitur_satu(series[kd], k, klim[kd], dates[k].dayofyear)
        for j, c in enumerate(RAIN):
            if c not in idx_sub:
                out[i, j] = f[c]
        if idx_sub and kd in subjam:
            for nm, w in zip(hujan_fitur.NAMA_SUB, hujan_fitur.JENDELA_SUB):
                if nm in idx_sub:
                    out[i, idx_sub[nm]] = subjam[kd][w][k]
    return out


# ---------------------------------------------------------- fitur statis
# Fitur statis kini tersebar di beberapa berkas (terrain dari DEM, tanah &
# tutupan lahan dari SoilGrids/WorldCover, litologi & umur batuan dari
# geoportal ESDM). Semuanya digabung di sini, lalu KOLOM YANG DIPAKAI tetap
# ditentukan oleh daftar kandidat -- menggabung lebih banyak daripada yang
# dipakai aman, sedangkan sebaliknya gagal keras di baris ini.
fit = pd.read_csv(_os.path.join(ROOT, "kab_fitur_statis.csv"))
for tambahan in ("kab_fitur_tanah.csv", "kab_fitur_litologi.csv",
                 "kab_fitur_vegetasi.csv"):
    jalur = _os.path.join(ROOT, tambahan)
    if _os.path.exists(jalur):
        fit = fit.merge(pd.read_csv(jalur), on="kode", how="left")
kab = gpd.read_file(_os.path.join(ROOT, "kabupaten_idn.geojson"))
kab["kode"] = kab.shapeID.astype(str)
kab = kab.merge(fit, on="kode", how="left")
# Empat kabupaten kota padat tidak punya nilai SoilGrids (piksel tanah
# dikosongkan di wilayah terbangun). Diisi median nasional, bukan dibuang:
# menghapus kabupaten dari daftar skor jauh lebih berbahaya bagi sistem
# peringatan daripada memberinya nilai tanah yang mendekati rata-rata.
for c_ in fit.columns:
    if c_ != "kode" and kab[c_].isna().any():
        kab[c_] = kab[c_].fillna(kab[c_].median())
prov = gpd.read_file(_os.path.join(ROOT, "provinsi_idn.geojson"))
c = kab.geometry.representative_point()
kab["plon"], kab["plat"] = c.x.round(4), c.y.round(4)
pt = gpd.GeoDataFrame(kab[["kode"]], geometry=c, crs="EPSG:4326")
pt = gpd.sjoin(pt, prov[["shapeName", "geometry"]], how="left", predicate="within")
pt = pt[~pt.index.duplicated(keep="first")]
kab["provinsi"] = pt.shapeName.values

siap = kab[kab[STAT_COLS[0]].notna() & kab.kode.isin(series)].copy()
print(f"kabupaten siap skor: {len(siap)}/{len(kab)}")

# --------------------------------------------- distribusi referensi historis
# Sampel acak pasangan kabupaten-hari dari seluruh arsip. Ini yang membuat skor
# bisa dibandingkan antar hari: indeks adalah posisi terhadap sejarah, bukan
# terhadap 518 tetangga di hari yang sama.
kode_arr = siap.kode.values
i_kab = rng.randint(0, len(kode_arr), size=N_REFERENSI)
i_hari = rng.randint(30, len(dates), size=N_REFERENSI)
print(f"\nmembangun distribusi referensi dari {N_REFERENSI:,} pasangan kabupaten-hari acak...")

stat_lookup = siap.set_index("kode")[STAT_COLS].astype(np.float32)
Xs_stat = stat_lookup.loc[kode_arr[i_kab]].values
Xs_rain = rainfeat_batch(kode_arr[i_kab], i_hari)
Xs = pd.DataFrame(np.hstack([Xs_stat, Xs_rain]).astype(np.float32), columns=FEAT)

p_ref = (rf.predict_proba(Xs)[:, 1] + gb.predict_proba(Xs)[:, 1]) / 2
kuantil = np.quantile(p_ref, np.linspace(0, 1, 2001))

# ------------------------------------------------- kalibrasi probabilitas
# Model dilatih pada sampel case-control berprevalensi 6,25% (15 negatif per
# positif), sedangkan kenyataannya sekitar 0,036% kabupaten-hari. predict_proba
# karena itu melebih-lebihkan risiko sekitar 174x, dan tidak ada penyetelan
# bentuk yang bisa memperbaiki pergeseran itu -- ia harus dikoreksi eksplisit
# dengan rasio odds.
#
# Isotonic dipasang pada prediksi OUT-OF-FOLD, bukan pada prediksi model yang
# sudah melihat seluruh data: memasangnya in-sample akan mempelajari kesalahan
# yang tidak ada di data baru dan melaporkan kalibrasi lebih baik daripada
# kenyataannya.
from sklearn.isotonic import IsotonicRegression
from sklearn.model_selection import GroupKFold as _GKF

n_hari_arsip = len(dates)
prev_asli = float(y.sum()) / (len(siap) * n_hari_arsip)
prev_latih = float(y.mean())
print(f"\nkalibrasi: prevalensi latih {prev_latih:.4f} -> asli {prev_asli:.6f} "
      f"({prev_latih/prev_asli:.0f}x)")

oof_kal = np.full(len(df), np.nan)
Xk = X.values
for tr, te in _GKF(n_splits=5).split(Xk, y, df.kode.values):
    r_ = RandomForestClassifier(n_estimators=300, min_samples_leaf=3,
                                class_weight="balanced_subsample",
                                random_state=SEED, n_jobs=-1).fit(Xk[tr], y[tr])
    g_ = lgb.LGBMClassifier(objective="binary", is_unbalance=True, verbose=-1,
                            num_leaves=15, min_child_samples=20, learning_rate=0.05,
                            n_estimators=400, subsample=0.8, subsample_freq=1,
                            colsample_bytree=0.8, random_state=SEED,
                            n_jobs=-1).fit(Xk[tr], y[tr])
    oof_kal[te] = (r_.predict_proba(Xk[te])[:, 1] + g_.predict_proba(Xk[te])[:, 1]) / 2
# Isotonic dipasang DENGAN BOBOT KEPENTINGAN: negatif diberi bobot pemulih
# prevalensi, sehingga kurvanya langsung mempelajari skala sebenarnya dan tidak
# perlu koreksi prior terpisah. Versi tanpa bobot memetakan blok teratas ke
# tepat 1,0 -- seluruh sampel di dalamnya positif -- dan transformasi odds
# mempertahankan 1,0, sehingga produk sempat menampilkan "probabilitas 1,00000"
# untuk kejadian berprevalensi 0,036%.
w_neg_kal = (y.sum() / prev_asli - y.sum()) / (y == 0).sum()
w_kal = np.where(y == 1, 1.0, w_neg_kal)
iso = IsotonicRegression(out_of_bounds="clip").fit(oof_kal, y, sample_weight=w_kal)

# Batas atas dari bukti, bukan dari rumus. Kurva isotonic tetap dapat mencapai
# 1,0 pada blok yang kebetulan tanpa negatif; nilai setinggi itu tidak pernah
# tervalidasi. PROB_MAKS diambil dari prediksi terkalibrasi out-of-fold --
# probabilitas tertinggi yang benar-benar punya dukungan data. Di atasnya
# adalah ekstrapolasi, dan produk memotongnya.
_iso_oof = np.full(len(df), np.nan)
for tr, te in _GKF(n_splits=5).split(Xk, y, df.kode.values):
    _i = IsotonicRegression(out_of_bounds="clip").fit(
        oof_kal[tr], y[tr], sample_weight=w_kal[tr])
    _iso_oof[te] = _i.predict(oof_kal[te])
prob_maks = float(np.nanmax(_iso_oof))
print(f"  isotonic terbobot (negatif {w_neg_kal:.0f}x) pada {len(oof_kal)} prediksi OOF")
print(f"  probabilitas maksimum tervalidasi: {prob_maks:.5f} "
      f"(1 dari {1/max(prob_maks,1e-9):.0f} kabupaten-hari)")

# Ambang "kepercayaan rendah" diturunkan dari sebaran lebar interval pada
# distribusi referensi yang sama, bukan dari nilai mutlak. Skala lebar berubah
# tiap model dilatih ulang; kuantil ikut bergerak bersamanya.
import ketidakpastian
print(f"melatih {ketidakpastian.K} model bootstrap untuk interval ...", flush=True)
boot = ketidakpastian.latih_bootstrap(X, y, seed=SEED)
_, _, lebar_ref = ketidakpastian.interval(boot, Xs.values)
TEPI_BIN, AMBANG_BIN = ketidakpastian.profil_lebar(p_ref, lebar_ref)
print(f"lebar interval bootstrap: median {np.median(lebar_ref):.3f}, "
      f"p90 {np.quantile(lebar_ref, 0.9):.3f}")
print(f"ambang low-confidence dikondisikan pada {len(AMBANG_BIN)} bin skor "
      f"(rentang ambang {np.nanmin(AMBANG_BIN[np.isfinite(AMBANG_BIN)]):.3f}"
      f"-{np.nanmax(AMBANG_BIN[np.isfinite(AMBANG_BIN)]):.3f})")
print(f"distribusi referensi: median p={np.median(p_ref):.4f}, "
      f"p99={np.quantile(p_ref, 0.99):.4f}, maks={p_ref.max():.4f}")

# ----------------------------------------------- ambang dari beban harian
# Beban 3 kabupaten/hari dari 519 = kuantil 1 - 3/519 pada distribusi referensi.
AMBANG = {}
for nama, per_hari in [("pantau", 8), ("siaga", 5), ("waspada", 3)]:
    q = 1.0 - per_hari / len(siap)
    AMBANG[nama] = {"indeks": float(q), "kab_per_hari_target": per_hari,
                    "p_mentah": float(np.quantile(p_ref, q))}
print("\nambang alarm (dikalibrasi ke beban operasional makalah):")
for k, v in AMBANG.items():
    print(f"  {k:9s} indeks >= {v['indeks']:.4f}  (~{v['kab_per_hari_target']} kabupaten/hari)")

# -------------------------------------------------- riwayat longsor tercatat
pv = pd.read_csv(_os.path.join(ROOT, "pvmbg_field_reports.csv"))
pv["date"] = pd.to_datetime(pv["date_occurred"], errors="coerce")
pv = pv.dropna(subset=["date"])
pv = pv[(pv.date >= "2018-01-01") & (pv.date <= "2024-12-31")]
gpv = gpd.GeoDataFrame(pv, geometry=gpd.points_from_xy(pv["long"], pv.lat), crs="EPSG:4326")
jj = gpd.sjoin(gpv, kab[["kode", "geometry"]], how="left", predicate="within")
jj = jj[~jj.index.duplicated(keep="first")].dropna(subset=["kode"])
riwayat = jj.groupby("kode").size().rename("n_longsor_tercatat")
siap = siap.merge(riwayat, on="kode", how="left")
siap["n_longsor_tercatat"] = siap.n_longsor_tercatat.fillna(0).astype(int)
print(f"\nkabupaten dengan riwayat longsor tercatat: "
      f"{(siap.n_longsor_tercatat > 0).sum()}/{len(siap)}")

# ------------------------------------------------------------------ simpan
meta_cols = ["kode", "shapeName", "provinsi", "plat", "plon",
             "n_longsor_tercatat"] + STAT_COLS
siap[meta_cols].rename(columns={"shapeName": "nama"}).to_parquet(
    _os.path.join(OUT, "kabupaten.parquet"), index=False)

joblib.dump({"rf": rf, "gb": gb, "boot": boot, "iso": iso},
            _os.path.join(OUT, "model.joblib"), compress=3)
np.save(_os.path.join(OUT, "kuantil_referensi.npy"), kuantil)
if subjam:
    np.savez_compressed(_os.path.join(OUT, "hujan_jam.npz"),
                        **{f"{k}__{w}": subjam[k][w]
                           for k in siap.kode if k in subjam
                           for w in hujan_fitur.JENDELA_SUB})
np.savez_compressed(
    _os.path.join(OUT, "klimatologi.npz"),
    kode=np.array(list(siap.kode)),
    **{f"w{w}": np.stack([hujan_fitur.ringkas_klimatologi(klim[k])[w]
                          for k in siap.kode]) for w in WINDOWS})
json.dump({k: series[k].tolist() for k in siap.kode},
          open(_os.path.join(OUT, "hujan.json"), "w"))
json.dump({
    "FEAT": FEAT, "STAT_COLS": STAT_COLS, "RAIN": RAIN, "WINDOWS": WINDOWS,
    "N_KUANTIL_KLIM": hujan_fitur.N_KUANTIL,
    "PREV_LATIH": prev_latih, "PREV_ASLI": prev_asli, "PROB_MAKS": prob_maks,
    "TEPI_BIN": [float(v) for v in TEPI_BIN],
    "AMBANG_BIN": [float(v) for v in AMBANG_BIN],
    "K_BOOTSTRAP": ketidakpastian.K,
    "AMBANG": AMBANG, "tgl_mulai": "2018-01-01", "tgl_akhir": "2024-12-31",
    "n_kabupaten": int(len(siap)), "n_referensi": N_REFERENSI,
    "n_latih": int(len(df)), "n_positif_latih": int(y.sum()),
}, open(_os.path.join(OUT, "konfig.json"), "w"), indent=2)

for f in sorted(_os.listdir(OUT)):
    print(f"  {f:26s} {_os.path.getsize(_os.path.join(OUT, f))/1e6:7.2f} MB")
print("\nbundel siap di produk/bundel/")
