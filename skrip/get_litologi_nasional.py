# -*- coding: utf-8 -*-
"""Unduh peta geologi NASIONAL dari geoportal ESDM, lalu agregasi ke kabupaten.

Makalah menyatakan layanan ini "terbukti mati total" dan karena itu litologi
hanya tersedia untuk Jawa Barat. Pernyataan itu keliru, dan penyebabnya sepele:
pemeriksaan status dilakukan terhadap host `geologi.esdm.go.id`, sedangkan
layanan yang sesungguhnya dipakai berada di `geoportal.esdm.go.id`. Host
pertama memang 404; host kedua hidup dan melayani 36.078 poligon dengan
cakupan 95-141 BT, mencakup Sumatra sampai Papua.

Pelajarannya bukan tentang geologi: klaim "sumber data mati" harus diuji
terhadap URL yang benar-benar dipakai kode, bukan terhadap nama domain yang
mirip. Kekeliruan seperti ini menghapus satu fitur dari model nasional selama
berminggu-minggu tanpa ada yang menyadarinya.

Keluaran: fraksi tiap kelas litologi per kabupaten, memakai grid titik contoh
yang sama dengan kab_fitur_tanah.py sehingga kedua berkas dapat digabung
langsung.

    python skrip/get_litologi_nasional.py
"""
import json
import os as _os
import sys
import time
import urllib.parse
import urllib.request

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
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import geopandas as gpd
import numpy as np
import pandas as pd
from rasterio.features import rasterize
from rasterio.transform import from_origin

ROOT = _os.path.join(_PROJ, "data")
MENTAH = _os.path.join(ROOT, "litologi_nasional.geojson")
KELUAR = _os.path.join(ROOT, "kab_fitur_litologi.csv")
BASE = ("https://geoportal.esdm.go.id/gis4/rest/services/BGS_PM/"
        "Geologi_Litologi/MapServer/0/query")
HAL = 500          # halaman kecil; digabung dengan generalisasi geometri di bawah
RES = 0.02          # derajat, sama dengan kab_fitur_tanah.py

# Pengelompokan dilakukan atas `remark`, BUKAN `namobj`. Percobaan pertama
# memakai namobj dan menghasilkan 50% wilayah tak terklasifikasi, karena
# namobj berisi nama formasi ("Besser Formation", "Warukin Formation") --
# nama tempat, bukan jenis batuan. Deskripsi litologi sebenarnya ada di
# `remark` dan berbahasa Indonesia ("Endapan Talus", "Terumbu Koral Kuarter").
#
# Satuan formasi sengaja tidak dipakai langsung sebagai kategori: banyak
# formasi hanya muncul di satu kabupaten, sehingga model akan menghafalnya
# sebagai penanda lokasi alih-alih sifat batuan.
KELAS = [
    ("aluvium", ["aluvi", "alluv", "endapan permukaan", "endapan talus", "talus",
                 "endapan pantai", "undak", "koluvi", "rombakan", "endapan sungai",
                 "endapan danau", "endapan rawa"]),
    ("vulkanik", ["gunungapi", "gunung api", "volcan", "vulkan", "tuf", "tufa",
                  "lava", "lahar", "piroklastik", "andesit", "basal", "dasit",
                  "riolit", "breksi gunungapi", "aglomerat"]),
    ("sedimen_klastik", ["batupasir", "batulempung", "batulanau", "serpih",
                         "konglomerat", "greywacke", "batulumpur", "napal",
                         "sandstone", "claystone", "shale", "wacke"]),
    ("karbonat", ["batugamping", "gamping", "terumbu", "koral", "dolomit",
                  "karbonat", "limestone", "kalkarenit"]),
    ("intrusi", ["granit", "diorit", "granodiorit", "gabro", "terobosan",
                 "intrusi", "plutonik", "monzonit", "syenit", "peridotit",
                 "ultrabasa", "ofiolit", "serpentinit"]),
    ("metamorf", ["sekis", "genes", "gneiss", "filit", "batusabak", "sabak",
                  "marmer", "malihan", "metamorf", "kuarsit", "melange",
                  "melang", "kompleks batuan", "schist"]),
]

# Umur batuan dipakai sebagai blok fitur terpisah. Ia bukan pengganti litologi
# melainkan pelengkap: batuan tua umumnya lebih terkekarkan dan lebih lapuk,
# dan `umurobj` terisi jauh lebih rapi daripada deskripsi litologi.
UMUR = {"kuarter": ["kuarter", "quarter", "holosen", "plistosen", "pleistosen"],
        "tersier": ["neogen", "paleogen", "tersier", "miosen", "pliosen",
                    "oligosen", "eosen", "paleosen"],
        "mesozoikum": ["kapur", "cretaceous", "jura", "jurassic", "trias",
                       "triassic", "mesozo"],
        "pratersier_tua": ["perm", "karbon", "devon", "silur", "ordovi",
                           "kambrium", "prakambrium", "paleozo"]}


def _cocok(teks, tabel):
    t = str(teks or "").lower()
    for nm, kunci in tabel:
        if any(k in t for k in kunci):
            return nm
    return None


def kelas_dari(remark, namobj):
    """remark lebih dulu; namobj hanya cadangan bila remark kosong."""
    return (_cocok(remark, KELAS) or _cocok(namobj, KELAS) or "lain")


def umur_dari(umurobj):
    return _cocok(umurobj, list(UMUR.items())) or "umur_lain"


def ambil_semua():
    if _os.path.exists(MENTAH):
        print(f"memakai unduhan yang sudah ada: {MENTAH}")
        return gpd.read_file(MENTAH)

    fitur, offset, t0 = [], 0, time.time()
    while True:
        # maxAllowableOffset WAJIB. Tanpa generalisasi, satu halaman berisi 200
        # poligon pun tidak selesai dalam lima menit -- geometri peta geologi
        # sangat rinci. Pada 0,005 derajat (~550 m) halaman 500 poligon selesai
        # dalam hitungan detik, dan itu masih empat kali lebih halus daripada
        # grid contoh 0,02 derajat yang dipakai untuk agregasi, sehingga
        # penyederhanaannya tidak menggeser fraksi kelas per kabupaten.
        q = urllib.parse.urlencode({
            "where": "1=1", "outFields": "namobj,umurobj,remark", "returnGeometry": "true",
            "outSR": 4326, "f": "geojson", "maxAllowableOffset": 0.005,
            "geometryPrecision": 5,
            "resultOffset": offset, "resultRecordCount": HAL,
        })
        for coba in range(4):
            try:
                r = urllib.request.Request(BASE + "?" + q,
                                           headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(r, timeout=300) as resp:
                    d = json.loads(resp.read())
                break
            except Exception as e:
                print(f"    {type(e).__name__}, ulang {coba+1}/4", flush=True)
                time.sleep(10 * (coba + 1))
        else:
            print("    menyerah pada offset", offset)
            break

        f = d.get("features", [])
        fitur.extend(f)
        print(f"  {len(fitur)} poligon  ({time.time()-t0:.0f}s)", flush=True)
        if len(f) < HAL:
            break
        offset += HAL

    gdf = gpd.GeoDataFrame.from_features(fitur, crs="EPSG:4326")
    gdf.to_file(MENTAH, driver="GeoJSON")
    print(f"disimpan mentah: {MENTAH} ({_os.path.getsize(MENTAH)/1e6:.0f} MB)")
    return gdf


def main():
    lit = ambil_semua()
    lit = lit[lit.geometry.notna() & ~lit.geometry.is_empty].copy()
    remark = lit["remark"] if "remark" in lit.columns else pd.Series([None] * len(lit))
    lit["kelas"] = [kelas_dari(r, n) for r, n in zip(remark, lit.namobj)]
    lit["umur"] = lit.umurobj.map(umur_dari)
    print(f"\n{len(lit)} poligon | sebaran kelas litologi:")
    print(lit.kelas.value_counts().to_string())
    print("\nsebaran umur:")
    print(lit.umur.value_counts().to_string())
    tak = lit[lit.kelas == "lain"]
    if len(tak) and "remark" in tak.columns:
        print(f"\nremark yang belum terklasifikasi ({len(tak)} poligon), 12 teratas:")
        print(tak["remark"].dropna().value_counts().head(12).to_string())

    kab = gpd.read_file(_os.path.join(ROOT, "kabupaten_idn.geojson"))
    kab["kode"] = kab.shapeID.astype(str)
    kab["zid"] = np.arange(1, len(kab) + 1)
    zmap = dict(zip(kab.zid, kab.kode))

    W, S, E, N = kab.total_bounds
    W, S = np.floor(W / RES) * RES, np.floor(S / RES) * RES
    E, N = np.ceil(E / RES) * RES, np.ceil(N / RES) * RES
    nx, ny = int(round((E - W) / RES)), int(round((N - S) / RES))
    tr = from_origin(W, N, RES, RES)

    zone = rasterize([(g, z) for g, z in zip(kab.geometry, kab.zid)],
                     out_shape=(ny, nx), transform=tr, fill=0, dtype="int32")
    rr, cc = np.nonzero(zone)
    zid = zone[rr, cc]
    del zone
    titik = gpd.GeoDataFrame(
        {"zid": zid},
        geometry=gpd.points_from_xy(W + (cc + 0.5) * RES, N - (rr + 0.5) * RES),
        crs="EPSG:4326")
    print(f"\ntitik contoh: {len(titik):,}")

    # Gabung spasial titik x poligon litologi. Satu titik bisa jatuh di lebih
    # dari satu poligon pada garis batas; yang pertama dipertahankan agar tiap
    # titik menyumbang bobot satu, bukan dua.
    j = gpd.sjoin(titik, lit[["kelas", "umur", "geometry"]], how="left",
                  predicate="within")
    j = j[~j.index.duplicated(keep="first")]
    print(f"titik tercakup litologi: {j.kelas.notna().mean()*100:.0f}%")

    # Dua blok fraksi: jenis batuan dan umur batuan. Umur bukan pengganti
    # litologi melainkan pelengkap yang jauh lebih rapi terisi, dan bermakna
    # fisik sendiri -- batuan tua umumnya lebih terkekarkan dan lebih lapuk.
    out = None
    for kolom, prefiks, daftar in [
            ("kelas", "lit", [nm for nm, _ in KELAS] + ["lain"]),
            ("umur", "umur", list(UMUR) + ["umur_lain"])]:
        tab = (j.assign(**{kolom: j[kolom].fillna("takterpetakan")})
                 .pivot_table(index="zid", columns=kolom, aggfunc="size", fill_value=0))
        frak = tab.div(tab.sum(axis=1), axis=0)
        blok = pd.DataFrame({"kode": [zmap[z] for z in frak.index]})
        for nm in daftar:
            blok[f"{prefiks}_{nm}"] = frak[nm].values if nm in frak else 0.0
        out = blok if out is None else out.merge(blok, on="kode")

    out.to_csv(KELUAR, index=False)
    print(f"\n{len(out)} kabupaten x {len(out.columns)-1} fitur -> {KELUAR}")
    print(out.drop(columns="kode").describe().T[["mean", "max"]].round(3).to_string())


if __name__ == "__main__":
    main()
