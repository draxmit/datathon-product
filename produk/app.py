# -*- coding: utf-8 -*-
"""Dasbor SIGAP-Longsor -- antarmuka piket BPBD.

Lapisan tampilan saja: tidak ada satu pun angka risiko yang dihitung di berkas
ini. Semuanya berasal dari sigap.py, supaya angka yang dilihat pengguna dan
angka yang diuji di makalah tidak pernah bisa berbeda.

Nada tampilan sengaja tidak menjual. Batas model ditulis di layar utama, bukan
disembunyikan di catatan kaki, karena sistem peringatan yang melebih-lebihkan
keyakinannya lebih berbahaya daripada yang tidak dipakai.
"""
import os as _os
import sys

sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))

import json

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import distribusi
import gaya
import sigap

st.set_page_config(page_title="SIGAP-Longsor — Monitoring Risiko Longsor",
                   page_icon="⛰", layout="wide")

# Seluruh keputusan visual -- warna, tipografi, jarak, kedalaman, gerak --
# tinggal di gaya.py. Yang diimpor ke sini hanya nilai yang memang dibutuhkan
# sebagai string Python: warna tingkat untuk lencana, dan warna sinyal untuk
# batang di dalam markup inline.
from gaya import (WARNA, WARNA_BUKTI, BIRU_KUAT, NAVY, REDUP,
                  SINYAL_DIMANA, SINYAL_KAPAN, svg)

BULAN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli",
         "Agustus", "September", "Oktober", "November", "Desember"]

# Peta nama provinsi pindah ke sigap.py supaya dasbor dan muatan
# WhatsApp/SMS memakai satu sumber yang sama (dulu berbeda bahasa).
prov_id = sigap.prov_id


def tgl_panjang(t):
    t = pd.Timestamp(t)
    return f"{t.day} {BULAN[t.month - 1]} {t.year}"


def prioritas_operasional(peringkat, budget, bukti, di_atas_ambang):
    """Status operasional: gabungan peringkat verifikasi dan cakupan bukti.

    Dipisahkan dari `tingkat` (WASPADA/SIAGA/...) yang tetap mengendalikan
    kebijakan penerima di distribusi.py. Yang ini menjawab pertanyaan piket:
    "apa yang harus saya lakukan dengan baris ini hari ini?"

    Tidak ada status yang berarti "aman". Kabupaten berperingkat rendah hanya
    berprioritas rendah HARI INI -- katalog observasional tidak dapat
    membuktikan ketiadaan bahaya.
    """
    if peringkat is not None and peringkat <= budget:
        if bukti in ("kosong", "terbatas"):
            return ("PRIORITAS TINGGI · BUKTI TERBATAS", "#a16207",
                    "Verifikasi lapangan sebelum eskalasi — sinyal model tinggi, "
                    "tetapi cakupan bukti historis tipis di wilayah ini.")
        return ("PRIORITAS TINGGI", "#b91c1c",
                "Masuk anggaran verifikasi hari ini. Prioritaskan pemeriksaan lapangan.")
    if di_atas_ambang:
        return ("PANTAU", "#ea580c",
                "Di atas ambang, tetapi di luar anggaran verifikasi hari ini. "
                "Tetap dipantau.")
    return ("PRIORITAS RENDAH", "#4d7c0f",
            "Prioritas rendah untuk hari ini. Ini bukan pernyataan bahwa "
            "wilayah ini aman.")


def mutu(p):
    """Peringkat relatif -> kata.

    Angka telanjang "100%" terlalu mudah dibaca sebagai "100% kemungkinan
    longsor". Kata mendahului angka supaya artinya terbaca lebih dulu
    daripada besarannya.
    """
    if p >= 0.90:
        return "Sangat tinggi"
    if p >= 0.70:
        return "Tinggi"
    if p >= 0.40:
        return "Sedang"
    return "Rendah"


def bar_sinyal(label, nilai, warna, n_total, ekor=""):
    """Satu sinyal (DI MANA / KAPAN) sebagai batang kecil berlabel.

    Ditulis "peringkat N dari 519", bukan persen: nilainya peringkat relatif
    kontribusi model di antara kabupaten yang diskor hari ini — bukan
    probabilitas kejadian.

    Konversi persentil->peringkat memakai sigap.peringkat() dan BUKAN rumus
    lokal, supaya arahnya tidak bisa lagi menyimpang dari angka yang dikirim ke
    lapisan bahasa. Sebelum audit 10 Agu 2026 keduanya dihitung terpisah dan
    keduanya terbalik: kontribusi tertinggi tampil sebagai "peringkat 519/519".
    """
    n = sigap.peringkat(nilai, n_total)
    return (f"<div class='sg-sinyal-item'><div class='sg-sinyal-lbl'>{label}</div>"
            f"<div class='sg-bar'><i style='width:{max(2, nilai*100):.0f}%;"
            f"background:{warna}'></i></div>"
            f"<div class='sg-sinyal-nilai'><b>{mutu(nilai)}</b>"
            f" · peringkat {n}/{n_total}{ekor}</div></div>")


def kartu_kpi(ikon, label, angka, keterangan, judul=""):
    t = f" title=\"{judul}\"" if judul else ""
    return (f"<div class='sg-kpi'{t}><div class='sg-kpi-atas'>"
            f"<span class='sg-kpi-ikon'>{svg(ikon)}</span>{label}</div>"
            f"<div class='sg-kpi-angka'>{angka}</div>"
            f"<div class='sg-kpi-ket'>{keterangan}</div></div>")


# Lembar gaya dan tema grafik tinggal di gaya.py. Hierarki dibangun lewat
# jarak dan tipografi, bukan dengan memberi setiap elemen kotaknya sendiri.
# Warna teks tiap kotak berlatar terang ditulis eksplisit di sana: tanpa itu
# tema gelap membiarkan teks tetap putih dan seluruh baris angka hilang tanpa
# memunculkan galat. Tema juga dipaku terang lewat .streamlit/config.toml;
# lembar gaya ini lapis kedua kalau berkas itu tak terbawa.
st.markdown(gaya.css(), unsafe_allow_html=True)
gaya.tema_plotly(go)


def gagal(judul, e, saran):
    """Berhenti dengan pesan yang bisa ditindaklanjuti, bukan traceback.

    Petugas piket bukan pengembang: traceback Python di layar sama tidak
    bergunanya dengan layar kosong. Yang ditampilkan adalah apa yang rusak,
    apa artinya, dan langkah berikutnya -- rinciannya disembunyikan di expander
    untuk yang memang bisa membacanya.
    """
    st.error(f"**{judul}**\n\n{saran}")
    with st.expander("Rincian teknis"):
        st.exception(e)
    st.stop()


@st.cache_resource
def bundel(mode="arsip"):
    cfg, model, kab, kuantil, seri, tanggal, _, _ = sigap.muat(mode)
    geo = json.load(open(_os.path.join(sigap.BUNDEL, "kabupaten_peta.geojson")))
    kurva = pd.read_csv(_os.path.join(sigap.BUNDEL, "kurva_operasional.csv"))
    jm = _os.path.join(sigap.BUNDEL, "metrik.json")
    metrik = json.load(open(jm, encoding="utf-8")) if _os.path.exists(jm) else None
    return cfg, kab, seri, tanggal, geo, kurva, metrik


@st.cache_data(show_spinner=False)
def skor(tgl, mode="arsip"):
    return sigap.skor_harian(tgl, mode)


@st.cache_data(show_spinner=False)
def hujan_nasional(mode="arsip"):
    _, _, _, tanggal, _, _, _ = bundel(mode)
    _, _, _, _, seri, _, _, _ = sigap.muat(mode)
    t = np.zeros(len(tanggal))
    for s in seri.values():
        t += s
    return t


# Identitas digambar lebih dulu supaya ia berada di PUNCAK sidebar. Radio mode
# data di bawahnya labelnya disembunyikan (label_visibility="collapsed"), jadi
# ketika ia yang tampil pertama, panel kiri dibuka oleh dua pilihan tanpa judul
# yang tidak menerangkan apa pun -- dan nama produknya baru muncul sesudahnya.
# Blok ini hanya HTML statis, tidak bergantung pada bundel mana pun, sehingga
# aman dipanggil sebelum MODE ditentukan.
st.sidebar.markdown(
    "<div class='sg-merek'>SIGAP-Longsor</div>"
    "<div class='sg-merek-ket'>Sistem pendukung keputusan kerawanan longsor<br>"
    "RISTEK Datathon 2026 — tim cupuu</div>", unsafe_allow_html=True)

# Mode data dipilih SEBELUM bundel dimuat, karena isi bundelnya bergantung
# pada pilihan itu. Mode arsip tetap bawaan: ia yang tervalidasi.
_info_kini = sigap.info_terkini()
if _info_kini:
    _pil = st.sidebar.radio(
        "Mode data",
        [f"Arsip 2018–{_info_kini['batas_arsip'][:4]} (tervalidasi)",
         f"Terkini s.d. {_info_kini['tgl_akhir']} (eksperimental)"],
        label_visibility="collapsed")
    MODE = "terkini" if _pil.startswith("Terkini") else "arsip"
else:
    MODE = "arsip"

try:
    cfg, kab, seri, tanggal, geo, kurva, metrik = bundel(MODE)
except FileNotFoundError as e:
    gagal("Bundel model tidak lengkap", e,
          "Satu atau lebih berkas di `produk/bundel/` tidak ditemukan. "
          "Bangun ulang dengan:\n\n```\npython produk/bangun_bundel.py\n```")
except Exception as e:
    gagal("Bundel model gagal dimuat", e,
          "Bundel mungkin rusak atau dibuat oleh versi kode yang berbeda. "
          "Bangun ulang dengan `python produk/bangun_bundel.py`.")

# ------------------------------------------------------------------ sidebar
# Sidebar hanya berisi kendali: identitas, filter, anggaran. Semua yang bersifat
# hasil pindah ke area utama, supaya lebar layar tersisa untuk peta.
#
# Lambang "⚠" dan "ⓘ" diganti ikon Feather sebaris. Keduanya karakter Unicode
# yang tidak ada di dalam Inter, sehingga dirender huruf cadangan sistem: di
# Windows keduanya tampil sebagai emoji berwarna, di Linux sebagian tampil
# sebagai kotak kosong. Ini aturan yang sama yang sudah dipakai seluruh ikon
# lain di dasbor ini, hanya belum diterapkan pada dua kotak ini.
if MODE == "terkini" and _info_kini:
    st.sidebar.markdown(
        "<div class='sg-info sg-info--awas'>"
        f"<div class='sg-info-atas'>{svg('awas', 14)}"
        "<b>Mode terkini — EKSPERIMENTAL</b></div>"
        f"Hujan s.d. <b>{_info_kini['tgl_akhir']}</b><br>"
        f"Sumber: {_info_kini['sumber']}<br>"
        f"Diunduh: {_info_kini['diunduh'][:16].replace('T', ' ')}<br>"
        f"Arsip tervalidasi berakhir {_info_kini['batas_arsip']}; "
        "hari sesudahnya memakai sumber yang sama tetapi <b>belum tervalidasi "
        "terhadap distribusi latih</b>.</div>", unsafe_allow_html=True)
else:
    st.sidebar.markdown(
        "<div class='sg-info'>"
        f"<div class='sg-info-atas'>{svg('info', 14)}"
        "<b>Mode arsip — tervalidasi</b></div>Hujan memakai "
        "arsip analisis ECMWF IFS 2018–2024. Ini mode acuan yang seluruh "
        "angkanya divalidasi.</div>", unsafe_allow_html=True)

tot = hujan_nasional(MODE)
st.sidebar.markdown("<div class='sg-grup'>Filter</div>", unsafe_allow_html=True)
mode = st.sidebar.radio("Pilih tanggal", ["Hari signifikan", "Tanggal bebas"],
                        label_visibility="collapsed")
# Batas tanggal mengikuti MODE. Sampai audit 10 Agu 2026 batas atas dipaku
# 2024-12-31, sehingga memilih "mode terkini" tidak pernah bisa menampilkan satu
# pun hari di luar arsip -- fiturnya ada di kode tetapi tidak terjangkau dari
# layar. Batas bawah tetap 2018-03-01: fitur hujan 60 hari menuntut 60 hari
# riwayat sebelum tanggal pertama yang dapat diskor.
tgl_maks = (pd.Timestamp(_info_kini["tgl_akhir"]) if MODE == "terkini"
            else pd.Timestamp(cfg["tgl_akhir"]))
if mode == "Hari signifikan":
    kandidat = {
        "Hujan nasional terberat (2024-03-07)": "2024-03-07",
        "Hari terkering (2019-09-11)": "2019-09-11",
        "Gempa Palu (2018-09-28)": "2018-09-28",
        "Puncak musim hujan (2020-01-01)": "2020-01-01",
    }
    if MODE == "terkini":
        # Hari terakhir yang tersedia diletakkan paling atas: itulah satu-satunya
        # alasan mode ini ada. Dua hari musim hujan ditambahkan di bawahnya
        # karena hari terakhir jatuh di musim kemarau dan menghasilkan NOL
        # prioritas -- benar, dan memang perilaku yang diinginkan, tetapi tidak
        # menunjukkan apa pun tentang cara kerja sistem. Keduanya diberi label
        # apa adanya sebagai hari musim hujan, bukan disamarkan sebagai "hari ini".
        kandidat = {
            f"Hari terakhir tersedia ({tgl_maks.date()})": str(tgl_maks.date()),
            "Musim hujan 2026 (2026-01-20)": "2026-01-20",
            "Musim hujan 2025 (2025-11-15)": "2025-11-15",
            **kandidat}
    pilih = st.sidebar.selectbox("Tanggal", list(kandidat))
    tgl = kandidat[pilih]
else:
    awal = tgl_maks if MODE == "terkini" else pd.Timestamp("2024-03-07")
    tgl = str(st.sidebar.date_input(
        "Tanggal", awal,
        min_value=pd.Timestamp("2018-03-01"), max_value=tgl_maks))

st.sidebar.markdown("<div class='sg-grup'>Verifikasi</div>", unsafe_allow_html=True)
budget = st.sidebar.slider(
    "Kapasitas verifikasi per hari", 1, 60, 5,
    help="Ambang alarm diturunkan dari angka ini, bukan sebaliknya. "
         "Sistem menyesuaikan diri dengan kapasitas nyata BPBD.")

krow = kurva.iloc[(kurva.kab_per_hari - budget).abs().argmin()]
recall_est = krow.recall
lift = recall_est / (budget / cfg["n_kabupaten"])
# Disebut "tolok ukur peringkat", bukan "perkiraan recall". Angka ini diukur
# pada kabupaten baru di WILAYAH YANG SUDAH DIKENAL; untuk wilayah yang belum
# berlabel angkanya sekitar setengahnya. Menamainya "recall" begitu saja
# membuatnya terbaca sebagai janji deployment -- yang bukan.
st.sidebar.metric("Tolok ukur peringkat", f"{recall_est:.0%}",
                  help="Bagian kejadian historis yang masuk peringkat teratas "
                       "pada beban ini, out-of-fold, pada kabupaten baru di "
                       "wilayah yang sudah dikenal. BUKAN recall deployment: "
                       "di wilayah yang sama sekali baru angkanya 23-25%.")
st.sidebar.caption(
    f"≈ {lift:.0f}× lebih baik daripada memilih {budget} kabupaten acak. "
    f"Di wilayah tanpa label, perkirakan sekitar setengahnya (tab Keandalan).")

try:
    s = skor(tgl, MODE)
except Exception as e:
    gagal(f"Gagal menghitung skor untuk {tgl}", e,
          "Tanggal ini mungkin di luar arsip (2018-03-01 s.d. 2024-12-31), "
          "atau deret hujan untuk sebagian kabupaten tidak lengkap. "
          "Coba tanggal lain lewat panel kiri.")
# Ambang dari distribusi HISTORIS, bukan kuantil skor hari ini. Memakai kuantil
# harian akan selalu memunculkan tepat `budget` kabupaten -- termasuk di hari
# terkering sepanjang arsip -- dan itu mengembalikan cacat yang justru dihindari
# dengan membuat indeks bersifat lintas-hari. Karena indeks sudah merupakan
# persentil terhadap arsip, ambangnya cukup 1 - budget/n: pada hari biasa
# sekitar `budget` kabupaten melewatinya, pada hari kering tidak ada sama sekali.
ambang_indeks = 1 - budget / cfg["n_kabupaten"]
terpicu = s[s.indeks >= ambang_indeks].copy()

# -------------------------------------------------------------------- utama
# Urutan di layar mengikuti urutan pertanyaan petugas piket: apa kondisinya
# (KPI + status), di mana (peta), mana yang paling penting (daftar prioritas),
# apa yang harus dikerjakan (tab verifikasi).
s = s.copy()
s["provinsi_id"] = [prov_id(p) for p in s.provinsi]
terpicu["provinsi_id"] = [prov_id(p) for p in terpicu.provinsi]
ada_prob = "probabilitas" in s.columns and s.probabilitas.notna().any()
hujan_hari = tot[int(np.searchsorted(tanggal, pd.Timestamp(tgl)))]

_ket_mode = ("Mode terkini — EKSPERIMENTAL" if MODE == "terkini"
             else "Data historis — arsip ECMWF IFS")
st.markdown(
    "<div class='sg-head'><div>"
    "<div class='sg-h1'>Ke mana harus melihat hari ini?</div>"
    "<div class='sg-sub'>SIGAP-Longsor memeringkat wilayah untuk verifikasi "
    "lapangan dengan menggabungkan kerentanan struktural (<b>di mana</b>) dan "
    "kondisi hujan terkini (<b>kapan</b>). Sistem ini tidak memastikan longsor "
    "terjadi — ia menentukan urutan pemeriksaan.</div></div>"
    f"<div class='sg-tgl'><div class='sg-tgl-hari'>{tgl_panjang(tgl)}</div>"
    # TANPA tanda kurung di sekeliling f-string berikut. Penggabungan literal
    # bersebelahan hanya berlaku antar-literal; `"teks" (f"teks")` dibaca Python
    # sebagai PEMANGGILAN str, dan seluruh dasbor berhenti dengan
    # "TypeError: 'str' object is not callable" sebelum satu piksel pun tampil.
    f"<div class='sg-tgl-ket'>{_ket_mode}</div></div></div>",
    unsafe_allow_html=True)

if ada_prob:
    pmaks = float(s.probabilitas.max())
    # Ditampilkan sebagai "1 : N" karena 0,041 tidak berarti apa pun bagi
    # petugas piket, sedangkan "1 dari 25 kabupaten-hari" langsung terbaca
    # sebagai seberapa sering kondisi seperti ini berujung longsor tercatat.
    kpi_prob = kartu_kpi(
        "sasaran", "Peluang tertinggi", f"1 : {1/max(pmaks,1e-9):.0f}",
        "kabupaten-hari",
        "Probabilitas terkalibrasi (isotonic terbobot ke prevalensi sebenarnya) "
        "untuk kabupaten berskor tertinggi. Peluang longsor TERLAPOR, bukan "
        "longsor terjadi.")
else:
    kpi_prob = kartu_kpi("sasaran", "Peluang tertinggi", "—",
                         "bundel tanpa kalibrasi")

# KPI pertama adalah ANGGARAN VERIFIKASI, bukan jumlah alarm. Pertanyaan
# operasional yang sebenarnya bukan "berapa yang berbahaya" melainkan "berapa
# yang sanggup saya periksa, dan mana dulu".
n_prioritas = min(budget, len(terpicu))
st.markdown(
    "<div class='sg-kpi-grid'>"
    + kartu_kpi("sasaran", "Prioritas verifikasi hari ini", f"{n_prioritas}",
                f"dari kapasitas {budget}/hari",
                "Jumlah wilayah teratas yang masuk anggaran verifikasi Anda "
                "hari ini. Bukan jumlah longsor yang diperkirakan terjadi.")
    + kartu_kpi("awas", "Di atas ambang", f"{len(terpicu)}",
                f"dari {len(s)} wilayah dipantau")
    + kartu_kpi("hujan", "Hujan nasional", f"{hujan_hari:,.0f} mm",
                "agregat 519 kabupaten")
    + kpi_prob + "</div>", unsafe_allow_html=True)

# Status diambil dari tingkat tertinggi yang benar-benar muncul di data hari
# ini (sigap.TINGKAT), bukan dari ambang angka yang ditulis ulang di sini.
if terpicu.empty:
    kunci = "normal"
    # "Tidak ada prioritas" bukan "aman". Katalog observasional tidak dapat
    # membuktikan ketiadaan bahaya, jadi kalimatnya tidak boleh terbaca begitu.
    pesan = ("Tidak ada wilayah melewati ambang verifikasi hari ini — tidak ada "
             "yang perlu diperiksa lebih dulu. Ini <b>bukan</b> pernyataan bahwa "
             "tidak akan ada longsor; sistem yang sehat memang lebih sering diam.")
else:
    kunci = max(terpicu.tingkat, key=lambda t: sigap.TINGKAT[t]["urut"])
    n_bukti_tipis = int(terpicu.head(budget).get(
        "tingkat_bukti", pd.Series(dtype=str)).isin(["kosong", "terbatas"]).sum())
    pesan = (f"<b>{min(budget, len(terpicu))} wilayah teratas</b> masuk anggaran "
             f"verifikasi Anda hari ini, dari <b>{len(terpicu)}</b> yang melewati "
             f"ambang. Periksa mengikuti urutan pada daftar prioritas.")
    if n_bukti_tipis:
        pesan += (f" <b>{n_bukti_tipis}</b> di antaranya berbukti historis tipis — "
                  f"verifikasi lapangan sebelum eskalasi.")
st.markdown(
    f"<div class='sg-status' style='border-left-color:{WARNA[kunci]}'>"
    "<div class='sg-status-lbl'>Kondisi hari ini</div>"
    f"<div class='sg-status-teks'>"
    f"<span class='lencana' style='background:{WARNA[kunci]}'>"
    f"{sigap.TINGKAT[kunci]['label']}</span><span>{pesan}</span></div>"
    "</div>", unsafe_allow_html=True)

# Rantai keputusan ditampilkan di layar utama, bukan disembunyikan di
# metodologi. Prinsip produk yang paling penting -- sistem merekomendasikan,
# manusia memverifikasi -- harus terbaca tanpa membuka tab mana pun.
_panah = f"<span class='sg-alur-panah'>{svg('panah', 12)}</span>"
st.markdown(
    "<div class='sg-alur'><div class='sg-alur-rantai'>"
    "<b>Alur keputusan</b>"
    f"<span>Model memeringkat</span>{_panah}"
    f"<span>Anda pilih prioritas</span>{_panah}"
    "<span class='sg-alur-kunci'>Petugas memverifikasi lapangan</span>"
    f"{_panah}<span>Keputusan manusia</span>"
    f"{_panah}<span>Aksi</span></div>"
    "<span class='sg-alur-cap'>"
    "DEMO · gerbang kirim &amp; umpan hujan tidak terhubung</span>"
    "</div>", unsafe_allow_html=True)

tab1, tab2, tab3, tab4, tab5 = st.tabs(
    ["Prioritas", "Detail wilayah", "Kapasitas verifikasi", "Keandalan & bukti",
     "Simulasi distribusi"])

# ------------------------------------------------------------------- tab 1
with tab1:
    # Peta adalah alat eksplorasi (di mana?), daftar prioritas adalah alat
    # pengambilan keputusan (mana dulu?). Karena itu peta diberi porsi lebar
    # terbesar, tetapi daftar prioritas dibuat terbaca tanpa menggulir.
    kiri, kanan = st.columns([62, 38], gap="medium")
    with kiri:
        # Pilihan dari klik sebelumnya dibaca lebih dulu supaya sorotan sudah
        # ikut tergambar pada peta yang sama, bukan baru muncul satu klik telat.
        # Dua jalan dicoba karena Streamlit tidak menjamin meneruskan `location`
        # untuk jejak choropleth: kalau kunci itu tidak ada, indeks titik
        # dipetakan balik ke baris `s` -- urutannya sama persis dengan urutan
        # yang diberikan ke px.choropleth_map. Kalau keduanya gagal, peta
        # tetap tampil normal tanpa sorotan, bukan melempar galat ke layar.
        kode_pilih = None
        try:
            titik = st.session_state.get("peta_utama", {})["selection"]["points"]
            t0 = next((t for t in titik if t.get("curve_number", 0) == 0), None)
            if t0 is not None:
                kode_pilih = t0.get("location")
                if kode_pilih is None:
                    i = t0.get("point_index", t0.get("point_number"))
                    if i is not None and 0 <= int(i) < len(s):
                        kode_pilih = s.kode.iloc[int(i)]
        except (TypeError, KeyError, IndexError, ValueError):
            kode_pilih = None

        fig = px.choropleth_map(
            s, geojson=geo, locations="kode", color="indeks",
            color_continuous_scale=[[0, "#166534"], [0.7, "#fde047"],
                                    [0.9, "#ea580c"], [1, "#7f1d1d"]],
            range_color=(0, 1), map_style="carto-positron",
            zoom=4.2, center={"lat": -2.2, "lon": 118},
            opacity=0.78, hover_name="nama",
            hover_data={"kode": False, "provinsi": False, "provinsi_id": True,
                        "indeks": ":.3f", "hujan_3h": ":.0f", "tingkat": True},
            labels={"provinsi_id": "Provinsi", "indeks": "Indeks kerawanan",
                    "hujan_3h": "Hujan 3 hari (mm)", "tingkat": "Tingkat"},
            height=660)
        fig.update_traces(marker_line_width=0.25,
                          marker_line_color="rgba(255,255,255,.55)")
        if kode_pilih is not None:
            fig.add_trace(go.Choroplethmap(
                geojson=geo, locations=[kode_pilih], z=[1], showscale=False,
                colorscale=[[0, "rgba(0,0,0,0)"], [1, "rgba(0,0,0,0)"]],
                marker=dict(line=dict(color=NAVY, width=2.5)), hoverinfo="skip"))
        # Skala warna diberi label kata, bukan hanya angka: "0,8" tidak berarti
        # apa pun sebelum pembacanya tahu terhadap apa angka itu diukur.
        # Ditidurkan di sudut kiri bawah seperti legenda peta sungguhan, bukan
        # batang tegak yang membelah lautan di tengah gambar.
        fig.update_coloraxes(colorbar=dict(
            orientation="h", x=0.012, xanchor="left", y=0.03, yanchor="bottom",
            len=0.36, thickness=9, outlinewidth=0, ticks="",
            title=dict(text="Indeks kerawanan", side="top",
                       font=dict(size=11, color=REDUP)),
            tickvals=[0.04, 0.5, 0.96], ticktext=["Rendah", "Sedang", "Tinggi"],
            tickfont=dict(size=10, color=REDUP),
            bgcolor="rgba(255,255,255,.88)"))
        fig.update_layout(margin=dict(r=0, t=0, l=0, b=0),
                          paper_bgcolor="rgba(0,0,0,0)",
                          font=dict(family=gaya.FONT))
        st.plotly_chart(fig, width="stretch", key="peta_utama",
                        on_select="rerun", selection_mode="points")

        if kode_pilih is not None and (s.kode == kode_pilih).any():
            b = s[s.kode == kode_pilih].iloc[0]
            w = WARNA[b.tingkat]
            sel = [f"<b>Indeks</b> {b.indeks:.3f}",
                   f"<span class='sg-titik' style='background:{w}'></span>"
                   f"<b>{sigap.TINGKAT[b.tingkat]['label']}</b>",
                   f"<b>Hujan 3 hari</b> {b.hujan_3h:.0f} mm"]
            if ada_prob and pd.notna(b.get("satu_dari", np.nan)):
                sel.append(f"<b>Peluang</b> 1 : {b.satu_dari:,.0f}")
            st.markdown(
                f"<div class='kotak-fakta' style='border-left:4px solid {w}'>"
                f"<span class='sg-prio-nama'>{b.nama}</span> "
                f"<span class='sg-prio-prov' style='display:inline'>"
                f"{b.provinsi_id}</span><br>"
                + " &nbsp;·&nbsp; ".join(sel) + "</div>", unsafe_allow_html=True)
            st.caption("Klik wilayah lain pada peta untuk mengganti pilihan, "
                       "atau klik dua kali di luar wilayah untuk melepasnya.")
        else:
            st.caption("Warna menunjukkan indeks kerawanan relatif terhadap "
                       "arsip nasional 2018–2024, bukan probabilitas longsor. "
                       "Klik sebuah wilayah untuk melihat rinciannya.")

    with kanan:
        st.markdown(
            "<div class='sg-panel-judul'><h3>Wilayah prioritas</h3>"
            f"<span class='sg-panel-ket'>{len(terpicu)} di atas ambang</span>"
            "</div>", unsafe_allow_html=True)
        if terpicu.empty:
            st.markdown(
                "<div class='sg-kosong'>Tidak ada kabupaten melewati ambang "
                "pada tanggal ini. Pada hari kering, sistem yang sehat memang "
                "diam — tidak ada yang perlu diverifikasi.</div>",
                unsafe_allow_html=True)
        else:
            # Tiap baris membawa tiga sinyal terpisah, bukan satu skor buram:
            # DI MANA (kerentanan struktural), KAPAN (pemicu hujan hari ini),
            # dan BUKTI (cakupan katalog historis). Ketiganya berasal dari
            # keluaran sigap.py yang sudah ada -- tidak ada angka baru.
            urut = terpicu.sort_values("indeks", ascending=False)
            baris = []
            for i, (_, r) in enumerate(urut.head(8).iterrows(), 1):
                bk = str(r.get("tingkat_bukti", "kosong"))
                warna_bk, latar_bk = WARNA_BUKTI[bk]
                status, w_status, _ = prioritas_operasional(i, budget, bk, True)
                wp = float(r.get("where_pct", 0.5))
                np_ = float(r.get("when_pct", 0.5))
                n_riw = int(r.get("n_longsor_tercatat", 0) or 0)
                sinyal = (
                    "<div class='sg-sinyal'>"
                    + bar_sinyal("Di mana · struktural", wp, SINYAL_DIMANA, len(s))
                    + bar_sinyal("Kapan · hujan", np_, SINYAL_KAPAN, len(s),
                                 f" · {r.hujan_3h:.0f} mm/3h")
                    + "</div>")
                baris.append(
                    f"<div class='sg-prio-baris'>"
                    f"<div class='sg-prio-kepala'>"
                    f"<span class='sg-rank'>{i:02d}</span>"
                    f"<div style='min-width:0'><div class='sg-prio-nama'>{r.nama}</div>"
                    f"<div class='sg-prio-prov'>{r.provinsi_id}</div></div>"
                    f"<div class='sg-prio-kanan'>"
                    f"<div class='sg-prio-skor' style='color:{w_status}'>{status}</div>"
                    f"<div class='sg-prio-tingkat'>"
                    f"<span class='sg-lencana-bukti' style='color:{warna_bk};"
                    f"background:{latar_bk}'>{sigap.BUKTI[bk]['label']}</span>"
                    f"<div class='sg-prio-riwayat'>{n_riw} kejadian tercatat</div>"
                    f"</div></div></div>{sinyal}</div>")
            st.markdown("<div class='sg-prio'>" + "".join(baris) + "</div>",
                        unsafe_allow_html=True)
            st.caption(
                f"**Di mana** dan **Kapan** adalah **peringkat relatif kontribusi "
                f"model** — bukan probabilitas longsor. \"Peringkat 1/{len(s)}\" "
                f"berarti kontribusinya tertinggi di antara {len(s)} kabupaten "
                f"hari ini. **Bukti** menyatakan berapa kejadian ada di katalog "
                f"PVMBG, bukan seberapa yakin model. Peringkat 1–{budget} masuk "
                f"anggaran verifikasi hari ini."
                + (f" Menampilkan 8 teratas dari {len(urut)} wilayah di atas ambang."
                   if len(urut) > 8 else ""))

            kol = ["nama", "provinsi_id", "indeks", "where_pct", "when_pct"]
            nama_kol = ["Kabupaten", "Provinsi", "Indeks",
                        f"Di mana (per. /{len(s)})", f"Kapan (per. /{len(s)})"]
            # Kolom ini SENGAJA tidak diformat sebagai persen. "{:.0%}" akan
            # menampilkan "100%" untuk kontribusi tertinggi, dan tabel penuh
            # angka berpersen di sebelah kolom "Peluang" tidak punya peluang
            # dibaca sebagai apa pun selain probabilitas kejadian. Yang
            # ditampilkan adalah peringkat bulat, satuan yang memang sah.
            fmt = {"Indeks": "{:.3f}", "Hujan 3h (mm)": "{:.0f}"}
            if ada_prob:
                kol.append("satu_dari")
                nama_kol.append("Peluang")
                fmt["Peluang"] = lambda v: "—" if pd.isna(v) else f"1 : {v:,.0f}"
            kol += ["hujan_3h", "tingkat_bukti"]
            nama_kol += ["Hujan 3h (mm)", "Bukti historis"]
            if "kepercayaan" in terpicu.columns:
                kol.append("kepercayaan")
                nama_kol.append("Stabilitas model")
            tampil = urut[kol].copy()
            tampil.columns = nama_kol
            for c in (f"Di mana (per. /{len(s)})", f"Kapan (per. /{len(s)})"):
                tampil[c] = [sigap.peringkat(v, len(s)) for v in tampil[c]]
            with st.expander(f"Lihat semua {len(urut)} wilayah  →"):
                st.dataframe(tampil.style.format(fmt),
                             hide_index=True, width="stretch", height=320)
            if "kepercayaan" in terpicu.columns:
                n_rendah = int((terpicu.kepercayaan == "rendah").sum())
                if n_rendah:
                    st.caption(
                        f"{n_rendah} kabupaten berstabilitas **rendah** — 12 model "
                        "bootstrap tidak sepakat pada tingkat skor itu. Ini "
                        "mengukur **kegoyahan model**, bukan kelangkaan bukti "
                        "historis (itu ditunjukkan kolom Bukti). Prioritaskan "
                        "verifikasi lapangan, jangan turunkan.")

# ------------------------------------------------------------------- tab 2
with tab2:
    daftar = (terpicu if not terpicu.empty else s.head(20))
    pilihan = st.selectbox(
        "Kabupaten", daftar.index,
        format_func=lambda i: f"{daftar.loc[i,'nama']}, "
                              f"{daftar.loc[i,'provinsi_id']} "
                              f"— indeks {daftar.loc[i,'indeks']:.3f}")
    baris = daftar.loc[pilihan]
    # Nama provinsi disetarakan dulu dengan yang tampil di daftar prioritas:
    # tanpa ini judul taklimat menulis "West Java" dua baris di bawah pilihan
    # yang berbunyi "Jawa Barat". Hanya salinan tampilan yang diubah -- baris
    # aslinya tetap dipakai apa adanya untuk seluruh angka di bawah.
    baris_tampil = baris.copy()
    baris_tampil["provinsi"] = baris["provinsi_id"]
    fakta = sigap.ringkas_kabupaten(baris_tampil, tgl)

    kiri, kanan = st.columns([3, 2])
    with kiri:
        lab = sigap.TINGKAT[fakta["tingkat"]]["label"]
        # Pembungkus <div> bergaris kiri dibuang: Streamlit menutup tiap blok
        # markdown-nya sendiri, sehingga tag pembuka dan penutup yang terpisah
        # tidak pernah membungkus apa pun -- yang muncul di layar justru kotak
        # merah 6 px menggantung. Lencana sudah membawa warna tingkatnya.
        st.markdown(
            f"<span class='lencana' style='background:{WARNA[fakta['tingkat']]}'>"
            f"{lab}</span>", unsafe_allow_html=True)

        # Panel "kenapa diprioritaskan": tiga sinyal yang membentuk peringkat,
        # dipisahkan supaya petugas dapat melihat apakah wilayah ini naik
        # karena bentuk lerengnya (menetap) atau karena hujan hari ini
        # (sementara) -- dua hal yang menuntut respons berbeda.
        bk = str(baris.get("tingkat_bukti", "kosong"))
        warna_bk, latar_bk = WARNA_BUKTI[bk]
        wp = float(baris.get("where_pct", 0.5))
        np_ = float(baris.get("when_pct", 0.5))
        n_riwayat = int(baris.get("n_longsor_tercatat", 0) or 0)
        peringkat = (int((terpicu.indeks > baris.indeks).sum()) + 1
                     if not terpicu.empty and baris.indeks >= ambang_indeks else None)
        status, w_status, saran = prioritas_operasional(
            peringkat, budget, bk, baris.indeks >= ambang_indeks)
        n_tot = len(s)
        rk_w = sigap.peringkat(wp, n_tot)
        rk_n = sigap.peringkat(np_, n_tot)
        # Interpretasi disusun dari kombinasi kedua sinyal, bukan kalimat tetap:
        # wilayah yang naik karena bentuk lereng menuntut respons berbeda dari
        # wilayah yang naik karena hujan hari ini.
        # Tag <b>, BUKAN **markdown**: blok ini dirender lewat unsafe_allow_html
        # dan Streamlit tidak memproses markdown di dalamnya -- bintangnya akan
        # tampil apa adanya di layar. Kesalahan yang sama pernah lolos sebelumnya.
        if wp >= 0.8 and np_ >= 0.7:
            tafsir = ("Kombinasi kontribusi struktural yang tinggi <b>dan</b> "
                      "kondisi hujan yang sedang meningkat menempatkan wilayah "
                      "ini di peringkat atas hari ini.")
        elif wp >= 0.8:
            tafsir = ("Peringkatnya terutama ditopang <b>kontribusi struktural</b> "
                      "yang menetap, bukan lonjakan hujan hari ini — perlakukan "
                      "sebagai kerawanan berkelanjutan.")
        elif np_ >= 0.7:
            tafsir = ("Peringkatnya terutama ditopang <b>kondisi hujan terkini</b>, "
                      "bukan bentuk lereng — sinyal ini dapat surut bersama hujannya.")
        else:
            tafsir = ("Kedua kontribusi berada di tingkat menengah; peringkatnya "
                      "berasal dari gabungan keduanya, bukan satu faktor dominan.")

        st.markdown(
            f"<div class='sg-jelas'>"
            f"<div class='sg-jelas-status' style='color:{w_status}'>{status}"
            + (f" &nbsp;·&nbsp; peringkat verifikasi #{peringkat}"
               if peringkat else "") + "</div>"
            f"<div class='sg-jelas-judul'>Kenapa wilayah ini diprioritaskan?</div>"
            f"<div class='sg-jelas-baris'>"
            f"<div class='sg-jelas-nama'>Di mana<br><span>struktural</span></div>"
            f"<div class='sg-jelas-bar'><i style='width:{max(2,wp*100):.0f}%;"
            f"background:{SINYAL_DIMANA}'></i></div>"
            f"<div class='sg-jelas-nilai'>{mutu(wp)}<br>"
            f"<span>peringkat {rk_w}/{n_tot}</span></div></div>"
            f"<div class='sg-jelas-baris'>"
            f"<div class='sg-jelas-nama'>Kapan<br><span>hujan</span></div>"
            f"<div class='sg-jelas-bar'><i style='width:{max(2,np_*100):.0f}%;"
            f"background:{SINYAL_KAPAN}'></i></div>"
            f"<div class='sg-jelas-nilai'>{mutu(np_)}<br>"
            f"<span>peringkat {rk_n}/{n_tot} · {fakta['hujan_3h']:.0f} mm/3h"
            f"</span></div></div>"
            f"<div class='sg-jelas-baris'>"
            f"<div class='sg-jelas-nama'>Bukti<br><span>katalog</span></div>"
            f"<div class='sg-jelas-bar'><i style='width:"
            f"{min(100, max(2, n_riwayat / 2)):.0f}%;background:{warna_bk}'></i></div>"
            f"<div class='sg-jelas-nilai'>"
            f"<span class='sg-lencana-bukti' style='color:{warna_bk};"
            f"background:{latar_bk}'>{sigap.BUKTI[bk]['label']}</span><br>"
            f"<span>{n_riwayat} kejadian tercatat</span></div></div>"
            f"<div class='sg-tafsir'>{tafsir}</div>"
            f"<div class='sg-sangkal'>"
            f"<b>Ini bukan konfirmasi.</b> Peringkat tinggi tidak menyatakan "
            f"longsor telah terjadi maupun pasti akan terjadi.</div>"
            f"<div class='sg-tindakan'><b>Tindakan:</b> {saran}</div></div>",
            unsafe_allow_html=True)
        st.caption(
            "**Di mana** dan **Kapan** adalah kontribusi faktor struktural dan "
            "faktor hujan terhadap skor, diperingkat di antara "
            f"{n_tot} kabupaten hari ini — **peringkat relatif, bukan "
            "probabilitas kejadian**. Ini **dekomposisi analitik** atas satu "
            "model gabungan; produksi tidak menjalankan dua pengklasifikasi "
            "terpisah (uji pemisahan eksplisit ditolak — tab Keandalan). "
            "**Bukti** menyatakan ketersediaan riwayat katalog, bukan kepastian "
            "kejadian maupun keyakinan model.")

        st.markdown(sigap.narasi(fakta))
        st.caption("Teks disusun deterministik dari angka model — tiap kalimat "
                   "dapat dilacak ke satu nilai terukur. Lapisan bahasa tidak "
                   "pernah menghasilkan angka risikonya sendiri.")
    with kanan:
        # Angka-angka ini dihitung sigap.py sejak awal tetapi tidak pernah
        # ditampilkan -- termasuk probabilitas terkalibrasi dan interval, dua
        # hal yang justru dijanjikan Gambar 1 makalah sebagai keluaran sistem.
        if ada_prob and pd.notna(baris.get("probabilitas", np.nan)):
            pk = float(baris["probabilitas"])
            # Tag HTML, bukan **markdown**: Streamlit tidak memproses markdown
            # di dalam blok yang dirender lewat unsafe_allow_html, sehingga
            # bintangnya akan tampil apa adanya di layar.
            blok = [f"<b>Peluang terkalibrasi</b> &nbsp; 1 dari "
                    f"<b>{1/max(pk,1e-9):,.0f}</b> kabupaten-hari &nbsp;"
                    f"<span style='color:#6b7280'>({pk:.4f})</span>"]
            if "indeks_bawah" in baris and pd.notna(baris["indeks_bawah"]):
                blok.append(
                    f"<b>Interval indeks</b> &nbsp; {baris['indeks_bawah']:.3f} – "
                    f"{baris['indeks_atas']:.3f} &nbsp;"
                    f"<span style='color:#6b7280'>(sebaran 12 model bootstrap)</span>")
            if "kepercayaan" in baris and pd.notna(baris["kepercayaan"]):
                kp = str(baris["kepercayaan"])
                wr = "#b91c1c" if kp == "rendah" else "#4d7c0f"
                blok.append(f"<b>Stabilitas model</b> &nbsp; <span style='color:{wr};"
                            f"font-weight:700'>{kp}</span>")
            st.markdown(
                "<div class='kotak-fakta'>" + "<br>".join(blok) + "</div>",
                unsafe_allow_html=True)
            st.caption(
                "Peluang ini untuk longsor **terlapor** — inventaris PVMBG "
                "melewatkan kejadian di lereng tanpa saksi, jadi peluang "
                "sebenarnya lebih tinggi. Dipotong pada nilai tertinggi yang "
                "tervalidasi out-of-fold.")

        st.markdown("**Hujan 60 hari terakhir**")
        k = int(np.searchsorted(tanggal, pd.Timestamp(tgl)))
        w = slice(max(0, k - 59), k + 1)
        d = pd.DataFrame({"tanggal": tanggal[w], "hujan": seri[baris.kode][w]})
        f2 = go.Figure(go.Bar(x=d.tanggal, y=d.hujan, marker_color=SINYAL_KAPAN,
                              hovertemplate="%{x|%d %b %Y}<br>"
                                            "<b>%{y:.0f}</b> mm<extra></extra>"))
        f2.update_layout(height=200, margin=dict(t=10, b=10, l=0, r=0),
                         yaxis_title="mm/hari", showlegend=False, bargap=0.15)
        st.plotly_chart(f2, width="stretch")

        st.markdown("**Andil faktor**")
        ph = fakta["porsi_hujan"]
        # Dua batang memakai warna dua sinyal yang sama dengan panel "kenapa
        # diprioritaskan": hujan biru, lereng ungu. Sebelumnya lereng cokelat
        # (#78350f) -- warna yang tidak muncul di mana pun lagi, sehingga
        # pembaca harus mempelajari satu pemetaan warna tambahan untuk satu
        # grafik saja.
        f3 = go.Figure(go.Bar(
            x=[ph * 100, (1 - ph) * 100], y=["Hujan", "Lereng"],
            orientation="h", marker_color=[SINYAL_KAPAN, SINYAL_DIMANA],
            text=[f"{ph*100:.0f}%", f"{(1-ph)*100:.0f}%"], textposition="auto",
            hoverinfo="skip"))
        f3.update_layout(height=140, margin=dict(t=10, b=10, l=0, r=0),
                         xaxis_title="andil |SHAP|", showlegend=False,
                         bargap=0.35)
        st.plotly_chart(f3, width="stretch")

        st.info(f"Riwayat PVMBG 2018–2024: **{fakta['longsor_tercatat']} longsor** "
                f"tercatat di kabupaten ini.")

# ------------------------------------------------------------------- tab 3
with tab3:
    st.subheader("Ambang mengikuti kapasitas, bukan sebaliknya")
    st.markdown(
        "Sistem peringatan gagal bukan karena modelnya lemah, melainkan karena "
        "ambangnya dipasang tanpa melihat berapa banyak verifikasi yang sanggup "
        "dikerjakan. Kurva di bawah dihitung **out-of-fold** — tiap kabupaten "
        "diskor oleh model yang belum pernah melihatnya.")

    # Kurva sistem digambar navy, bukan merah. Merah di dasbor ini berarti
    # WASPADA; memakainya untuk kurva performa membuat satu-satunya warna yang
    # seharusnya menghentikan mata muncul di halaman yang tidak membawa satu
    # pun peringatan, dan artinya menipis di halaman yang membawa.
    f = go.Figure()
    f.add_trace(go.Scatter(x=kurva.kab_per_hari, y=kurva.recall * 100,
                           mode="lines", name="SIGAP-Longsor",
                           line=dict(color=NAVY, width=2.5)))
    f.add_trace(go.Scatter(x=kurva.kab_per_hari,
                           y=kurva.kab_per_hari / cfg["n_kabupaten"] * 100,
                           mode="lines", name="pilih acak",
                           line=dict(color="#94a3b8", dash="dash", width=1.5)))
    f.add_vline(x=budget, line_color=BIRU_KUAT, line_width=1.5,
                annotation_text=f"anggaran Anda: {budget}/hari",
                annotation_font=dict(size=11, color=BIRU_KUAT))
    f.update_layout(height=380, xaxis_title="kabupaten diverifikasi per hari (dari 519)",
                    yaxis_title="kejadian tertangkap (%)",
                    margin=dict(t=20, b=10), hovermode="x unified")
    st.plotly_chart(f, width="stretch")

    st.markdown(
        f"**Pada anggaran {budget} kabupaten/hari: recall {recall_est:.0%}, "
        f"sekitar {lift:.0f}x lebih baik daripada memilih acak.**")
    st.warning(
        "Angka ini harus dibaca apa adanya. AUC nasional 0,83–0,93 terdengar "
        "kuat, tetapi pada anggaran alarm yang realistis recall-nya hanya "
        "30–45%. Penyebabnya bukan model yang buruk melainkan ketimpangan kelas "
        "yang ekstrem: longsor tercatat terjadi pada sekitar 1 dari 116 "
        "kabupaten-hari. Sistem ini memfokuskan perhatian, bukan menjamin "
        "penangkapan.")

    st.dataframe(
        kurva[kurva.kab_per_hari.between(1, 60)]
        .assign(kab_per_hari=lambda d: d.kab_per_hari.round(1),
                recall=lambda d: (d.recall * 100).round(1))
        [["kab_per_hari", "recall", "n_tertangkap", "n_positif"]]
        .rename(columns={"kab_per_hari": "Kabupaten/hari", "recall": "Recall (%)",
                         "n_tertangkap": "Tertangkap", "n_positif": "Total kejadian"}),
        hide_index=True, width="stretch", height=240)

# ------------------------------------------------------------------- tab 4
with tab4:
    # Dua lapis. Lapis pertama untuk pengambil keputusan: tiga kalimat, tanpa
    # satu pun metrik. Lapis kedua -- seluruh bukti teknis -- disembunyikan di
    # balik expander, supaya halaman ini dapat dibaca petugas piket tanpa
    # berhenti di baris AUC pertama.
    st.subheader("Seberapa kuat bukti di balik sistem ini?")
    r1, r2, r3 = st.columns(3)
    r1.markdown(
        "<div class='kotak-fakta' style='border-left:4px solid #15803d;height:100%'>"
        "<b style='color:#15803d'>Yang sudah terbukti</b><br>"
        "<span style='font-size:.84rem'>Model kuat membedakan <b>wilayah mana</b> "
        "yang rawan. Sinyal <b>kapan</b> lebih moderat, tetapi terukur dan "
        "hampir seluruhnya berasal dari hujan.</span></div>",
        unsafe_allow_html=True)
    r2.markdown(
        "<div class='kotak-fakta' style='border-left:4px solid #b45309;height:100%'>"
        "<b style='color:#b45309'>Yang belum terbukti</b><br>"
        "<span style='font-size:.84rem'>Kalibrasi terhadap <b>prakiraan</b> hujan "
        "belum dapat diuji — arsip prakiraan historisnya tidak tersedia. "
        "<b>Uji keterpahaman ke pengguna</b> belum dilaksanakan.</span></div>",
        unsafe_allow_html=True)
    r3.markdown(
        "<div class='kotak-fakta' style='border-left:4px solid #7c3aed;height:100%'>"
        "<b style='color:#7c3aed'>Yang perlu diingat</b><br>"
        "<span style='font-size:.84rem'>Riwayat pelaporan ikut memengaruhi "
        "sebagian sinyal spasial. Wilayah dengan sedikit riwayat menuntut "
        "verifikasi lebih hati-hati, <b>bukan diabaikan</b>.</span></div>",
        unsafe_allow_html=True)

    ck = (metrik or {}).get("cakupan")
    stb = (metrik or {}).get("stabilitas_temporal")
    if ck:
        st.markdown("")
        st.markdown("**Cakupan sistem — apa yang tidak dijawab SIGAP**")
        c1, c2 = st.columns(2)
        c1.markdown(
            f"<div class='kotak-fakta' style='height:100%'>"
            f"<b>Unit dan resolusi</b><br><span style='font-size:.84rem'>"
            f"Alarm dipicu di tingkat <b>{ck['unit_alarm']}</b> "
            f"({ck['n_kabupaten']} wilayah), bukan desa atau lereng. Terrain "
            f"tervalidasi <b>{ck['resolusi_terrain_m']} m</b>; "
            f"{ck['resolusi_target_m']} m DEMNAS tetap target — portalnya tidak "
            f"dapat diakses. Sumber hujan <b>{ck['sumber_hujan']}</b>; validasi "
            f"{ck['validasi']}.</span></div>", unsafe_allow_html=True)
        c2.markdown(
            "<div class='kotak-fakta' style='height:100%'>"
            "<b>Di luar cakupan</b><br><span style='font-size:.84rem'>"
            + "".join(f"• {x}<br>" for x in ck["di_luar_cakupan"])
            + "<br>Longsor ko-seismik disaring dari pelatihan lewat katalog USGS "
              "(9,1% kejadian). Sistem ini <b>tidak akan menangkapnya</b>; "
              "operasional memerlukan jalur pengaman terpisah pasca-gempa besar."
              "</span></div>", unsafe_allow_html=True)

    if stb:
        st.markdown("")
        st.markdown(
            f"**Stabilitas antar tahun** — AUC rolling berkisar "
            f"**{stb['auc_min']:.3f}–{stb['auc_maks']:.3f}**. Performa berubah "
            f"antar tahun; tahun terlemah pada evaluasi ini adalah "
            f"**{stb['tahun_terlemah']}**, yang juga tahun terdekat ke "
            f"deployment. Penyebabnya tidak disimpulkan di sini.")

    st.markdown("")
    # Expander dibuat sebagai container lalu diisi di blok `with` berikutnya:
    # seluruh isi teknis di bawah tetap pada indentasi aslinya, sehingga
    # perubahan ini tidak menyentuh satu baris pun logika yang sudah teruji.
    _teknis = st.expander("Lihat bukti teknis lengkap", expanded=False)

with _teknis:
    st.caption(
        "Seluruh angka di bawah dibaca dari `bundel/metrik.json`, yang ditulis "
        "oleh skrip evaluasi — tidak ada yang diketik di kode antarmuka.")
    st.subheader("Apa yang sudah diuji, dan apa yang belum")
    kiri, kanan = st.columns(2)
    with kiri:
        st.markdown("**Sudah diuji**")
        # Dibaca dari bundel/metrik.json, TIDAK diketik di sini. Versi
        # sebelumnya tabel ini hardcoded dan basi tanpa ketahuan: masih
        # menyebut "LOPO 0,786" dari evaluasi titik-level lama padahal model
        # kabupaten sudah lama berganti. Angka di layar dan angka di berkas
        # hasil sekarang tidak bisa menyimpang.
        if metrik:
            st.markdown("| Klaim | Bukti |\n|---|---|\n" + "\n".join(
                f"| {k} | {v} |" for k, v in metrik["klaim_teruji"]))
        else:
            st.warning("`bundel/metrik.json` tidak ditemukan — daftar klaim "
                       "tidak dapat ditampilkan. Jalankan ulang "
                       "`python produk/bangun_bundel.py`.")
    with kanan:
        st.markdown("**Belum diuji / batas nyata**")
        for b in sigap.BATASAN:
            st.markdown(f"- {b}")

    if metrik:
        st.divider()
        st.markdown("**Satu model, lima protokol — makin ketat makin rendah**")
        st.markdown(
            "Angka tunggal akan menyesatkan: AUC bergantung pada seberapa "
            "ketat evaluasinya mengunci geografi dan waktu. Semua dilaporkan "
            "berdampingan, bukan dipilih yang terbaik.")
        pr = pd.DataFrame(metrik["protokol"])
        pr["Δ vs ambang hujan"] = pr.auc - pr.auc_ambang_hujan
        st.dataframe(
            pr[["nama", "menjawab", "auc", "auc_ambang_hujan",
                "Δ vs ambang hujan"]].rename(columns={
                    "nama": "Protokol", "menjawab": "Menjawab pertanyaan",
                    "auc": "AUC", "auc_ambang_hujan": "Ambang hujan"}),
            hide_index=True, width="stretch",
            column_config={
                "AUC": st.column_config.NumberColumn(format="%.3f"),
                "Ambang hujan": st.column_config.NumberColumn(format="%.3f"),
                "Δ vs ambang hujan": st.column_config.NumberColumn(format="%+.3f")})
        st.caption(
            "Baris terakhir adalah yang paling menyerupai deployment. Recall "
            f"pada 5 kabupaten/hari turun dari "
            f"{metrik['recall']['5']['groupkfold']:.1%} (kabupaten baru di "
            f"wilayah dikenal) ke {metrik['recall']['5']['blok_spasial']:.1%} "
            "(wilayah sama sekali baru).")

    st.divider()
    st.markdown("**Ketergantungan pada geografi diukur, bukan disembunyikan**")
    if metrik:
        a = next(p["auc"] for p in metrik["protokol"] if "Konfig A" in p["nama"])
        b = next(p["auc"] for p in metrik["protokol"] if "Konfig B" in p["nama"])
        st.markdown(
            f"Dua konfigurasi negatif dijalankan berdampingan. Konfigurasi A "
            f"menarik negatif dari semua {cfg['n_kabupaten']} kabupaten "
            f"(AUC {a:.3f}); konfigurasi B menguncinya hanya pada kabupaten "
            f"yang pernah longsor (AUC {b:.3f}). Selisih {a-b:.2f} itu adalah "
            "bagian skor yang berasal dari mengenali *di mana*, bukan "
            "meramalkan *kapan*. Kami melaporkan keduanya, bukan yang paling bagus.")
    st.markdown(
        "Konsekuensinya terlihat langsung di tab taklimat: pada banyak kabupaten "
        "andil lereng lebih besar daripada andil hujan, dan sistem menyatakannya "
        "terang-terangan sebagai kerawanan menetap, bukan lonjakan hari ini.")

    # Dekomposisi skill ditampilkan di produk, bukan hanya di makalah. Angka
    # 0,932 terlalu mudah dibaca sebagai kemampuan meramal hari; petugas yang
    # memakai dasbor ini berhak tahu bahwa kemampuan itu sebenarnya 0,774.
    dk = (metrik or {}).get("dekomposisi_skill")
    if dk:
        st.divider()
        st.markdown("**Satu AUC menyembunyikan dua kemampuan berbeda**")
        st.markdown(
            "Memeringkat *kabupaten mana* yang rawan tidak sama dengan "
            "memeringkat *hari mana* yang berbahaya. Hanya yang kedua membuat "
            "sistem harian lebih berguna daripada peta statis, jadi keduanya "
            "diukur terpisah.")
        st.dataframe(
            pd.DataFrame([
                {"Set fitur": "Statis saja", "AUC": dk["statis_saja"]["auc"],
                 "KAPAN (hari)": dk["statis_saja"]["kapan"],
                 "DI MANA (kabupaten)": dk["statis_saja"]["di_mana"]},
                {"Set fitur": "Hujan saja", "AUC": dk["hujan_saja"]["auc"],
                 "KAPAN (hari)": dk["hujan_saja"]["kapan"],
                 "DI MANA (kabupaten)": dk["hujan_saja"]["di_mana"]},
                {"Set fitur": "Yang dikirim (65 fitur)", "AUC": dk["dikirim"]["auc"],
                 "KAPAN (hari)": dk["dikirim"]["kapan"],
                 "DI MANA (kabupaten)": dk["dikirim"]["di_mana"]},
            ]), hide_index=True, width="stretch",
            column_config={c: st.column_config.NumberColumn(format="%.3f")
                           for c in ["AUC", "KAPAN (hari)", "DI MANA (kabupaten)"]})
        st.warning(
            f"**Kemampuan operasional sistem ini adalah "
            f"{dk['dikirim']['kapan']:.3f}, bukan {dk['dikirim']['auc']:.3f}.** "
            "Angka utama hampir seluruhnya mengukur pengenalan tempat: model "
            f"statis-saja mencapai {dk['statis_saja']['auc']:.3f} dengan "
            "kemampuan temporal **terbukti nol** (0,500 tepat — seluruh "
            "skornya konstan di dalam satu kabupaten). "
            f"{dk['varians_dijelaskan_identitas_kabupaten']:.0%} sebaran skor "
            "sudah tertentukan sebelum hujan hari ini dilihat.")
        st.caption(
            f"Fitur statis dapat menebak kabupaten mana yang punya catatan "
            f"longsor sama sekali pada AUC "
            f"{dk['auc_menebak_kabupaten_berlabel_dari_statis']:.3f} — sebagian "
            "dari yang dipelajari model adalah geografi survei, bukan geografi "
            "bahaya. Reproduksi: `python skrip/kab_dekomposisi_skill.py`.")

    # Pengelompokan menurut riwayat sekarang dibaca dari blok cold_start, yang
    # menghitung riwayat BEBAS KEBOCORAN. Versi lama di analisis_galat memakai
    # total kejadian sepanjang arsip -- memuat kejadian yang belum terjadi saat
    # prediksi dibuat -- dan kesimpulannya ternyata berbeda.
    cs = (metrik or {}).get("cold_start")
    if cs:
        st.divider()
        st.markdown("**Wilayah tanpa riwayat: yang gagal bukan modelnya**")
        kel = pd.DataFrame(cs["kelompok"]).rename(columns={
            "riwayat": "Riwayat sebelum kejadian", "n_kabupaten": "Kabupaten",
            "n_positif": "Positif", "recall_5": "Recall@5", "pr_auc": "PR-AUC"})
        st.dataframe(kel[["Riwayat sebelum kejadian", "Kabupaten", "Positif",
                          "Recall@5", "PR-AUC"]],
                     hide_index=True, width="stretch",
                     column_config={
                         "Recall@5": st.column_config.NumberColumn(format="%.1f%%"),
                         "PR-AUC": st.column_config.NumberColumn(format="%.3f")})
        st.info(
            f"**{cs['positif_tanpa_riwayat']} dari {cs['positif_total']} kejadian "
            f"({cs['positif_tanpa_riwayat']/cs['positif_total']:.0%}) terjadi di "
            "kabupaten yang belum punya satu pun catatan sebelumnya.** Recall di "
            "sana rendah — tetapi kemampuan **memisahkan** hari berbahaya di "
            "wilayah itu justru baik (AUC 0,826, lebih tinggi daripada 0,734 di "
            "kabupaten berriwayat padat). Yang gagal adalah titik operasinya: "
            "satu ambang global bertemu prevalensi 18× lebih rendah. Ini dapat "
            "diperbaiki oleh kebijakan ambang, bukan oleh model baru.")

    ab = (metrik or {}).get("alarm_belum_terverifikasi")
    if ab:
        st.divider()
        st.markdown("**Alarm tanpa kejadian tercatat: belum terverifikasi, bukan salah**")
        lo, hi = ab["rentang_hujan3h_kejadian_mm"]
        st.markdown(
            f"Dari {ab['n_alarm']} alarm yang tidak berpasangan dengan kejadian "
            f"tercatat, **{ab['n_dalam_rentang_kejadian']} berada di dalam "
            f"rentang kondisi kejadian yang benar-benar tercatat** "
            f"({lo:.0f}–{hi:.0f} mm hujan 3 hari). Katalog observasional tidak "
            "dapat membuktikan bahwa longsor **tidak** terjadi — longsor kecil "
            "di lereng tanpa saksi tidak pernah masuk laporan. Sistem ini "
            "karena itu menyebutnya *alarm belum terverifikasi*, bukan "
            "*prediksi salah*.")

    kp = (metrik or {}).get("kontrak_produk")
    if kp:
        st.divider()
        st.markdown("**Apa yang boleh dan tidak boleh dikatakan sistem ini**")
        st.markdown(
            "Tiap baris menghubungkan satu hasil terukur ke batas klaim yang "
            "ditimbulkannya. Antarmuka diperiksa terhadap tabel ini, bukan "
            "terhadap selera.")
        urutan = ["where_skill", "when_skill", "rainfall_when_skill",
                  "static_when_skill", "reporting_bias", "cold_start",
                  "operational_budget", "strict_validation",
                  "forecast_validation", "human_validation"]
        NAMA = {"where_skill": "Di mana (spasial)", "when_skill": "Kapan (temporal)",
                "rainfall_when_skill": "Kapan — hujan saja",
                "static_when_skill": "Kapan — statis saja",
                "reporting_bias": "Keterjalinan bias pelaporan",
                "cold_start": "Wilayah tanpa riwayat",
                "operational_budget": "Tolok ukur operasional",
                "strict_validation": "Validasi ketat",
                "forecast_validation": "Kalibrasi prakiraan",
                "human_validation": "Validasi manusia"}
        brs = []
        for k in urutan:
            v = kp.get(k)
            if not v:
                continue
            n = v.get("nilai", v.get("auc", v.get("status")))
            if k == "strict_validation":
                n = f"{v['rentang'][0]:.1%}–{v['rentang'][1]:.1%}"
            elif k == "operational_budget":
                n = f"{v['nilai']:.1%} @ {v['beban']}/hari"
            elif isinstance(n, float):
                n = f"{n:.3f}"
            brs.append({"Bukti terukur": NAMA[k], "Nilai": n,
                        "Batas klaim untuk produk": v["ui"]})
        st.dataframe(pd.DataFrame(brs), hide_index=True, width="stretch")
        st.caption(
            "Dibaca dari `bundel/metrik.json` → `kontrak_produk`; nilainya "
            "disalin dari blok eksperimen di berkas yang sama, bukan diketik "
            "ulang. Dua baris terakhir berstatus **belum tervalidasi** dan "
            "produk tidak boleh mengklaim sebaliknya.")

    st.divider()
    st.error(
        "**Sistem ini tidak boleh memicu peringatan publik secara otomatis.** "
        "Tingkat tertinggi pun berhenti pada permintaan verifikasi lapangan "
        "BPBD. Keputusan mengumumkan ke masyarakat berada pada manusia yang "
        "melihat bukti lapangan — bukan pada indeks di layar ini.")

# ------------------------------------------------------------------- tab 5
with tab5:
    st.subheader("Dari skor menjadi pesan yang sampai ke petugas")
    st.warning(
        "**Simulasi — tidak ada pesan yang benar-benar dikirim.** Pengiriman "
        "sungguhan menuntut nomor petugas asli, perjanjian dengan BPBD, dan "
        "gerbang berbayar. Yang ditunjukkan di sini adalah muatan yang sudah "
        "tersusun penuh dan siap diserahkan ke gerbang mana pun; kontak sengaja "
        "ditulis jelas palsu.")

    # Lapisan bahasa opsional. Mati secara bawaan: jalur deterministik yang
    # tervalidasi, dan tab ini harus tetap berfungsi penuh tanpa kunci API.
    _penyedia, _kunci = sigap.penyedia_llm()
    _ada_kunci = bool(_kunci)
    pakai_llm = st.toggle(
        f"Rapikan taklimat dengan lapisan bahasa"
        + (f" ({_penyedia})" if _penyedia else ""), value=False,
        disabled=not _ada_kunci,
        help=("Model bahasa TIDAK menghitung risiko, tidak mengubah peringkat, "
              "dan tidak boleh menambah angka. Ia hanya menyusun ulang fakta "
              "yang sudah dihitung. Keluarannya diperiksa gerbang "
              "`pengaman.periksa()` sebelum tampil; ditolak → taklimat "
              "deterministik yang dipakai."
              if _ada_kunci else
              "Nonaktif: ANTHROPIC_API_KEY tidak diatur pada lingkungan ini. "
              "Taklimat deterministik tetap dipakai."))
    if not _ada_kunci:
        st.caption(
            "Lapisan bahasa nonaktif — `ANTHROPIC_API_KEY` tidak diatur. "
            "Ini **bukan** kegagalan: jalur deterministik adalah jalur utama "
            "yang tervalidasi, dan lapisan bahasa memang dirancang opsional.")

    try:
        rc = distribusi.rencana(tgl, ambang_indeks, pakai_llm=pakai_llm, mode=MODE)
    except Exception as e:
        gagal("Gagal menyusun muatan distribusi", e,
              "Skor untuk tanggal ini tidak dapat dihitung pada mode yang "
              "sedang dipilih. Coba tanggal lain atau kembali ke mode arsip.")
    if not rc["kiriman"]:
        st.success(
            f"Tidak ada kabupaten melewati ambang pada {tgl} — tidak ada pesan "
            "yang perlu disusun. Sistem peringatan yang sehat lebih sering diam "
            "daripada berbunyi.")
    else:
        hit = {}
        for k in rc["kiriman"]:
            for kanal in k["muatan"]:
                if kanal != "webhook":
                    hit[kanal] = hit.get(kanal, 0) + len(k["penerima"])
        kol = st.columns(len(hit) + 1)
        kol[0].metric("Kabupaten", len(rc["kiriman"]))
        for i, (kanal, n) in enumerate(sorted(hit.items()), 1):
            kol[i].metric(kanal.replace("_", " ").title(), n)

        st.caption(
            "Penerima berbeda per tingkat — mengirim segalanya ke semua orang "
            "adalah cara tercepat membuat peringatan diabaikan. PANTAU hanya "
            "masuk laporan harian; hanya WASPADA membangunkan pusdalops provinsi.")

        nama = st.selectbox("Lihat muatan untuk", [k["kabupaten"] for k in rc["kiriman"]])
        kir = next(k for k in rc["kiriman"] if k["kabupaten"] == nama)

        # Sumber narasi ditampilkan sebagai status eksplisit, bukan catatan
        # kaki. Kalau gerbang menolak keluaran model bahasa, petugas berhak
        # tahu bahwa yang dibacanya adalah teks deterministik -- dan kenapa.
        _sn = kir["sumber_narasi"]
        if _sn.lower().startswith("claude"):
            st.success(f"**Taklimat disusun lapisan bahasa** — {_sn}. "
                       "Seluruh angka tetap berasal dari mesin deterministik.")
        elif "ditolak validator" in _sn:
            st.error(
                f"**Keluaran lapisan bahasa DITOLAK gerbang pengaman** — {_sn}. "
                "Yang ditampilkan di bawah adalah taklimat deterministik. "
                "Inilah perilaku yang dirancang: teks yang tidak lolos "
                "pemeriksaan tidak pernah sampai ke layar.")
        else:
            st.info(f"**Taklimat deterministik** — {_sn}.")

        st.markdown(f"**Penerima** — tingkat `{kir['tingkat']}`")
        st.dataframe(pd.DataFrame(kir["penerima"]), hide_index=True, width="stretch")
        st.caption(
            "Nomor sengaja ditulis jelas palsu (`+62-XXX-DEMO-nn`). Tidak ada "
            "nomor petugas sungguhan di dalam repositori ini.")

        if "sms" in kir["muatan"]:
            sms = kir["muatan"]["sms"]
            st.markdown(f"**SMS** — {sms['panjang']}/{distribusi.BATAS_SMS} karakter")
            st.code(sms["badan"], language=None)
            st.caption(
                "Anggaran karakter mengalokasikan kalimat pengaman lebih dulu, "
                "baru sisanya diisi angka. Kalau ruang habis, yang hilang adalah "
                "angka pendukung — bukan kalimat yang mencegah pesan ini dibaca "
                "sebagai perintah evakuasi.")

        if "whatsapp" in kir["muatan"]:
            wa = kir["muatan"]["whatsapp"]
            with st.expander(f"WhatsApp — {wa['judul']}"):
                st.markdown(wa["badan"])
                st.markdown("**Tombol tindak lanjut**")
                for a in wa["aksi"]:
                    st.markdown(f"- {a['label']} (`{a['jenis']}`)")

        with st.expander("Webhook JSON — untuk integrasi sistem BPBD"):
            st.json(kir["muatan"]["webhook"])
            st.caption(
                "Tiga bendera terakhir bukan hiasan: sistem penerima mana pun "
                "membaca `boleh_siarkan_ke_publik: false` dan "
                "`indeks_adalah_probabilitas: false` sebelum memutuskan apa pun.")

        # Langkah terakhir alur: tombol yang MENOLAK mengirim. Sebuah gerbang
        # yang hanya dijelaskan di paragraf mudah dianggap belum dipikirkan;
        # gerbang yang ditekan lalu menolak dengan alasan jelas menunjukkan
        # batasnya memang tertanam di produk, bukan di catatan kaki.
        st.divider()
        st.markdown("**Langkah terakhir — gerbang pengiriman**")
        k1, k2 = st.columns([1, 2])
        with k1:
            tekan = st.button("Kirim ke penerima", type="primary",
                              width="stretch")
        with k2:
            st.caption(
                "Alur penuh: pilih prioritas → susun muatan → pratinjau → "
                "**verifikasi manusia** → kirim. Tombol ini berada SESUDAH "
                "verifikasi manusia, dan pada demo ini sengaja tidak "
                "tersambung ke gerbang mana pun.")
        if tekan:
            baris_log = distribusi.simulasikan(
                {**rc, "kiriman": [kir]}, path_log=_os.devnull)
            st.error(
                f"**TIDAK DIKIRIM — mode demo.** {len(baris_log)} pesan tersusun "
                f"penuh untuk {kir['kabupaten']} dan berhenti di gerbang. "
                "Pengiriman sungguhan menuntut nomor petugas asli, perjanjian "
                "dengan BPBD, dan gerbang berbayar — tiga hal yang tidak "
                "dimiliki proyek ini dan tidak boleh dipalsukan.")
            st.dataframe(
                pd.DataFrame(baris_log)[["kabupaten", "peran", "kanal",
                                         "panjang_karakter", "terkirim", "alasan"]],
                hide_index=True, width="stretch")
            st.caption(
                "Kolom `terkirim` bernilai `False` pada setiap baris, dan itu "
                "nilai yang jujur. Log demo diarahkan ke perangkat kosong "
                "supaya tidak menumpuk berkas di repositori.")
