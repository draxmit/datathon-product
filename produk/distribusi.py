# -*- coding: utf-8 -*-
"""Lapisan distribusi: dari skor kabupaten menjadi pesan yang siap dikirim.

MODUL INI TIDAK PERNAH MENGIRIM APA PUN. Ia menyusun muatan pesan, menentukan
penerima menurut tingkat, dan menulis log pengiriman tersimulasi. Pengiriman
sungguhan ke WhatsApp/SMS menuntut nomor telepon petugas asli, perjanjian dengan
BPBD, dan gerbang berbayar -- tiga hal yang tidak dimiliki proyek ini, dan yang
tidak boleh dipalsukan. Setiap muatan diberi tanda `simulasi: true`.

MENGAPA LAPISAN INI DIPISAH. Taklimat di layar hanya berguna bagi orang yang
sudah membuka dasbor. Nilai peringatan dini justru ada pada orang yang BELUM
membuka apa pun. Memisahkan penyusunan pesan dari tampilan membuat kanal baru
(surel, Telegram, radio panggil) cukup menambah satu fungsi format, tanpa
menyentuh mesin skor.

TIGA KENDALA NYATA YANG MEMBENTUK DESAIN INI.

1. SMS dibatasi 160 karakter. Taklimat penuh tidak muat, dan memangkasnya
   sembarangan berisiko membuang justru kalimat pengamannya. Karena itu format
   SMS disusun dari anggaran karakter eksplisit, dan pengaman "bukan peringatan
   publik" dialokasikan lebih dulu sebelum sisa ruang diisi angka.

2. Penerima berbeda per tingkat. Mengirim segalanya ke semua orang adalah cara
   tercepat membuat peringatan diabaikan. PANTAU hanya masuk laporan harian;
   hanya WASPADA yang membangunkan pusdalops provinsi.

3. Nomor kontak tidak boleh terlihat asli. Roster memakai penanda yang jelas
   palsu (+62-XXX-DEMO-nn) supaya tidak ada yang salah mengira berkas ini
   memuat data kontak petugas sungguhan.
"""
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))

import json
from datetime import datetime, timezone

import sigap

LOG = _os.path.join(_HERE, "log_distribusi.jsonl")
BATAS_SMS = 160

# Kebijakan eskalasi: tingkat -> kanal dan peran penerima.
KEBIJAKAN = {
    "waspada": {
        "kanal": ["whatsapp", "sms"],
        "peran": ["BPBD kabupaten — piket", "Pusdalops provinsi"],
        "tenggat": "6 jam",
    },
    "siaga": {
        "kanal": ["whatsapp"],
        "peran": ["BPBD kabupaten — piket"],
        "tenggat": "12 jam",
    },
    "pantau": {
        "kanal": ["laporan_harian"],
        "peran": ["BPBD kabupaten — laporan harian"],
        "tenggat": "—",
    },
    "normal": {"kanal": [], "peran": [], "tenggat": "—"},
}


def penerima(fakta):
    """Daftar penerima untuk satu kabupaten. Kontak sengaja jelas palsu."""
    k = KEBIJAKAN[fakta["tingkat"]]
    kab = fakta["kabupaten"]
    out = []
    for i, peran in enumerate(k["peran"], 1):
        wilayah = kab if "kabupaten" in peran.lower() else fakta["provinsi"]
        out.append({"peran": peran, "wilayah": wilayah,
                    "kontak": f"+62-XXX-DEMO-{i:02d}"})
    return out


def pesan_whatsapp(fakta, teks_taklimat=None):
    """Muatan WhatsApp: kepala ringkas + taklimat penuh + tombol tindak lanjut.

    Berbeda dari SMS yang dibatasi 160 karakter, di sini ruangnya cukup untuk
    menaruh SELURUH konteks di depan: peringkat, hujan, bukti, dan -- yang
    paling penting -- penyangkalan bahwa ini konfirmasi. Kepala diletakkan di
    ATAS taklimat karena pesan panjang di ponsel sering hanya terbaca dua baris
    pertamanya pada notifikasi; kalau penyangkalannya ada di bawah, ia tidak
    pernah terbaca oleh orang yang paling perlu membacanya.
    """
    teks = teks_taklimat if teks_taklimat is not None else sigap.narasi(fakta)
    pr_w, pr_k = fakta.get("peringkat_di_mana"), fakta.get("peringkat_kapan")
    n_tot = fakta.get("dari_total_kabupaten", sigap.N_KABUPATEN)
    n_riw = fakta.get("longsor_tercatat")
    kepala = [
        "*[DEMO — pesan ini tidak benar-benar dikirim]*",
        f"*SIGAP {sigap.TINGKAT[fakta['tingkat']]['label']} — "
        f"{fakta['kabupaten']}, {fakta['provinsi']}*  ({fakta['tanggal']})",
        "",
        "*Bukan konfirmasi longsor.* Wilayah ini _diprioritaskan untuk "
        "verifikasi lapangan_, bukan dinyatakan sedang atau akan longsor.",
        "",
        "*Kenapa diprioritaskan*",
        f"• Struktural (di mana): peringkat {pr_w} dari {n_tot}"
        if pr_w else "• Struktural (di mana): —",
        f"• Hujan (kapan): peringkat {pr_k} dari {n_tot}"
        if pr_k else "• Hujan (kapan): —",
        f"• Hujan 3 hari: {fakta['hujan_3h']:.0f} mm",
        (f"• Bukti historis: {n_riw} kejadian tercatat (katalog PVMBG)"
         if n_riw else "• Bukti historis: belum ada kejadian tercatat — "
                       "artinya catatannya kosong, BUKAN berarti aman"),
        f"• Status data: {fakta.get('status_mode', 'arsip tervalidasi')}",
        "",
        f"*Tindakan yang diminta:* verifikasi lapangan dalam "
        f"{KEBIJAKAN[fakta['tingkat']]['tenggat']}. Peringatan ke publik "
        "hanya boleh setelah petugas menemukan tanda lapangan.",
        "",
        "──────────",
        "",
    ]
    return {
        "kanal": "whatsapp",
        "judul": f"SIGAP {sigap.TINGKAT[fakta['tingkat']]['label']} — "
                 f"{fakta['kabupaten']}",
        "badan": "\n".join(kepala) + teks,
        "aksi": [
            {"label": "Tandai sudah diverifikasi", "jenis": "callback"},
            {"label": "Laporkan temuan lapangan", "jenis": "form"},
            {"label": "Eskalasi ke provinsi", "jenis": "callback"},
        ],
    }


def pesan_sms(fakta):
    """Muatan SMS dalam 160 karakter, pengaman dialokasikan lebih dulu.

    Urutan pengisian: identitas dan tingkat, lalu pengaman, baru angka. Kalau
    ruang habis, yang hilang adalah angka pendukung -- bukan kalimat yang
    mencegah pesan ini dibaca sebagai perintah evakuasi.
    """
    lbl = sigap.TINGKAT[fakta["tingkat"]]["label"]
    tgl = fakta["tanggal"][8:10] + "/" + fakta["tanggal"][5:7]
    kepala = f"SIGAP {lbl} {fakta['kabupaten']} {tgl}: "
    pengaman = ". BUKAN peringatan publik, verifikasi dulu."
    sisa = BATAS_SMS - len(kepala) - len(pengaman)

    isi = f"hujan 3h {fakta['hujan_3h']:.0f}mm"
    r = fakta["rasio_thd_normal"]
    if r == r and r >= 1.3:
        tambah = f" ({r:.1f}x normal)"
        if len(isi) + len(tambah) <= sisa:
            isi += tambah
    tenggat = KEBIJAKAN[fakta["tingkat"]]["tenggat"]
    if tenggat != "—":
        tambah = f". Cek lapangan <{tenggat}"
        if len(isi) + len(tambah) <= sisa:
            isi += tambah
    # Cakupan bukti historis, diisi PALING AKHIR. Urutannya disengaja: bila
    # ruang habis, yang hilang adalah keterangan bukti -- bukan angka hujan,
    # tenggat, maupun kalimat pengaman. Ditulis sebagai hitungan kejadian, bukan
    # sebagai tingkat risiko: "0 kejadian tercatat" berarti katalognya kosong,
    # bukan berarti wilayahnya aman.
    n_riw = fakta.get("longsor_tercatat")
    if n_riw is not None:
        tambah = (f". Riwayat {n_riw} kejadian" if n_riw
                  else ". Blm ada riwayat tercatat")
        if len(isi) + len(tambah) <= sisa:
            isi += tambah

    teks = kepala + isi[:sisa] + pengaman
    assert len(teks) <= BATAS_SMS, f"SMS {len(teks)} karakter, melebihi {BATAS_SMS}"
    return {"kanal": "sms", "badan": teks, "panjang": len(teks)}


def payload_webhook(fakta):
    """Muatan JSON untuk integrasi sistem BPBD yang sudah ada."""
    return {
        "kanal": "webhook",
        "skema": "sigap-longsor/v1",
        "simulasi": True,
        # Redundan dengan `simulasi`, dan disengaja: sistem penerima yang hanya
        # membaca satu medan status tidak boleh punya kesempatan membaca yang
        # salah. Keduanya harus dilanggar sekaligus untuk mengira ini nyata.
        "mode": "demo",
        "terkirim": False,
        "mode_data": fakta.get("mode", "arsip"),
        "status_mode_data": fakta.get("status_mode"),
        "prakiraan_hujan": fakta.get("prakiraan_hujan"),
        "kabupaten": fakta["kabupaten"], "provinsi": fakta["provinsi"],
        "tanggal": fakta["tanggal"], "tingkat": fakta["tingkat"],
        "indeks": round(fakta["indeks"], 4),
        "indeks_adalah_probabilitas": False,
        "hujan_3h_mm": round(fakta["hujan_3h"], 1),
        "rasio_thd_normal_musiman": (None if fakta["rasio_thd_normal"] != fakta["rasio_thd_normal"]
                                     else round(fakta["rasio_thd_normal"], 2)),
        "porsi_andil_hujan": round(fakta["porsi_hujan"], 3),
        # Peringkat, bukan persentil 0..1: sistem penerima yang membaca "0,997"
        # akan menampilkannya sebagai 99,7% dan seluruh pengamanan semantik di
        # dasbor menjadi sia-sia begitu angkanya keluar dari layar ini.
        "peringkat_di_mana": fakta.get("peringkat_di_mana"),
        "peringkat_kapan": fakta.get("peringkat_kapan"),
        "dari_total_kabupaten": fakta.get("dari_total_kabupaten"),
        "peringkat_adalah_probabilitas": False,
        "longsor_tercatat": fakta.get("longsor_tercatat"),
        "tingkat_bukti": fakta.get("tingkat_bukti"),
        "bukti_adalah_ukuran_risiko": False,
        "butuh_verifikasi_manusia": True,
        "boleh_siarkan_ke_publik": False,
    }


def rencana(tgl, ambang_indeks=None, pakai_llm=False, mode="arsip"):
    """Susun seluruh muatan untuk satu tanggal. Tidak mengirim apa pun.

    `mode` WAJIB diteruskan dari pemanggil. Sampai audit 10 Agu 2026 fungsi ini
    memaku mode arsip, sehingga tab distribusi diam-diam menyusun pesan dari
    skor ARSIP sementara seluruh tab lain menampilkan skor mode terkini -- dan
    pada tanggal setelah 2024-12-31 ia berhenti dengan IndexError mentah.
    Ketidakcocokan mode pada lapisan yang menyusun pesan ke petugas adalah
    kegagalan yang paling tidak boleh terjadi diam-diam.
    """
    cfg, *_ = sigap.muat(mode)
    if ambang_indeks is None:
        ambang_indeks = cfg["AMBANG"]["pantau"]["indeks"]
    skor = sigap.skor_harian(tgl, mode)
    terpicu = skor[skor.indeks >= ambang_indeks]

    kiriman = []
    for _, baris in terpicu.iterrows():
        # `mode` diteruskan agar muatan membawa status data yang benar; normal
        # musiman di dalamnya tetap dihitung dari arsip tervalidasi pada kedua
        # mode (lihat sigap.ringkas_kabupaten).
        f = sigap.ringkas_kabupaten(baris, tgl, mode)
        kanal = KEBIJAKAN[f["tingkat"]]["kanal"]
        if not kanal:
            continue
        teks, sumber = (sigap.narasi_llm(f) if pakai_llm
                        else (sigap.narasi(f), "deterministik"))
        muatan = {}
        if "whatsapp" in kanal:
            muatan["whatsapp"] = pesan_whatsapp(f, teks)
        if "sms" in kanal:
            muatan["sms"] = pesan_sms(f)
        if "laporan_harian" in kanal:
            muatan["laporan_harian"] = {"kanal": "laporan_harian",
                                        "badan": f"{f['kabupaten']}: indeks "
                                                 f"{f['indeks']:.3f}, tanpa tindakan lapangan."}
        muatan["webhook"] = payload_webhook(f)
        kiriman.append({"kabupaten": f["kabupaten"], "provinsi": f["provinsi"],
                        "tingkat": f["tingkat"], "indeks": f["indeks"],
                        "sumber_narasi": sumber,
                        "penerima": penerima(f), "muatan": muatan})
    return {"tanggal": tgl, "ambang_indeks": ambang_indeks,
            "n_dipantau": len(skor), "n_terpicu": len(terpicu),
            "kiriman": kiriman}


def simulasikan(rc, path_log=LOG):
    """Tulis log pengiriman tersimulasi. Tidak ada jaringan yang disentuh."""
    stempel = datetime.now(timezone.utc).isoformat()
    baris = []
    for k in rc["kiriman"]:
        for p in k["penerima"]:
            for kanal, m in k["muatan"].items():
                if kanal == "webhook":
                    continue
                baris.append({
                    "waktu_simulasi": stempel, "simulasi": True, "terkirim": False,
                    "alasan": "tanpa gerbang pengiriman — muatan disusun, tidak dikirim",
                    "tanggal_peringatan": rc["tanggal"], "kabupaten": k["kabupaten"],
                    "tingkat": k["tingkat"], "peran": p["peran"],
                    "kontak": p["kontak"], "kanal": kanal,
                    "panjang_karakter": len(m.get("badan", "")),
                    "sumber_narasi": k["sumber_narasi"],
                })
    with open(path_log, "a", encoding="utf-8") as fh:
        for b in baris:
            fh.write(json.dumps(b, ensure_ascii=False) + "\n")
    return baris


if __name__ == "__main__":
    print("=" * 72)
    print("SIMULASI DISTRIBUSI — tidak ada pesan yang benar-benar dikirim")
    print("=" * 72)
    for tgl in ["2024-03-07", "2019-09-11"]:
        rc = rencana(tgl)
        print(f"\n{tgl}: {rc['n_terpicu']}/{rc['n_dipantau']} kabupaten terpicu, "
              f"{len(rc['kiriman'])} perlu distribusi")
        if not rc["kiriman"]:
            print("  tidak ada yang dikirim — pada hari kering sistem memang diam")
            continue
        per_kanal = {}
        for k in rc["kiriman"]:
            for kanal in k["muatan"]:
                if kanal != "webhook":
                    per_kanal[kanal] = per_kanal.get(kanal, 0) + len(k["penerima"])
        print("  " + ", ".join(f"{v} pesan {kk}" for kk, v in sorted(per_kanal.items())))
        log = simulasikan(rc)
        print(f"  {len(log)} baris ditulis ke log_distribusi.jsonl")

        c = rc["kiriman"][0]
        print(f"\n  --- contoh SMS ({c['kabupaten']}, {c['tingkat']}) ---")
        if "sms" in c["muatan"]:
            sms = c["muatan"]["sms"]
            print(f"  {sms['badan']}")
            print(f"  [{sms['panjang']}/{BATAS_SMS} karakter]")
        else:
            print(f"  tingkat '{c['tingkat']}' tidak memakai SMS — "
                  f"kanalnya {', '.join(KEBIJAKAN[c['tingkat']]['kanal'])}")
        print(f"\n  --- webhook ({c['kabupaten']}) ---")
        print("  " + json.dumps(c["muatan"]["webhook"], ensure_ascii=False, indent=2)
              .replace("\n", "\n  "))
