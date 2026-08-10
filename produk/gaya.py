# -*- coding: utf-8 -*-
"""Lapisan tampilan SIGAP-Longsor -- token desain, lembar gaya, tema grafik.

Berkas ini tidak menghitung apa pun. Ia hanya menetapkan bagaimana angka yang
sudah dihitung sigap.py ditampilkan: warna, tipografi, jarak, kedalaman, dan
gerak. Dipisahkan dari app.py supaya keputusan visual dapat dibaca sebagai satu
sistem, bukan tersebar sebagai nilai lepas di tengah logika.

Aturan yang tidak boleh dilanggar berkas ini:

1.  MERAH DAN ORANYE HANYA BERARTI TINGKAT KERAWANAN. Warna antarmuka biru.
    Kalau warna peringatan juga dipakai sebagai warna tombol, mata berhenti
    membedakan mana yang berarti bahaya.
2.  TEMA TERANG SAJA. Kartu berlatar terang menulis warna teksnya eksplisit;
    tanpa itu tema gelap membuat teks putih di atas putih dan seluruh baris
    angka hilang tanpa satu pun galat.
3.  IKON ADALAH SVG, BUKAN EMOJI. Emoji berubah bentuk di tiap sistem operasi
    dan membuat panel piket terlihat seperti obrolan.

Arah visualnya mengikuti prinsip desain Apple sebagaimana dirangkum skill
`apple-design`: respons pada saat ditekan (bukan saat dilepas), tipografi yang
tracking dan leading-nya mengikuti ukuran, hierarki lewat kedalaman yang
terukur, dan pengekangan -- gerak hanya sebagai umpan balik atas tindakan
pengguna, tidak pernah sebagai hiasan yang berjalan sendiri.
"""
import base64
import os

_ASET = os.path.join(os.path.dirname(os.path.abspath(__file__)), "aset")

# --------------------------------------------------------------- palet (python)
# Nilai yang sama dengan yang ditulis sebagai token CSS di bawah. Diekspor
# sebagai konstanta Python karena Plotly dan sebagian markup inline butuh
# warnanya sebagai string, bukan sebagai var(--...).

# Tingkat kerawanan. TIDAK BOLEH dipakai untuk elemen antarmuka apa pun.
WARNA = {"waspada": "#b91c1c", "siaga": "#ea580c",
         "pantau": "#ca8a04", "normal": "#4d7c0f"}

# Tingkat bukti. Sengaja BUKAN skala merah-hijau: tingkat bukti bukan tingkat
# bahaya, dan mewarnainya seperti bahaya akan membuat "belum ada catatan"
# terbaca sebagai "aman" -- kebalikan dari yang divalidasi.
WARNA_BUKTI = {"kosong": ("#7c3aed", "#f3e8ff"), "terbatas": ("#a16207", "#fef3c7"),
               "sedang": ("#0369a1", "#e0f2fe"), "kaya": ("#15803d", "#dcfce7")}

# Biru merek. BIRU dipakai sebagai isian dan aksen kendali (nilainya sama dengan
# primaryColor di .streamlit/config.toml). BIRU_TEKS lebih gelap dan dipakai
# untuk teks serta tanda kecil: #5b9fe8 di atas putih hanya berkontras 2,4:1 dan
# gagal WCAG AA, sehingga nomor peringkat pada daftar prioritas -- teks 12 px
# tebal -- sebelumnya nyaris tidak terbaca di layar yang tidak dikalibrasi.
BIRU, BIRU_TEKS, BIRU_KUAT = "#5b9fe8", "#1d6fd0", "#2563eb"
BIRU_MUDA, BIRU_GARIS = "#eaf4ff", "#d6e8fa"

# Netral. NAVY dipakai untuk judul dan angka, TEKS untuk badan, REDUP untuk
# keterangan, GARIS untuk pembatas rambut.
NAVY, TEKS, REDUP, GARIS = "#172b4d", "#334155", "#64748b", "#e2e8f0"
LATAR, PERMUKAAN, TRACK = "#f7f9fb", "#ffffff", "#eef2f7"

# Dua sinyal yang membentuk peringkat. Ungu = struktural (menetap), biru =
# hujan (sementara). Dibedakan warnanya karena keduanya menuntut respons
# operasional yang berbeda.
SINYAL_DIMANA, SINYAL_KAPAN = "#7c3aed", "#2563eb"

# Tumpukan huruf. Inter disematkan sebagai berkas lokal (lihat _font_terpasang);
# sisanya jaring pengaman kalau berkas itu tidak terbawa.
FONT = ('"Inter var","Inter","Segoe UI",system-ui,-apple-system,'
        '"Helvetica Neue",sans-serif')


def _font_terpasang():
    """Inter sebagai data URI, atau string kosong kalau berkasnya tidak ada.

    Sebelumnya huruf ditarik dari fonts.googleapis.com saat halaman dibuka.
    Itu membuat satu-satunya alasan memilih Inter -- tampil sama persis di tiap
    mesin penilai -- bergantung pada jaringan yang tidak dapat dijamin: di
    jaringan tertutup permintaannya gagal diam-diam dan dasbor jatuh ke huruf
    bawaan sistem, dengan metrik berbeda dan seluruh penyetelan lebar sidebar
    meleset. Berkasnya sekarang ikut di repositori (72 KB, subset latin,
    sumbu berat 100-900 dan optical size 14-32).

    Gagal dengan anggun: kalau berkas tidak ditemukan, dasbor tetap tampil
    memakai tumpukan huruf cadangan, bukan berhenti dengan galat.
    """
    p = os.path.join(_ASET, "inter-var-latin.woff2")
    try:
        with open(p, "rb") as f:
            b64 = base64.b64encode(f.read()).decode("ascii")
    except OSError:
        return ""
    return ("@font-face{font-family:'Inter var';font-style:normal;"
            "font-weight:100 900;font-display:swap;"
            f"src:url(data:font/woff2;base64,{b64}) format('woff2');}}")


# ------------------------------------------------------------------------ ikon
# Ikon Feather (MIT). Disisipkan sebagai SVG alih-alih emoji: emoji berubah
# bentuk di tiap sistem operasi. `info` dan `panah` ditambahkan supaya lambang
# "ⓘ", "⚠" dan "→" yang dulu diketik langsung sebagai karakter -- dan karena itu
# dirender oleh huruf sistem, bukan oleh Inter -- ikut memakai aturan yang sama.
IKON = {
    "peta": "<path d='M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z'/>"
            "<circle cx='12' cy='10' r='3'/>",
    "awas": "<path d='M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 "
            "1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z'/><line x1='12' y1='9' x2='12' "
            "y2='13'/><line x1='12' y1='17' x2='12.01' y2='17'/>",
    "hujan": "<path d='M12 2.69l5.66 5.66a8 8 0 1 1-11.31 0z'/>",
    "sasaran": "<circle cx='12' cy='12' r='10'/><circle cx='12' cy='12' r='6'/>"
               "<circle cx='12' cy='12' r='2'/>",
    "info": "<circle cx='12' cy='12' r='10'/><line x1='12' y1='16' x2='12' "
            "y2='12'/><line x1='12' y1='8' x2='12.01' y2='8'/>",
    "panah": "<polyline points='9 18 15 12 9 6'/>",
}


def svg(nama, ukuran=13):
    return (f"<svg viewBox='0 0 24 24' fill='none' stroke='currentColor' "
            f"stroke-width='2' stroke-linecap='round' stroke-linejoin='round' "
            f"width='{ukuran}' height='{ukuran}' aria-hidden='true' "
            f"focusable='false' style='flex:0 0 auto'>{IKON[nama]}</svg>")


# ------------------------------------------------------------------ lembar gaya
# Ditulis sebagai satu string biasa, bukan f-string: berkas ini penuh kurung
# kurawal CSS dan meng-f-string-kannya menuntut tiap kurawal digandakan --
# sumber kesalahan yang tidak sebanding dengan manfaatnya. Satu-satunya nilai
# yang disisipkan adalah huruf, lewat .replace() di bawah.
_CSS = """
/* =====================================================================
   TOKEN
   Satu tempat untuk seluruh keputusan visual. Nilai apa pun yang muncul
   lebih dari sekali di bawah harus jadi token lebih dulu, supaya tidak ada
   lagi angka lepas yang menyimpang diam-diam dari saudaranya.
   ===================================================================== */
:root{
  /* Netral -- tangga slate. Dipakai berurutan: makin besar makin gelap. */
  --n0:#ffffff; --n1:#f7f9fb; --n2:#eef2f7; --n3:#e2e8f0; --n4:#cbd5e1;
  --n5:#94a3b8; --n6:#64748b; --n7:#475569; --n8:#334155; --n9:#172b4d;

  /* Biru antarmuka. --biru mengisi, --biru-teks menulis. Keduanya dipisah
     karena yang satu tidak pernah cukup kontras untuk jadi yang lain. */
  --biru:#5b9fe8; --biru-teks:#1d6fd0; --biru-kuat:#2563eb;
  --biru-muda:#eaf4ff; --biru-garis:#d6e8fa;

  /* Kerawanan. Tidak pernah dipakai di luar tingkat dan lencananya. */
  --waspada:#b91c1c; --siaga:#ea580c; --pantau:#ca8a04; --normal:#4d7c0f;

  /* Dua sinyal pembentuk peringkat. */
  --dimana:#7c3aed; --kapan:#2563eb;

  /* --- Tipografi ---------------------------------------------------
     Tracking mengikuti ukuran: teks besar dirapatkan (huruf terbaca makin
     renggang saat membesar), teks kecil sedikit direnggangkan supaya tetap
     terbaca. Leading bergerak berlawanan: rapat di judul, lapang di badan.
     Satu nilai letter-spacing untuk semua ukuran selalu salah di salah satu
     ujung tangga, jadi tiap langkah membawa pasangannya sendiri.
     Ukuran ditulis dalam rem, bukan px, supaya seluruh tata letak ikut
     membesar kalau pengguna menaikkan ukuran teks peramban. */
  --t-display:1.9rem;   --lh-display:1.08; --ls-display:-.022em;
  --t-judul1:1.3125rem; --lh-judul1:1.22;  --ls-judul1:-.015em;
  --t-judul2:1.0625rem; --lh-judul2:1.3;   --ls-judul2:-.01em;
  --t-judul3:.9375rem;  --lh-judul3:1.38;  --ls-judul3:-.004em;
  --t-badan:.9375rem;   --lh-badan:1.6;    --ls-badan:0;
  --t-badan-s:.875rem;  --lh-badan-s:1.55; --ls-badan-s:0;
  --t-ket:.8125rem;     --lh-ket:1.5;      --ls-ket:.003em;
  --t-mikro:.75rem;     --lh-mikro:1.45;   --ls-mikro:.006em;
  --t-alis:.6875rem;    --lh-alis:1.3;     --ls-alis:.075em;
  --t-angka:1.75rem;    --lh-angka:1.1;    --ls-angka:-.02em;

  /* --- Jarak: kelipatan 4 px, ditulis rem ------------------------- */
  --sp1:.25rem; --sp2:.5rem; --sp3:.75rem; --sp4:1rem; --sp5:1.25rem;
  --sp6:1.5rem; --sp7:2rem; --sp8:2.5rem;

  /* --- Sudut: makin besar permukaannya makin besar radiusnya ------ */
  --r-s:6px; --r-m:10px; --r-l:14px; --r-pil:999px;

  /* --- Kedalaman -------------------------------------------------
     Seluruh permukaan BURAM. Tidak ada backdrop-filter di dasbor ini:
     lapisan tembus pandang di atas peta choropleth menurunkan keterbacaan
     angka justru di tempat angkanya paling penting. Hierarki dibangun dari
     bayangan berlapis, dan permukaan yang lebih besar membawa bayangan yang
     lebih dalam supaya terbaca lebih tebal. */
  --sh1:0 1px 2px rgba(23,43,77,.05), 0 1px 1px rgba(23,43,77,.04);
  --sh2:0 2px 4px -1px rgba(23,43,77,.06), 0 4px 10px -2px rgba(23,43,77,.05);
  --sh3:0 6px 16px -4px rgba(23,43,77,.10), 0 2px 6px -2px rgba(23,43,77,.05);

  /* --- Gerak -----------------------------------------------------
     Kurva yang dipakai meniru pegas teredam kritis: bergerak cepat di awal,
     mengendap tanpa memantul. Pantulan disediakan hanya untuk gerak yang
     didahului lemparan jari -- dasbor ini tidak punya satu pun, jadi tidak
     ada pantulan di mana pun.
     --d-tekan 100 ms adalah anggaran umpan balik tekan: lebih lambat dari
     itu, rasa langsungnya hilang. */
  --e-keluar:cubic-bezier(.22,1,.36,1);
  --e-masuk:cubic-bezier(.64,0,.78,0);
  --e-halus:cubic-bezier(.32,.72,0,1);
  --d-tekan:100ms; --d-cepat:160ms; --d-sedang:240ms;
}

/* =====================================================================
   DASAR
   ===================================================================== */
html{font-size:100%}
html,body,[data-testid="stAppViewContainer"],[class*="st-emotion"]{
  font-family:__FONT__;
  font-optical-sizing:auto;
  -webkit-font-smoothing:antialiased;
  -moz-osx-font-smoothing:grayscale}
/* Aturan di atas menyapu [class*="st-emotion"], dan kelas itu ikut menempel
   pada span ikon Streamlit. Ikon Material adalah huruf ligatur: begitu
   font-family-nya diganti Inter, yang tampil bukan gambar panah melainkan
   nama ikonnya sebagai teks ("keyboard_arrow_down"). Dikembalikan di sini,
   sesudah aturan penyapu, supaya urutan kaskade yang menang. */
[data-testid="stIconMaterial"],span[data-testid="stIconMaterial"],
.material-symbols-rounded,[class*="st-emotion"] [data-testid="stIconMaterial"]{
  font-family:'Material Symbols Rounded','Material Symbols Outlined'!important;
  font-weight:normal;font-style:normal;letter-spacing:normal;
  text-transform:none;white-space:nowrap;word-wrap:normal;direction:ltr;
  -webkit-font-feature-settings:'liga';-webkit-font-smoothing:antialiased}
[data-testid="stAppViewContainer"]{background:var(--n1);color:var(--n8)}
[data-testid="stHeader"]{background:transparent}
.block-container,[data-testid="stMainBlockContainer"]{
  padding:var(--sp5) var(--sp7) var(--sp8)!important;max-width:100%!important}

/* Judul. Tiap tingkat membawa tracking dan leading-nya sendiri; tanpa itu
   satu nilai global akan benar di satu ukuran dan salah di semua sisanya. */
h1,h2,h3,h4,h5{color:var(--n9)!important;margin-top:0}
h2{font-size:var(--t-judul1)!important;font-weight:660!important;
  line-height:var(--lh-judul1)!important;letter-spacing:var(--ls-judul1)!important}
h3{font-size:var(--t-judul2)!important;font-weight:650!important;
  line-height:var(--lh-judul2)!important;letter-spacing:var(--ls-judul2)!important}
p,li,label,.stMarkdown{color:var(--n8);font-size:var(--t-badan);
  line-height:var(--lh-badan);letter-spacing:var(--ls-badan)}
a{color:var(--biru-teks);text-underline-offset:2px}
strong,b{font-weight:650}
small{font-size:var(--t-ket)}

/* Angka selalu tabular. Kolom angka yang lebarnya berubah tiap render
   membuat daftar prioritas terlihat bergoyang saat tanggal diganti. */
[data-testid="stMetricValue"],.sg-kpi-angka,.sg-prio-skor,.sg-rank,
.sg-jelas-nilai,.sg-sinyal-nilai,.sg-tgl-hari{font-variant-numeric:tabular-nums;
  font-feature-settings:"tnum" 1}

[data-testid="stCaptionContainer"],[data-testid="stCaptionContainer"] p{
  font-size:var(--t-ket)!important;line-height:var(--lh-ket)!important;
  letter-spacing:var(--ls-ket);color:var(--n6)!important}

/* Fokus papan tik terlihat di seluruh kendali. Tanpa ini, dasbor hanya dapat
   dipakai dengan tetikus. */
:focus-visible{outline:2px solid var(--biru-teks);outline-offset:2px;
  border-radius:var(--r-s)}

/* =====================================================================
   SIDEBAR -- hanya kendali; semua yang berupa hasil ada di area utama.
   Lebarnya dinaikkan dari 238 px ke 260 px: pada 238 px label metrik
   "Tolok ukur peringkat" pecah menjadi tiga baris dan kotak kendali
   terlihat rusak.
   ===================================================================== */
section[data-testid="stSidebar"]{width:260px!important;min-width:260px!important;
  max-width:260px!important;background:var(--n0);
  border-right:1px solid var(--n3)}
section[data-testid="stSidebar"] > div{width:260px!important}
section[data-testid="stSidebar"] .block-container,
[data-testid="stSidebarUserContent"]{padding:var(--sp2) var(--sp4) var(--sp7)!important}
[data-testid="stSidebarUserContent"] > div{gap:var(--sp3)}

.sg-merek{font-size:var(--t-judul2);font-weight:700;color:var(--n9);
  letter-spacing:var(--ls-judul2);line-height:var(--lh-judul2)}
.sg-merek-ket{font-size:var(--t-mikro);color:var(--n6);
  line-height:var(--lh-mikro);letter-spacing:var(--ls-mikro);
  margin:var(--sp1) 0 var(--sp3)}
.sg-grup{font-size:var(--t-alis);font-weight:700;
  letter-spacing:var(--ls-alis);text-transform:uppercase;color:var(--n6);
  margin:var(--sp5) 0 calc(var(--sp1) * -1)}

/* Tipografi sidebar satu langkah di bawah badan: pada lebar 260 px ukuran
   badan penuh membuat label kendali pecah dua baris. */
section[data-testid="stSidebar"] label,
section[data-testid="stSidebar"] label p,
section[data-testid="stSidebar"] [data-testid="stRadioOption"],
section[data-testid="stSidebar"] [data-baseweb="radio"] div{
  font-size:var(--t-ket)!important;line-height:var(--lh-ket)!important}
section[data-testid="stSidebar"] [data-testid="stCaptionContainer"],
section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p{
  font-size:var(--t-mikro)!important;line-height:var(--lh-mikro)!important}
section[data-testid="stSidebar"] [data-testid="stMetric"]{
  padding:var(--sp3) var(--sp4)}
section[data-testid="stSidebar"] [data-testid="stMetricValue"],
section[data-testid="stSidebar"] [data-testid="stMetricValue"] div{
  font-size:1.5rem;letter-spacing:var(--ls-angka)}
section[data-testid="stSidebar"] [data-testid="stSelectbox"]{
  font-size:var(--t-ket)}
section[data-testid="stSidebar"] [data-testid="stSliderTickBarMin"],
section[data-testid="stSidebar"] [data-testid="stSliderTickBarMax"]{
  font-size:var(--t-alis)}

/* Kotak informasi mode data. Ikonnya SVG sebaris, bukan karakter "ⓘ"/"⚠"
   yang dirender huruf sistem dan berubah bentuk antar mesin. */
.sg-info{background:var(--biru-muda);border:1px solid var(--biru-garis);
  border-radius:var(--r-m);padding:var(--sp3);color:#1e3a5f;
  font-size:var(--t-mikro);line-height:var(--lh-mikro);
  letter-spacing:var(--ls-mikro)}
.sg-info b{color:var(--n9);font-weight:650}
.sg-info-atas{display:flex;align-items:center;gap:var(--sp2);
  margin-bottom:var(--sp1);color:var(--n9)}
.sg-info-atas b{font-size:var(--t-ket)}
.sg-info--awas{background:#fffbeb;border-color:#fcd34d;color:#78350f}
.sg-info--awas .sg-info-atas,.sg-info--awas b{color:#92400e}

/* =====================================================================
   KEPALA HALAMAN
   ===================================================================== */
/* Pita identitas. Tetap terbaca ketika sidebar ditutup -- itu sebabnya nama
   produk diulang di sini alih-alih hanya hidup di panel kiri. */
.sg-topbar{display:flex;align-items:center;justify-content:space-between;
  gap:var(--sp4);flex-wrap:wrap;
  padding:var(--sp3) var(--sp4);margin:0 0 var(--sp5);
  background:var(--n0);border:1px solid var(--n3);border-radius:var(--r-l);
  box-shadow:var(--sh1)}
.sg-topbar-kiri{display:flex;align-items:center;gap:var(--sp2);min-width:0;
  color:var(--biru-teks)}
.sg-topbar-nama{font-size:var(--t-badan);font-weight:700;color:var(--n9);
  letter-spacing:-.01em}
.sg-topbar-pisah{width:1px;height:1.1em;background:var(--n3);
  margin:0 var(--sp1);flex:0 0 auto}
.sg-topbar-ket{font-size:var(--t-ket);color:var(--n6);
  overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.sg-topbar-kanan{font-size:var(--t-ket);font-weight:650;color:var(--n7);
  background:var(--n1);border:1px solid var(--n3);border-radius:var(--r-s);
  padding:.15rem .5rem;white-space:nowrap;flex:0 0 auto}
@media (max-width:720px){.sg-topbar-ket{display:none}}

.sg-head{display:flex;align-items:flex-end;justify-content:space-between;
  gap:var(--sp6);flex-wrap:wrap;margin:0 0 var(--sp6)}
.sg-h1{font-size:var(--t-display);font-weight:700;color:var(--n9);margin:0;
  letter-spacing:var(--ls-display);line-height:var(--lh-display)}
.sg-sub{font-size:var(--t-badan);color:var(--n6);margin:var(--sp2) 0 0;
  line-height:var(--lh-badan);max-width:74ch}
.sg-sub b{color:var(--n7);font-weight:650}
/* Garis pemisah tanggal dibuat setinggi seluruh kepala halaman, bukan
   setinggi dua baris teksnya sendiri: garis 60 px di samping paragraf 90 px
   terbaca sebagai potongan yang lupa diselesaikan. */
.sg-tgl{text-align:right;border-left:2px solid var(--n3);
  padding-left:var(--sp4);flex:0 0 auto;align-self:stretch;
  display:flex;flex-direction:column;justify-content:flex-end}
.sg-tgl-hari{font-size:var(--t-judul2);font-weight:650;color:var(--n9);
  white-space:nowrap;letter-spacing:var(--ls-judul2)}
.sg-tgl-ket{font-size:var(--t-mikro);color:var(--n6);margin-top:2px;
  letter-spacing:var(--ls-mikro)}

/* =====================================================================
   KARTU KPI -- angka adalah elemen visual utama, ikon hanya penanda.
   ===================================================================== */
.sg-kpi-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));
  gap:var(--sp3);margin:0 0 var(--sp4)}
.sg-kpi{background:var(--n0);border:1px solid var(--n3);border-radius:var(--r-l);
  padding:var(--sp4) var(--sp5);box-shadow:var(--sh1)}
/* min-height menampung label dua baris. Tanpa itu satu label yang lebih
   panjang ("Prioritas verifikasi hari ini") mendorong angkanya turun satu
   baris dan seluruh deret angka berhenti sebaris -- ketidaksejajaran yang
   langsung terbaca sebagai kecerobohan. */
.sg-kpi-atas{display:flex;align-items:flex-start;gap:var(--sp2);color:var(--n6);
  font-size:var(--t-alis);font-weight:700;letter-spacing:var(--ls-alis);
  text-transform:uppercase;line-height:var(--lh-alis);min-height:1.85rem}
.sg-kpi-ikon{width:22px;height:22px;flex:0 0 22px;display:inline-flex;
  align-items:center;justify-content:center;border-radius:var(--r-s);
  background:var(--biru-muda);color:var(--biru-teks);margin-top:-2px}
.sg-kpi-angka{color:var(--n9);font-size:var(--t-angka);font-weight:700;
  line-height:var(--lh-angka);letter-spacing:var(--ls-angka);margin-top:var(--sp2)}
.sg-kpi-ket{color:var(--n6);font-size:var(--t-mikro);margin-top:var(--sp1);
  letter-spacing:var(--ls-mikro)}

/* =====================================================================
   PITA STATUS -- satu kalimat yang menjawab "kondisinya bagaimana?".
   Bilah warna dipasang sebagai border kotaknya sendiri, bukan sebagai div
   kosong: div kosong di dalam flex container tingginya nol, jadi aksennya
   tidak pernah terlihat sama sekali.
   ===================================================================== */
.sg-status{background:var(--n0);border:1px solid var(--n3);border-left-width:4px;
  border-radius:var(--r-l);padding:var(--sp4) var(--sp5);margin:0 0 var(--sp4);
  box-shadow:var(--sh1)}
.sg-status-lbl{font-size:var(--t-alis);font-weight:700;
  letter-spacing:var(--ls-alis);text-transform:uppercase;color:var(--n6)}
.sg-status-teks{color:var(--n8);font-size:var(--t-badan-s);
  line-height:var(--lh-badan-s);margin-top:var(--sp2);
  display:flex;align-items:baseline;gap:var(--sp3);flex-wrap:wrap}
.sg-status-teks b{color:var(--n9);font-weight:650}
.sg-status-teks > span:last-child{flex:1;min-width:16rem}
.lencana{display:inline-block;padding:3px 12px;border-radius:var(--r-pil);
  color:#fff;font-weight:700;font-size:var(--t-mikro);letter-spacing:.03em;
  white-space:nowrap}

/* =====================================================================
   PITA ALUR KEPUTUSAN
   Rantai dan cap DEMO dipisah jadi dua anak flex. Sebelumnya cap didorong
   dengan margin-left:auto di dalam satu baris yang boleh membungkus,
   sehingga pada 1440 px ia jatuh sendirian ke baris kedua dan memiringkan
   seluruh kotak.
   ===================================================================== */
.sg-alur{display:flex;align-items:center;justify-content:space-between;
  gap:var(--sp4);flex-wrap:wrap;font-size:var(--t-mikro);color:var(--n6);
  margin:0 0 var(--sp5);padding:var(--sp3) var(--sp4);background:var(--n0);
  border:1px solid var(--n3);border-radius:var(--r-m);
  letter-spacing:var(--ls-mikro)}
.sg-alur-rantai{display:flex;align-items:center;gap:var(--sp2);flex-wrap:wrap}
.sg-alur-rantai b{color:var(--n9);font-weight:650}
.sg-alur-rantai .sg-alur-kunci{color:var(--waspada);font-weight:700}
.sg-alur-panah{display:inline-flex;color:var(--n4)}
/* margin-left:auto menahan cap di kanan BAIK ketika ia muat sebaris dengan
   rantai MAUPUN ketika ia terdorong ke baris kedua. Tanpa itu,
   justify-content:space-between hanya berlaku selama keduanya sebaris; begitu
   rantai memakai lebar penuh, cap jatuh rata kiri di bawahnya. */
.sg-alur-cap{font-size:var(--t-alis);background:#fffbeb;color:#92400e;
  border:1px solid #fde68a;padding:3px 9px;border-radius:var(--r-s);
  font-weight:700;letter-spacing:.04em;white-space:nowrap;margin-left:auto}

/* =====================================================================
   TAB -- navigasi, bukan hiasan.
   Dua set pemilih: [data-testid="stTab"] untuk Streamlit terkini (react-aria)
   dan [data-baseweb="tab"] untuk rilis lama. requirements.txt hanya menulis
   `streamlit>=1.30`, jadi keduanya dapat muncul di mesin penilai; menulis
   satu set saja berarti separuh gaya ini mati tanpa suara.
   ===================================================================== */
.stTabs [role="tablist"],.stTabs [data-baseweb="tab-list"]{
  gap:var(--sp1);border-bottom:1px solid var(--n3);
  position:sticky;top:0;z-index:20;background:var(--n1);
  padding-top:var(--sp1)}
.stTabs [data-testid="stTab"],.stTabs [data-baseweb="tab"]{
  font-weight:600;font-size:var(--t-badan-s);color:var(--n6);
  padding:var(--sp3) var(--sp4);border-radius:var(--r-s) var(--r-s) 0 0;
  transition:color var(--d-cepat) var(--e-halus),
             background var(--d-cepat) var(--e-halus)}
.stTabs [data-testid="stTab"]:hover,.stTabs [data-baseweb="tab"]:hover{
  color:var(--n8);background:var(--n2)}
/* Umpan balik terjadi saat ditekan, bukan saat dilepas. */
.stTabs [data-testid="stTab"]:active,.stTabs [data-baseweb="tab"]:active{
  transform:scale(.97);transition:transform var(--d-tekan) ease-out}
.stTabs [aria-selected="true"]{color:var(--n9)!important;font-weight:660}
/* Rilis terkini tidak lagi punya elemen penanda sendiri, jadi garis tab
   aktif digambar di sini. */
.stTabs [data-testid="stTab"]{position:relative}
.stTabs [data-testid="stTab"][aria-selected="true"]::after{content:"";
  position:absolute;left:var(--sp3);right:var(--sp3);bottom:-1px;height:2px;
  background:var(--biru);border-radius:2px 2px 0 0}
.stTabs [data-baseweb="tab-highlight"]{background:var(--biru)}
.stTabs [data-baseweb="tab-border"]{display:none}
[data-testid="stTabPanel"]{padding-top:var(--sp5)}

/* =====================================================================
   DAFTAR PRIORITAS -- alat pengambilan keputusan, bukan lembar sebar.
   ===================================================================== */
.sg-panel-judul{display:flex;align-items:baseline;justify-content:space-between;
  gap:var(--sp3);margin:0 0 var(--sp3)}
.sg-panel-judul h3{margin:0!important;font-size:var(--t-judul2)!important;
  font-weight:650!important}
.sg-panel-ket{font-size:var(--t-ket);color:var(--n6);white-space:nowrap}
.sg-prio{background:var(--n0);border:1px solid var(--n3);
  border-radius:var(--r-l);overflow:hidden;box-shadow:var(--sh1)}
.sg-prio-baris{display:block;padding:var(--sp3) var(--sp4);
  border-bottom:1px solid var(--n2);
  transition:background var(--d-cepat) var(--e-halus)}
.sg-prio-baris:last-child{border-bottom:0}
/* Latar berubah tipis saat kursor lewat, sebagai bantuan membaca baris yang
   lebar. Sengaja TANPA cursor:pointer dan tanpa terangkat: barisnya memang
   tidak dapat diklik, dan afordans palsu lebih buruk daripada tidak ada
   umpan balik sama sekali. */
.sg-prio-baris:hover{background:var(--n1)}
.sg-prio-kepala{display:flex;align-items:center;gap:var(--sp3)}
.sg-rank{font-size:var(--t-ket);font-weight:700;color:var(--biru-teks);
  width:1.4rem;flex:0 0 1.4rem}
.sg-prio-nama{font-weight:650;color:var(--n9);font-size:var(--t-judul3);
  line-height:var(--lh-judul3);letter-spacing:var(--ls-judul3)}
.sg-prio-prov{color:var(--n6);font-size:var(--t-mikro);line-height:var(--lh-mikro)}
.sg-prio-kanan{margin-left:auto;text-align:right;white-space:nowrap}
.sg-prio-skor{font-weight:700;font-size:var(--t-alis);
  letter-spacing:.03em;line-height:var(--lh-alis)}
.sg-prio-tingkat{font-size:var(--t-mikro);color:var(--n6);
  line-height:var(--lh-mikro);margin-top:3px}
.sg-prio-riwayat{font-size:var(--t-alis);color:var(--n6);margin-top:2px}
.sg-titik{display:inline-block;width:7px;height:7px;border-radius:50%;
  margin-right:5px;vertical-align:middle}
.sg-kosong{background:var(--n0);border:1px solid var(--n3);
  border-radius:var(--r-l);padding:var(--sp5);color:var(--n6);
  font-size:var(--t-badan-s);line-height:var(--lh-badan-s);box-shadow:var(--sh1)}

/* --- DI MANA / KAPAN sebagai sinyal terpisah -----------------------
   Satu skor gabungan menyembunyikan bahwa kemampuan model mengenali TEMPAT
   jauh lebih kuat daripada kemampuannya menentukan HARI (0,932 vs 0,774).
   Keduanya karena itu ditampilkan berdampingan, bukan dilebur. */
.sg-sinyal{display:flex;gap:var(--sp3);margin-top:var(--sp2)}
.sg-sinyal-item{flex:1;min-width:0}
.sg-sinyal-lbl{font-size:var(--t-alis);font-weight:700;letter-spacing:.06em;
  text-transform:uppercase;color:var(--n6);line-height:var(--lh-alis)}
.sg-bar{height:5px;border-radius:var(--r-pil);background:var(--n2);
  margin-top:var(--sp1);overflow:hidden}
.sg-bar > i{display:block;height:100%;border-radius:var(--r-pil)}
.sg-sinyal-nilai{font-size:var(--t-mikro);color:var(--n6);margin-top:3px;
  white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.sg-sinyal-nilai b{color:var(--n8)}
.sg-lencana-bukti{display:inline-block;padding:2px 8px;border-radius:var(--r-s);
  font-size:var(--t-alis);font-weight:700;letter-spacing:.03em}

/* =====================================================================
   PANEL "KENAPA WILAYAH INI DIPRIORITASKAN"
   ===================================================================== */
.sg-jelas{background:var(--n0);border:1px solid var(--n3);
  border-radius:var(--r-l);padding:var(--sp5);margin-top:var(--sp3);
  box-shadow:var(--sh1)}
.sg-jelas-status{font-size:var(--t-alis);font-weight:700;
  letter-spacing:var(--ls-alis);text-transform:uppercase}
.sg-jelas-judul{font-size:var(--t-judul2);font-weight:650;color:var(--n9);
  letter-spacing:var(--ls-judul2);margin:var(--sp1) 0 var(--sp3)}
.sg-jelas-baris{display:flex;align-items:center;gap:var(--sp4);
  padding:var(--sp2) 0;border-bottom:1px solid var(--n2)}
.sg-jelas-baris:last-of-type{border-bottom:0}
.sg-jelas-nama{width:7rem;flex:0 0 7rem;font-size:var(--t-alis);font-weight:700;
  letter-spacing:var(--ls-alis);text-transform:uppercase;color:var(--n6);
  line-height:var(--lh-alis)}
.sg-jelas-nama span{font-weight:400;text-transform:none;letter-spacing:0;
  font-size:var(--t-mikro)}
.sg-jelas-bar{flex:1;height:8px;border-radius:var(--r-pil);background:var(--n2);
  overflow:hidden}
.sg-jelas-bar > i{display:block;height:100%;border-radius:var(--r-pil)}
/* 9,75rem menampung baris terpanjang yang benar-benar muncul di sini --
   "peringkat 78/519 · 58 mm/3h" -- dalam satu baris. Pada 8,5rem satuannya
   terdorong turun sendirian dan kolom nilai terbaca seperti dua data. */
.sg-jelas-nilai{width:9.75rem;flex:0 0 9.75rem;text-align:right;
  font-size:var(--t-ket);font-weight:650;color:var(--n9);
  line-height:var(--lh-ket)}
.sg-jelas-nilai span{font-weight:400;font-size:var(--t-mikro);color:var(--n6)}
.sg-tafsir{margin-top:var(--sp4);font-size:var(--t-badan-s);color:var(--n8);
  line-height:var(--lh-badan-s)}
.sg-tafsir b{color:var(--n9)}
/* Sangkalan. Satu-satunya tempat merah dipakai di luar lencana tingkat --
   dan memang berarti bahaya salah baca, bukan dekorasi. */
.sg-sangkal{margin-top:var(--sp3);padding:var(--sp3) var(--sp4);
  border-radius:var(--r-m);background:#fef2f2;border:1px solid #fecaca;
  border-left:3px solid var(--waspada);font-size:var(--t-ket);color:#7f1d1d;
  line-height:var(--lh-ket)}
.sg-sangkal b{color:#7f1d1d;font-weight:700}
.sg-tindakan{margin-top:var(--sp3);font-size:var(--t-badan-s);color:var(--n8);
  line-height:var(--lh-badan-s)}
.sg-tindakan b{color:var(--n9)}

.kotak-fakta{background:var(--n0);border:1px solid var(--n3);
  border-radius:var(--r-l);padding:var(--sp4) var(--sp5);margin-top:var(--sp2);
  color:var(--n8);font-size:var(--t-badan-s);line-height:1.75;
  box-shadow:var(--sh1)}
.kotak-fakta b{color:var(--n9);font-weight:650}

/* =====================================================================
   KENDALI STREAMLIT
   ===================================================================== */
/* Warna aksen kendali dipaksa biru di sini juga, bukan hanya lewat
   .streamlit/config.toml: berkas itu hanya terbaca kalau Streamlit dijalankan
   dari akar proyek. Dijalankan dari direktori lain, Streamlit kembali ke
   merah bawaannya (#FF4B4B) dan radio serta slider ikut memakai warna yang
   di dasbor ini seharusnya hanya berarti WASPADA.

   Lingkaran radio SENGAJA tidak ikut ditimpa di sini. Pada Streamlit terkini
   ia terkubur tiga tingkat di dalam <label> dan satu-satunya pengait yang
   tersisa adalah kelas emotion berhash (`etak9234`) yang berganti tiap rilis.
   Pemilih struktural yang sempat dicoba -- `> div:first-of-type` -- justru
   mengenai pembungkus teksnya dan mengecat seluruh label selebar 166 px biru
   pekat. Lingkarannya sudah biru lewat primaryColor; menebak jalannya hanya
   menukar satu risiko dengan risiko yang lebih besar. */
[data-baseweb="radio"]:has(input:checked) > div{
  background:var(--biru)!important;border-color:var(--biru)!important}
[data-testid="stSlider"] div[role="slider"]{background:var(--biru)!important;
  border-color:var(--biru)!important}
[data-testid="stSliderThumbValue"]{color:var(--n9)!important;
  font-variant-numeric:tabular-nums}
[data-testid="stRadioOption"],[data-testid="stCheckbox"] label{
  transition:opacity var(--d-cepat) var(--e-halus)}
[data-testid="stRadioOption"]:active,[data-testid="stCheckbox"] label:active{
  opacity:.7;transition:opacity var(--d-tekan) ease-out}

/* Metrik. Bawaan Streamlit memotong nilai dengan elipsis, sehingga
   "2024-03-07" tampil sebagai "2024-0..." pada kolom sempit. */
[data-testid="stMetric"]{background:var(--n0);border:1px solid var(--n3);
  border-radius:var(--r-l);padding:var(--sp4);box-shadow:var(--sh1)}
[data-testid="stMetricValue"],[data-testid="stMetricValue"] div{
  color:var(--n9);font-size:1.6rem;font-weight:700;line-height:var(--lh-angka);
  letter-spacing:var(--ls-angka);
  white-space:normal;overflow:visible;text-overflow:clip}
[data-testid="stMetricLabel"],[data-testid="stMetricLabel"] div,
[data-testid="stMetricLabel"] p{color:var(--n6);font-size:var(--t-alis);
  font-weight:700;letter-spacing:.05em;text-transform:uppercase;
  line-height:var(--lh-alis);white-space:normal;overflow:visible;
  text-overflow:clip}

[data-testid="stDataFrame"]{border-radius:var(--r-m);overflow:hidden;
  border:1px solid var(--n3)}

/* Expander. Buka dan tutup memakai kurva yang saling mencerminkan, supaya
   jalan pulangnya terbaca sebagai jalan yang sama. */
[data-testid="stExpander"]{border:1px solid var(--n3);border-radius:var(--r-l);
  background:var(--n0);box-shadow:var(--sh1);overflow:hidden}
[data-testid="stExpander"] details > summary{padding:var(--sp3) var(--sp4);
  font-size:var(--t-badan-s);font-weight:650;color:var(--n8);
  transition:background var(--d-cepat) var(--e-masuk)}
[data-testid="stExpander"] details > summary:hover{background:var(--n1);
  transition:background var(--d-cepat) var(--e-keluar)}
[data-testid="stExpander"] details > summary:active{background:var(--n2);
  transition:background var(--d-tekan) ease-out}
[data-testid="stExpander"] [data-testid="stIconMaterial"]{
  transition:transform var(--d-sedang) var(--e-halus)}

/* Tombol. Satu-satunya tombol utama di dasbor ini adalah gerbang pengiriman,
   dan gerbang itu menolak -- jadi ia tetap biru antarmuka, bukan merah. */
[data-testid^="stBaseButton"]{border-radius:var(--r-m);font-weight:650;
  font-size:var(--t-badan-s);letter-spacing:0;
  transition:transform var(--d-tekan) ease-out,
             box-shadow var(--d-cepat) var(--e-halus),
             background var(--d-cepat) var(--e-halus)}
[data-testid="stBaseButton-primary"]{background:var(--biru-teks);
  border-color:var(--biru-teks);color:#fff;box-shadow:var(--sh1)}
[data-testid="stBaseButton-primary"]:hover{background:#1a5fb4;
  border-color:#1a5fb4;color:#fff;box-shadow:var(--sh2)}
[data-testid^="stBaseButton"]:active{transform:scale(.97)}

/* Kotak pesan. Bawaan Streamlit memakai latar jenuh dengan ikon besar; di
   halaman yang isinya belasan peringatan berturut-turut itu berubah jadi
   dinding warna. Yang dipakai di sini: latar sangat tipis, satu bilah aksen
   di kiri, dan tipografi yang sama dengan badan teks. */
[data-testid="stAlertContainer"]{border-radius:var(--r-m);
  border:1px solid var(--n3);border-left-width:3px;box-shadow:none;
  padding:var(--sp3) var(--sp4);font-size:var(--t-badan-s);
  line-height:var(--lh-badan-s)}
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentInfo"]){
  background:var(--biru-muda);border-color:var(--biru-garis);
  border-left-color:var(--biru-teks)}
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentWarning"]){
  background:#fffbeb;border-color:#fde68a;border-left-color:var(--siaga)}
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentError"]){
  background:#fef2f2;border-color:#fecaca;border-left-color:var(--waspada)}
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentSuccess"]){
  background:#f0fdf4;border-color:#bbf7d0;border-left-color:var(--normal)}

[data-testid="stCode"]{border-radius:var(--r-m);border:1px solid var(--n3)}
[data-testid="stJson"]{border-radius:var(--r-m);border:1px solid var(--n3);
  background:var(--n0)}
hr,[data-testid="stDivider"] hr{border-color:var(--n3);margin:var(--sp6) 0}

/* Tooltip bawaan dipakai di beberapa kendali; ukurannya disamakan dengan
   keterangan supaya tidak muncul sebagai teks 16 px di tengah panel 13 px. */
[data-testid="stTooltipContent"],[data-testid="stTooltipContent"] p{
  font-size:var(--t-ket)!important;line-height:var(--lh-ket)!important}

/* Label grafik Plotly ikut memakai Inter; tanpa ini sumbu dan legenda jatuh
   ke huruf bawaan Plotly dan grafik terlihat ditempel dari aplikasi lain. */
.js-plotly-plot .plotly text{font-family:__FONT__!important}

/* =====================================================================
   LAYAR SEMPIT -- peta dan daftar prioritas ditumpuk, bukan diperas.
   Pada 768 px, kolom 62/38 menyisakan peta selebar 270 px -- terlalu kecil
   untuk membedakan kabupaten. Ditumpuk, peta memakai seluruh lebar tersisa.
   ===================================================================== */
@media (max-width:900px){
  section[data-testid="stSidebar"],section[data-testid="stSidebar"] > div{
    width:212px!important;min-width:212px!important;max-width:212px!important}
}
@media (max-width:1100px){
  .block-container,[data-testid="stMainBlockContainer"]{
    padding:var(--sp4) var(--sp4) var(--sp8)!important}
  [data-testid="stHorizontalBlock"]{flex-wrap:wrap!important}
  [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]{
    flex:1 1 100%!important;width:100%!important;min-width:100%!important}
  .sg-head{flex-direction:column;align-items:flex-start;gap:var(--sp3)}
  .sg-h1{font-size:1.55rem;letter-spacing:-.018em}
  .sg-tgl{text-align:left;border-left:0;border-top:2px solid var(--n3);
    padding:var(--sp2) 0 0}
  .sg-jelas-nama{width:5.5rem;flex:0 0 5.5rem}
  .sg-jelas-nilai{width:7rem;flex:0 0 7rem}
}

/* =====================================================================
   PREFERENSI AKSESIBILITAS
   Gerak dikurangi bukan berarti umpan balik dihapus: yang tersisa adalah
   perubahan warna dan latar, yang tetap menjawab "tekanan saya diterima"
   tanpa satu pun benda bergerak di layar.
   ===================================================================== */
@media (prefers-reduced-motion:reduce){
  *,*::before,*::after{animation-duration:.01ms!important;
    animation-iteration-count:1!important;transition-duration:.01ms!important;
    scroll-behavior:auto!important}
  .stTabs [data-testid="stTab"]:active,.stTabs [data-baseweb="tab"]:active,
  [data-testid^="stBaseButton"]:active{transform:none}
}
@media (prefers-contrast:more){
  :root{--n3:#94a3b8;--n6:#475569;--biru-teks:#14508f}
  .sg-kpi,.sg-status,.sg-prio,.sg-jelas,.kotak-fakta,.sg-kosong,
  [data-testid="stMetric"],[data-testid="stExpander"]{border-width:2px}
}
"""


def css():
    """Lembar gaya lengkap, siap diserahkan ke st.markdown(unsafe_allow_html)."""
    return "<style>" + _font_terpasang() + _CSS.replace("__FONT__", FONT) + "</style>"


# ------------------------------------------------------------------ tema grafik
def tema_plotly(go):
    """Mendaftarkan template "sigap" dan menjadikannya bawaan.

    Grafik yang memakai warna dan huruf bawaan Plotly terbaca seperti tempelan
    dari aplikasi lain. Yang disamakan di sini hanya kerangkanya -- huruf,
    sumbu, kisi, kotak keterangan. Skala warna kerawanan pada peta TIDAK
    disentuh: ia membawa arti, bukan gaya.

    `go` diserahkan sebagai argumen supaya berkas ini tidak mengimpor Plotly
    sendiri; app.py sudah mengimpornya dan impor kedua hanya memperlambat
    waktu buka dasbor.
    """
    import plotly.io as pio

    # automargin menyerahkan lebar tepi kepada Plotly. Tanpa itu, margin kiri
    # yang dipaku nol memotong label sumbu terpanjang: grafik "Andil faktor"
    # menampilkan "Lereng" sebagai ".ereng" -- salah baca yang berdiri tepat di
    # sebelah angka persentasenya.
    sumbu = dict(
        showgrid=True, gridcolor=TRACK, gridwidth=1, zeroline=False,
        linecolor=GARIS, ticks="outside", tickcolor=GARIS, ticklen=4,
        automargin=True, tickfont=dict(size=11, color=REDUP),
        title=dict(font=dict(size=11, color=REDUP)))

    pio.templates["sigap"] = go.layout.Template(layout=go.Layout(
        font=dict(family=FONT, size=12, color=TEKS),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        colorway=[BIRU_KUAT, SINYAL_DIMANA, "#0369a1", "#15803d", "#a16207"],
        xaxis=sumbu, yaxis=sumbu,
        margin=dict(t=24, b=8, l=0, r=0),
        hoverlabel=dict(bgcolor="#ffffff", bordercolor=GARIS,
                        font=dict(family=FONT, size=12, color=TEKS)),
        legend=dict(font=dict(size=11, color=REDUP), bgcolor="rgba(0,0,0,0)",
                    orientation="h", yanchor="bottom", y=1.02,
                    xanchor="left", x=0),
        title=dict(font=dict(family=FONT, size=15, color=NAVY))))

    pio.templates.default = "plotly_white+sigap"
