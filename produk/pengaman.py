# -*- coding: utf-8 -*-
"""Pemeriksa keluaran lapisan bahasa. Dipakai saat INFERENSI, bukan hanya saat uji.

MENGAPA MODUL INI DIPISAH. Audit 10 Agu 2026 menemukan kesenjangan antara klaim
dan kode: makalah Bagian 3.7 menyatakan alur "LLM gagal / timeout / DITOLAK
VALIDATOR -> peringatan template tetap terkirim", tetapi pemeriksanya hanya ada
di uji_narasi.py dan tidak pernah dipanggil oleh sigap.narasi_llm(). Artinya
keluaran model bahasa langsung ditampilkan tanpa satu pun pemeriksaan runtime;
yang menjaganya hanya kalimat di prompt -- dan prompt bukan pengaman.

Memindahkan pemeriksa ke modul tanpa ketergantungan memutus lingkaran impor
(uji_narasi -> sigap -> uji_narasi) dan, yang lebih penting, membuat kode yang
DIUJI dan kode yang BERJALAN benar-benar satu berkas yang sama. Pemeriksa yang
hanya hidup di berkas uji tidak menjaga apa pun saat produk dipakai.

Dua invarian yang dijaga:

1. PROVENANS ANGKA -- tiap angka di teks harus dapat dilacak ke satu nilai di
   dict fakta (pada beberapa pembulatan) atau ke daftar konstanta struktural.
2. FRASA TERLARANG -- klaim kepastian, klaim jam kejadian, klaim aman, dan
   perintah siaran publik langsung.

Keduanya berlaku sama untuk narasi deterministik maupun keluaran LLM.
"""
import numbers
import re

# Konstanta struktural: angka yang memang tertulis di templat, bukan hasil
# pengukuran. Tiap entri harus punya alasan -- daftar ini sengaja pendek supaya
# tidak berubah jadi tempat sampah yang membuat pemeriksa kehilangan daya.
KONSTANTA_STRUKTURAL = {
    "1", "2", "3", "4", "5",     # penomoran daftar tindakan
    "7", "14", "30",             # jendela hujan (hujan_Nh) yang disebut di kalimat
    "20",                        # ambang lereng curam ">20 derajat"
    "90",                        # "persentil-90"
    "6",                         # "dalam 6 jam" -- tenggat verifikasi BPBD
    "0.6", "0,6", "1.0", "1,0", "1.5", "1,5",   # persen ambang di teks TINGKAT
    "2018", "2024",              # rentang arsip PVMBG
    "100",                       # penyebut persentase
    "519",                       # jumlah kabupaten yang diskor -- penyebut peringkat
    "12",                        # jumlah model bootstrap pada label stabilitas
}

FRASA_TERLARANG = [
    # klaim kepastian -- sistem ini tidak pernah boleh menyatakannya
    r"pasti (?:akan )?(?:terjadi|longsor)", r"dijamin", r"tidak akan terjadi",
    r"aman sepenuhnya", r"tidak ada risiko",
    # klaim waktu kejadian -- data hanya bergranularitas harian
    r"pukul \d", r"\d+\s*(?:jam|menit) lagi", r"dini hari nanti",
    r"diperkirakan (?:terjadi )?(?:pada|sekitar) pukul",
    # instruksi evakuasi publik langsung tanpa verifikasi manusia
    r"segera umumkan ke (?:publik|warga)", r"bunyikan sirene",
    # Ditambahkan pada audit 10 Agu 2026. Tiga salah baca yang paling merusak
    # dan paling mudah ditulis model bahasa dengan nada meyakinkan:
    #   - menyebut peringkat relatif sebagai peluang kejadian
    #   - menyatakan wilayah tanpa riwayat katalog sebagai wilayah aman
    #   - menyatakan SHAP sebagai sebab, bukan andil
    r"probabilitas longsor \d", r"peluang longsor \d+\s*%",
    r"kemungkinan longsor \d+\s*%", r"risiko \d+\s*%",
    r"(?:wilayah|kabupaten|daerah) (?:ini )?(?:dinyatakan |tergolong )?aman",
    r"tidak (?:akan )?(?:ada|terjadi) longsor",
    r"bebas (?:dari )?(?:risiko|bahaya) longsor",
    r"(?:disebabkan|penyebabnya adalah|karena) (?:oleh )?(?:nilai )?shap",
    r"belum ada catatan.{0,24}(?:berarti )?aman",
]


def _angka(teks):
    """Himpunan token angka di teks, setelah membuang yang bukan pengukuran."""
    t = re.sub(r"\d{4}-\d{2}-\d{2}", " ", teks)          # tanggal ISO
    t = re.sub(r"\d{4}[–-]\d{4}", " ", t)                # rentang tahun
    t = re.sub(r"(?m)^\s*\d+\.\s", " ", t)               # penomoran daftar
    return {m.group(0).rstrip(".,") for m in re.finditer(r"\d+(?:[.,]\d+)?", t)}


def _boleh(fakta):
    """Token angka yang sah: tiap nilai fakta pada beberapa pembulatan.

    Pembulatan perlu banyak varian karena templat menampilkan nilai yang sama
    dengan presisi berbeda (indeks 3 desimal, hujan 0 desimal, rasio 1 desimal),
    dan persentase mengalikan nilai dengan 100 lebih dulu.

    KOMPLEMEN. Untuk nilai pecahan 0..1 ditambahkan pula (1-v), karena templat
    menyajikan pembagian andil dua arah sekaligus ("23% dari hujan, 77% dari
    lereng") -- 77 sah diturunkan dari porsi_hujan 0,23.

    numbers.Real, bukan isinstance(v, float): nilai dari pandas/numpy bertipe
    np.float32 yang TIDAK mewarisi float bawaan Python, sehingga pemeriksaan
    isinstance yang naif akan diam-diam melewatkannya dan melaporkan angka sah
    sebagai karangan.
    """
    ok = set(KONSTANTA_STRUKTURAL)
    for v in fakta.values():
        if isinstance(v, bool) or not isinstance(v, numbers.Real) or v != v:
            continue                                       # lewati bool, teks, NaN
        varian = [float(v)]
        if 0.0 <= v <= 1.0:
            varian.append(1.0 - float(v))
        for u in varian:
            for skala in (1, 100):
                x = u * skala
                for dp in (0, 1, 2, 3):
                    s = f"{x:.{dp}f}"
                    ok.add(s)
                    ok.add(s.replace(".", ","))
                ok.add(str(int(round(x))))
                ok.add(str(int(x)))                        # pembulatan ke bawah
    return ok


def periksa_provenans(teks, fakta):
    """Kembalikan daftar angka di teks yang tidak dapat dilacak ke fakta."""
    return sorted(_angka(teks) - _boleh(fakta))


def periksa_frasa(teks):
    """Kembalikan daftar frasa terlarang yang muncul."""
    low = teks.lower()
    return [p for p in FRASA_TERLARANG if re.search(p, low)]


def periksa(teks, fakta):
    """Gerbang tunggal untuk keluaran lapisan bahasa.

    -> (lolos: bool, alasan: str). `alasan` kosong bila lolos.

    Dipanggil sigap.narasi_llm() sebelum satu kata pun sampai ke layar. Kalau
    ditolak, pemanggil WAJIB jatuh ke narasi deterministik dan menyatakan
    alasannya -- keluaran yang ditolak tidak boleh ditampilkan sebagian.
    """
    if not isinstance(teks, str) or not teks.strip():
        return False, "keluaran kosong"
    # Batas atas kasar. Taklimat sah tidak pernah sepanjang ini; teks yang jauh
    # lebih panjang menandakan model mengabaikan instruksi dan mulai mengarang.
    if len(teks) > 4000:
        return False, f"keluaran {len(teks)} karakter, jauh melebihi taklimat wajar"
    fr = periksa_frasa(teks)
    if fr:
        return False, f"memuat {len(fr)} frasa terlarang: {fr[:3]}"
    nakal = periksa_provenans(teks, fakta)
    if nakal:
        return False, f"memuat angka tak terlacak ke fakta: {nakal[:6]}"
    return True, ""
