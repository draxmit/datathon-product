# -*- coding: utf-8 -*-
"""Dasbor SIGAP-Longsor -- server web mandiri (tanpa Streamlit).

Lapisan tampilan saja: tidak ada satu pun angka risiko yang dihitung di berkas
ini. Semuanya berasal dari sigap.py dan distribusi.py -- modul yang sama persis
yang dipakai dasbor Streamlit di produk/app.py dan yang diuji di makalah --
supaya angka yang dilihat pengguna tidak pernah bisa berbeda antar antarmuka.

Kenapa ada dua antarmuka:

    produk/app.py       Streamlit. Tetap berjalan, tetap tervalidasi.
    produk/dasbor/      Ini. Kendali penuh atas tiap piksel.

Streamlit menggambar sidebar, kartu, tab, dan tabelnya sendiri; menyetelnya
berarti menimpa kelas emotion berhash yang berganti tiap rilis. Di sini tidak
ada satu pun elemen yang tidak ditulis sendiri.

Ketergantungan: TIDAK ADA yang baru. Starlette, Uvicorn, dan Jinja2 sudah
terpasang sebagai dependensi Streamlit, jadi berkas ini tidak menambah satu
baris pun ke requirements.txt.

Jalankan:

    python produk/dasbor/server.py
    # lalu buka http://127.0.0.1:8530
"""
import json
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_PRODUK = os.path.dirname(_HERE)
sys.path.insert(0, _PRODUK)

import numpy as np
import pandas as pd
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.gzip import GZipMiddleware
from starlette.responses import HTMLResponse, JSONResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles
from starlette.templating import Jinja2Templates

import distribusi
import peta
import sigap

TEMPLAT = Jinja2Templates(directory=os.path.join(_HERE, "templat"))

BULAN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli",
         "Agustus", "September", "Oktober", "November", "Desember"]


def tgl_panjang(t):
    t = pd.Timestamp(t)
    return f"{t.day} {BULAN[t.month - 1]} {t.year}"


# --------------------------------------------------------------------- cache
# Bundel dan peta dimuat sekali per proses. Keduanya mahal -- model joblib 24 MB
# dan proyeksi 519 poligon -- dan tidak berubah selama proses hidup.
_BUNDEL = {}
_PETA = None
_SKOR = {}


def bundel(mode="arsip"):
    if mode not in _BUNDEL:
        cfg, model, kab, kuantil, seri, tanggal, _, _ = sigap.muat(mode)
        geo_kurva = pd.read_csv(os.path.join(sigap.BUNDEL, "kurva_operasional.csv"))
        jm = os.path.join(sigap.BUNDEL, "metrik.json")
        metrik = (json.load(open(jm, encoding="utf-8"))
                  if os.path.exists(jm) else None)
        # Hujan nasional harian: dijumlahkan sekali, dipakai tiap tanggal.
        total = np.zeros(len(tanggal))
        for s in seri.values():
            total += s
        _BUNDEL[mode] = dict(cfg=cfg, kab=kab, seri=seri, tanggal=tanggal,
                             kurva=geo_kurva, metrik=metrik, hujan_nasional=total)
    return _BUNDEL[mode]


def peta_svg():
    global _PETA
    if _PETA is None:
        _PETA = peta.bangun()
    return _PETA


def skor(tgl, mode="arsip"):
    kunci = (str(tgl), mode)
    if kunci not in _SKOR:
        # Cache dibatasi supaya sesi panjang yang menelusuri banyak tanggal
        # tidak menumpuk ratusan DataFrame 519 baris di memori.
        if len(_SKOR) > 24:
            _SKOR.clear()
        _SKOR[kunci] = sigap.skor_harian(tgl, mode)
    return _SKOR[kunci]


def _bersih(v):
    """numpy -> Python asli, NaN -> None.

    JSON tidak punya NaN. Membiarkannya lolos menghasilkan token `NaN` telanjang
    yang membuat JSON.parse() di peramban melempar galat dan seluruh halaman
    berhenti kosong -- tanpa satu pun pesan yang menjelaskan kenapa.
    """
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.floating, float)):
        f = float(v)
        return None if (pd.isna(f) or np.isinf(f)) else f
    if isinstance(v, (np.bool_, bool)):
        return bool(v)
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return None
    return v


# Kolom yang benar-benar dipakai layar. Mengirim seluruh 40+ kolom skor_harian
# akan melipatgandakan muatan tanpa satu pun tambahan yang tampil.
_KOLOM = ["kode", "nama", "indeks", "tingkat", "hujan_3h", "where_pct",
          "when_pct", "tingkat_bukti", "n_longsor_tercatat", "probabilitas",
          "satu_dari", "porsi_hujan", "indeks_bawah", "indeks_atas",
          "kepercayaan"]


def _baris_json(s):
    ada = [c for c in _KOLOM if c in s.columns]
    keluar = []
    for r in s[ada].itertuples(index=False):
        d = {k: _bersih(v) for k, v in zip(ada, r)}
        keluar.append(d)
    return keluar


def data_hari(tgl, mode):
    """Seluruh yang dibutuhkan layar untuk satu tanggal, dalam satu muatan.

    Anggaran verifikasi SENGAJA tidak ikut di sini. Ambang batas dihitung dari
    anggaran lewat rumus yang sama di sisi klien, sehingga menggeser slider
    tidak menuntut satu pun perjalanan ke server: daftarnya berubah pada frame
    berikutnya, bukan setelah seluruh halaman dirender ulang. Ini satu-satunya
    alasan terpenting antarmuka ini tidak memakai Streamlit.
    """
    b = bundel(mode)
    s = skor(tgl, mode)
    s = s.copy()
    s["provinsi_id"] = [sigap.prov_id(p) for p in s.provinsi]
    baris = _baris_json(s)
    for d, p in zip(baris, s.provinsi_id):
        d["provinsi"] = p

    k = int(np.searchsorted(b["tanggal"], pd.Timestamp(tgl)))
    k = min(max(k, 0), len(b["tanggal"]) - 1)
    return {
        "tanggal": str(pd.Timestamp(tgl).date()),
        "tanggal_panjang": tgl_panjang(tgl),
        "mode": mode,
        "n_kabupaten": int(b["cfg"]["n_kabupaten"]),
        "hujan_nasional": float(b["hujan_nasional"][k]),
        "ada_probabilitas": bool(s.probabilitas.notna().any())
        if "probabilitas" in s.columns else False,
        "baris": baris,
    }


# ----------------------------------------------------------------- endpoint
async def halaman(request):
    b = bundel("arsip")
    info = sigap.info_terkini()
    pm = peta_svg()
    cfg = b["cfg"]
    # Kurva operasional dikirim penuh: ia dipakai untuk menggambar grafik
    # kapasitas DAN untuk membaca tolok ukur peringkat tiap kali slider
    # bergeser, keduanya di sisi klien.
    kurva = b["kurva"][["kab_per_hari", "recall", "n_tertangkap", "n_positif"]]
    awal = data_hari("2024-03-07", "arsip")

    # Dua konfigurasi negatif dicari di sini, bukan di templat: Jinja tidak
    # punya uji pencocokan substring bawaan, dan menambah filter khusus untuk
    # dua baris tidak sepadan.
    def _protokol(fragmen):
        for p in (b["metrik"] or {}).get("protokol", []):
            if fragmen in p.get("nama", ""):
                return p
        return None

    return TEMPLAT.TemplateResponse(request, "index.html", {
        "peta": pm,
        "jalur_json": json.dumps(pm["jalur"], separators=(",", ":")),
        "awal_json": json.dumps(awal, separators=(",", ":")),
        "kurva_json": kurva.to_json(orient="records", double_precision=4),
        "tingkat_json": json.dumps(sigap.TINGKAT, ensure_ascii=False),
        "bukti_json": json.dumps(sigap.BUKTI, ensure_ascii=False),
        "metrik": b["metrik"],
        "metrik_json": json.dumps(b["metrik"], ensure_ascii=False),
        "batasan": sigap.BATASAN,
        "cfg": cfg,
        "info_kini": info,
        "tgl_akhir_arsip": cfg["tgl_akhir"],
        "konfa": _protokol("Konfig A"),
        "konfb": _protokol("Konfig B"),
    })


async def api_hari(request):
    tgl = request.query_params.get("tgl", "2024-03-07")
    mode = request.query_params.get("mode", "arsip")
    if mode not in ("arsip", "terkini"):
        mode = "arsip"
    try:
        return JSONResponse(data_hari(tgl, mode))
    except Exception as e:
        # Petugas piket bukan pengembang: yang dikirim adalah apa yang rusak
        # dan langkah berikutnya, bukan traceback.
        return JSONResponse({
            "galat": "Skor untuk tanggal ini tidak dapat dihitung.",
            "saran": ("Tanggal mungkin di luar arsip, atau deret hujan untuk "
                      "sebagian kabupaten tidak lengkap. Coba tanggal lain."),
            "rincian": f"{type(e).__name__}: {e}"}, status_code=400)


async def api_kabupaten(request):
    """Taklimat satu kabupaten: narasi deterministik + deret hujan 60 hari."""
    kode = request.path_params["kode"]
    tgl = request.query_params.get("tgl", "2024-03-07")
    mode = request.query_params.get("mode", "arsip")
    try:
        b = bundel(mode)
        s = skor(tgl, mode)
        cocok = s[s.kode.astype(str) == str(kode)]
        if cocok.empty:
            return JSONResponse({"galat": "Kabupaten tidak ditemukan."},
                                status_code=404)
        baris = cocok.iloc[0]
        # Nama provinsi disetarakan dulu dengan yang tampil di daftar: tanpa
        # ini judul taklimat menulis "West Java" di bawah pilihan yang berbunyi
        # "Jawa Barat". Hanya salinan tampilan yang diubah.
        tampil = baris.copy()
        tampil["provinsi"] = sigap.prov_id(baris.provinsi)
        fakta = sigap.ringkas_kabupaten(tampil, tgl, mode)

        k = int(np.searchsorted(b["tanggal"], pd.Timestamp(tgl)))
        w = slice(max(0, k - 59), k + 1)
        seri = b["seri"][baris.kode][w]
        tgl_seri = [str(pd.Timestamp(t).date()) for t in b["tanggal"][w]]
        return JSONResponse({
            "fakta": {k_: _bersih(v) for k_, v in fakta.items()},
            "narasi": sigap.narasi(fakta),
            "hujan": {"tanggal": tgl_seri,
                      "nilai": [float(x) for x in seri]},
        })
    except Exception as e:
        return JSONResponse({"galat": "Taklimat gagal disusun.",
                             "rincian": f"{type(e).__name__}: {e}"},
                            status_code=400)


async def api_distribusi(request):
    """Muatan SMS/WhatsApp/webhook -- simulasi, tidak pernah dikirim."""
    tgl = request.query_params.get("tgl", "2024-03-07")
    mode = request.query_params.get("mode", "arsip")
    try:
        budget = int(request.query_params.get("budget", 5))
    except ValueError:
        budget = 5
    try:
        b = bundel(mode)
        ambang = 1 - budget / b["cfg"]["n_kabupaten"]
        rc = distribusi.rencana(tgl, ambang, pakai_llm=False, mode=mode)
        return JSONResponse(json.loads(json.dumps(rc, default=_bersih)))
    except Exception as e:
        return JSONResponse({"galat": "Muatan distribusi gagal disusun.",
                             "rincian": f"{type(e).__name__}: {e}"},
                            status_code=400)


rute = [
    Route("/", halaman),
    Route("/api/hari", api_hari),
    Route("/api/kabupaten/{kode}", api_kabupaten),
    Route("/api/distribusi", api_distribusi),
    Mount("/statik", StaticFiles(directory=os.path.join(_HERE, "statik")),
          name="statik"),
    # Huruf dilayani dari produk/aset/, satu salinan untuk kedua antarmuka.
    # gaya.py (dasbor Streamlit) membaca berkas yang sama dari disk.
    Mount("/aset", StaticFiles(directory=os.path.join(_PRODUK, "aset")),
          name="aset"),
]

# GZip menekan 241 KB jalur peta menjadi puluhan KB. Tanpa ini muatan awal
# didominasi koordinat poligon.
app = Starlette(routes=rute,
                middleware=[Middleware(GZipMiddleware, minimum_size=800)])


if __name__ == "__main__":
    import uvicorn

    port = int(os.environ.get("PORT", 8530))
    print(f"SIGAP-Longsor — dasbor pada http://127.0.0.1:{port}")
    uvicorn.run(app, host="0.0.0.0", port=port, log_level="warning")
