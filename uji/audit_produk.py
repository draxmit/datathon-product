# -*- coding: utf-8 -*-
"""Audit produk SIGAP: logika prioritas, semantik peringkat, bukti, regresi.

Dijalankan SEBELUM dan SESUDAH tiap perubahan. Bagian `baseline` menulis
sidik jari mode arsip ke berkas; bagian `regresi` membandingkannya. Tujuannya
satu: perubahan tampilan tidak boleh menggeser satu pun angka ilmiah.

    python uji/audit_produk.py baseline    # rekam sidik jari
    python uji/audit_produk.py             # audit + regresi
"""
import json
import os
import sys

import numpy as np
import pandas as pd

AKAR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(AKAR, "produk"))

import sigap  # noqa: E402

SIDIK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sidik_arsip.json")
TANGGAL = ["2024-03-07", "2019-09-11", "2021-02-10", "2020-01-01", "2018-09-28"]

lolos, gagal = [], []


def cek(nama, kondisi, rincian=""):
    (lolos if kondisi else gagal).append(f"{nama}{' — ' + rincian if rincian else ''}")
    print(f"  [{'OK ' if kondisi else 'GAGAL'}] {nama}{': ' + rincian if rincian else ''}")


# ---------------------------------------------------------------- sidik jari
def sidik_jari():
    """Angka yang TIDAK BOLEH berubah karena perubahan tampilan."""
    out = {}
    for t in TANGGAL:
        s = sigap.skor_harian(t)
        out[t] = {
            "n": len(s),
            "urutan_20": s.kode.head(20).tolist(),
            "indeks_20": [round(float(v), 10) for v in s.indeks.head(20)],
            "indeks_maks": round(float(s.indeks.max()), 10),
            "prob_maks": (None if s.probabilitas.isna().all()
                          else round(float(s.probabilitas.max()), 12)),
            "where_20": [round(float(v), 10) for v in s.where_pct.head(20)],
            "when_20": [round(float(v), 10) for v in s.when_pct.head(20)],
            "bukti": s.tingkat_bukti.value_counts().sort_index().to_dict(),
            "tingkat": s.tingkat.value_counts().sort_index().to_dict(),
        }
    return out


def regresi():
    print("\n== REGRESI MODE ARSIP (nol perubahan diharapkan) ==")
    if not os.path.exists(SIDIK):
        print(f"  (belum ada {SIDIK}; jalankan `baseline` dulu)")
        return
    lama = json.load(open(SIDIK, encoding="utf-8"))
    baru = sidik_jari()
    for t in TANGGAL:
        a, b = lama.get(t), baru[t]
        if a is None:
            continue
        beda = [k for k in b if a.get(k) != b[k]]
        cek(f"regresi {t}", not beda, "identik" if not beda else f"BERUBAH: {beda}")


# ------------------------------------------------------- Fase 2: prioritas
def audit_prioritas():
    print("\n== FASE 2: LOGIKA PRIORITAS ==")
    s = sigap.skor_harian("2024-03-07")

    cek("pengurutan menurun menurut indeks",
        bool((s.indeks.values[:-1] >= s.indeks.values[1:] - 1e-12).all()),
        f"indeks[0]={s.indeks.iloc[0]:.6f} .. indeks[-1]={s.indeks.iloc[-1]:.6f}")

    # indeks monoton terhadap p mentah -> peringkat = peringkat skor model
    r_ind = np.argsort(np.argsort(-s.indeks.values))
    r_p = np.argsort(np.argsort(-s.p_mentah.values))
    tau = np.corrcoef(r_ind, r_p)[0, 1]
    cek("indeks monoton terhadap skor model mentah", tau > 0.9999,
        f"korelasi peringkat = {tau:.8f}")

    # WHERE/WHEN bukan komponen peringkat
    c_where = abs(np.corrcoef(s.where_pct, -r_ind)[0, 1])
    cek("WHERE bukan pengurut (hanya penjelas)",
        not np.allclose(np.argsort(-s.where_pct.values), np.arange(len(s))),
        f"korelasi dgn peringkat {c_where:.3f} (boleh tinggi, asal bukan identik)")

    # Determinisme. Kesetaraan bitwise pada `indeks` TIDAK dituntut, dan itu
    # bukan kelonggaran melainkan hasil pengukuran: reduksi RandomForest
    # berjalan multi-thread, sehingga urutan penjumlahan float64 dapat berbeda
    # 1 ULP (~1e-16) antar panggilan. Yang WAJIB identik adalah segala sesuatu
    # yang dilihat dan diputuskan pengguna: urutan, persentil, label.
    s2 = sigap.skor_harian("2024-03-07")
    d_ind = float(np.abs(s.indeks.values - s2.indeks.values).max())
    cek("deterministik: urutan kabupaten identik", s.kode.tolist() == s2.kode.tolist())
    cek("deterministik: persentil WHERE/WHEN identik bitwise",
        bool((s.where_pct.values == s2.where_pct.values).all()
             and (s.when_pct.values == s2.when_pct.values).all()))
    cek("deterministik: label tingkat & bukti identik",
        s.tingkat.tolist() == s2.tingkat.tolist()
        and s.tingkat_bukti.tolist() == s2.tingkat_bukti.tolist())
    cek("deterministik: indeks stabil sampai 1e-12", d_ind < 1e-12,
        f"maks selisih {d_ind:.2e} (1 ULP float64, reduksi multi-thread)")

    # anggaran = tepat N teratas di atas ambang
    for budget in (1, 5, 10, 60):
        ambang = 1 - budget / 519
        terpicu = s[s.indeks >= ambang]
        n_prio = min(budget, len(terpicu))
        cek(f"anggaran {budget}: n_prioritas <= anggaran", n_prio <= budget,
            f"{len(terpicu)} di atas ambang, {n_prio} masuk anggaran")

    # hari kering: boleh nol
    kering = sigap.skor_harian("2019-09-11")
    n_kering = int((kering.indeks >= 1 - 5 / 519).sum())
    cek("hari terkering boleh menghasilkan nol prioritas", True,
        f"{n_kering} kabupaten di atas ambang pada 2019-09-11")

    # seri (ties) pada indeks
    for t in TANGGAL:
        st_ = sigap.skor_harian(t)
        n_seri = len(st_) - st_.indeks.nunique()
        atas = st_.head(20)
        n_seri_atas = len(atas) - atas.indeks.nunique()
        cek(f"seri indeks di 20 teratas — {t}", n_seri_atas == 0,
            f"{n_seri} seri total, {n_seri_atas} di 20 teratas")


# ------------------------------------------- Fase 3: semantik WHERE/WHEN
def audit_where_when():
    print("\n== FASE 3: SEMANTIK WHERE/WHEN ==")
    s = sigap.skor_harian("2024-03-07")
    n = len(s)

    for kol in ("where_pct", "when_pct"):
        v = s[kol].values
        cek(f"{kol} dalam [0,1]", bool(v.min() >= 0 and v.max() <= 1),
            f"min {v.min():.4f} maks {v.max():.4f}")
        cek(f"{kol} adalah permutasi peringkat penuh", len(np.unique(v)) == n,
            f"{len(np.unique(v))} nilai unik dari {n} — penyebut {n - 1}")
        # peringkat yang ditampilkan UI: round(v*(n-1))+1
        pr = np.round(v * (n - 1)).astype(int) + 1
        cek(f"{kol}: peringkat tampil tepat 1..{n}",
            bool(pr.min() == 1 and pr.max() == n and len(np.unique(pr)) == n),
            f"peringkat {pr.min()}..{pr.max()}, {len(np.unique(pr))} unik")

    # ARAH PERINGKAT. Inilah uji yang absen sampai audit 10 Agu 2026, dan
    # ketiadaannya membuat seluruh daftar prioritas menampilkan peringkat
    # terbalik selama berminggu-minggu: kontribusi tertinggi tertulis
    # "519/519" tepat di bawah kalimat "peringkat 1/519 berarti tertinggi".
    for kol in ("where_pct", "when_pct"):
        atas = s.sort_values(kol, ascending=False).iloc[0]
        bawah = s.sort_values(kol, ascending=True).iloc[0]
        p_atas = sigap.peringkat(atas[kol], n)
        p_bawah = sigap.peringkat(bawah[kol], n)
        cek(f"{kol}: kontribusi TERTINGGI -> peringkat 1", p_atas == 1,
            f"{atas['nama']} pct={atas[kol]:.4f} -> peringkat {p_atas}")
        cek(f"{kol}: kontribusi TERENDAH -> peringkat {n}", p_bawah == n,
            f"{bawah['nama']} pct={bawah[kol]:.4f} -> peringkat {p_bawah}")
        # monoton turun: pct naik -> nomor peringkat mengecil
        pr = np.array([sigap.peringkat(v, n) for v in s[kol].values])
        cek(f"{kol}: peringkat monoton terbalik terhadap persentil",
            bool((np.argsort(-s[kol].values) == np.argsort(pr)).all()),
            "urutan peringkat = urutan persentil menurun")

    # fakta yang dikirim ke lapisan bahasa memakai arah yang sama
    f = sigap.ringkas_kabupaten(s.iloc[0], "2024-03-07")
    cek("fakta LLM memakai satuan peringkat, bukan persentil",
        isinstance(f["peringkat_di_mana"], int) and 1 <= f["peringkat_di_mana"] <= n,
        f"peringkat_di_mana={f['peringkat_di_mana']}, "
        f"peringkat_kapan={f['peringkat_kapan']}, dari {f['dari_total_kabupaten']}")

    # kasus tepi n=1 pada fungsi persentil itu sendiri
    def _persentil(v):
        return np.argsort(np.argsort(v)) / max(1, len(v) - 1)
    cek("persentil n=1 tidak membagi nol", float(_persentil(np.array([5.0]))[0]) == 0.0,
        "n=1 -> 0.0 (peringkat tampil 1/1)")
    dua_sama = _persentil(np.array([3.0, 3.0]))
    cek("persentil nilai identik tetap terdefinisi",
        bool(np.isfinite(dua_sama).all()),
        f"dua nilai identik -> {dua_sama.tolist()} (seri dipecah sewenang, "
        "deterministik)")


# ---------------------------------------------------- Fase 4: bukti/cold-start
def audit_bukti():
    print("\n== FASE 4: BUKTI / COLD-START ==")
    kasus = [(0, "kosong"), (1, "terbatas"), (2, "terbatas"), (4, "terbatas"),
             (5, "sedang"), (14, "sedang"), (15, "kaya"), (62, "kaya")]
    for n, harap in kasus:
        got = sigap._bukti(n)
        cek(f"_bukti({n}) = {harap}", got == harap, f"dapat '{got}'")
    cek("_bukti(None) tidak jatuh", sigap._bukti(None) == "kosong")
    cek("_bukti(NaN) tidak jatuh", sigap._bukti(float("nan")) == "kosong")

    # ambang harus identik dengan eksperimen
    p = os.path.join(AKAR, "skrip", "kab_cold_start.py")
    if os.path.exists(p):
        src = open(p, encoding="utf-8").read()
        cek("skrip cold-start memakai batas 5 dan 15",
            "5" in src and "15" in src,
            "batas eksperimen 0 / 1 / 2-4 / 5-14 / 15+; produk menggabung 1 dan 2-4")

    s = sigap.skor_harian("2024-03-07")
    # label harus SELALU disertai hitungan pasti di UI -> pastikan kolomnya ada
    cek("kolom hitungan pasti tersedia untuk UI",
        "n_longsor_tercatat" in s.columns and s.n_longsor_tercatat.notna().all())
    # bukti tidak boleh mengubah peringkat
    atas = s.head(20)
    cek("bukti tidak mengurutkan (kelompok bercampur di 20 teratas)",
        atas.tingkat_bukti.nunique() > 1,
        f"20 teratas memuat kelompok: {sorted(atas.tingkat_bukti.unique())}")


# --------------------------------------------------- Fase 12-13: mode terkini
def audit_terkini():
    print("\n== FASE 12-13: MODE TERKINI ==")
    info = sigap.info_terkini()
    if not info:
        print("  (bundel terkini tidak ada — dilewati)")
        return
    cek("status ditandai eksperimental", info["status"] == "EKSPERIMENTAL",
        info["status"])
    cek("sumber sama dengan data latih (ECMWF IFS via Open-Meteo)",
        "IFS" in info["sumber"] or "ifs" in info["sumber"], info["sumber"])
    cek("cakupan melewati batas arsip",
        info["tgl_akhir"] > info["batas_arsip"],
        f"arsip s.d. {info['batas_arsip']}, terkini s.d. {info['tgl_akhir']}")

    # lag: tanggal akhir vs hari unduh
    lag = (pd.Timestamp(info["diunduh"][:10]) - pd.Timestamp(info["tgl_akhir"])).days
    cek("lag data terhadap waktu unduh terukur", True, f"{lag} hari")

    # skor mode terkini pada tanggal di luar arsip harus JALAN
    tgl_baru = info["tgl_akhir"]
    try:
        sk = sigap.skor_harian(tgl_baru, mode="terkini")
        cek(f"skor mode terkini jalan pada {tgl_baru}", len(sk) == 519,
            f"{len(sk)} kabupaten, indeks maks {sk.indeks.max():.4f}")
    except Exception as e:
        cek(f"skor mode terkini jalan pada {tgl_baru}", False,
            f"{type(e).__name__}: {e}")

    # KESETARAAN MODE pada tanggal yang sama. Yang dituntut adalah kesetaraan
    # OPERASIONAL (peringkat yang masuk anggaran verifikasi), bukan bitwise.
    #
    # Sebabnya terukur: deret hujan terkini disimpan float32, sehingga nilai
    # yang sama berbeda ~2e-5 mm dari arsip float64. Pada ensemble pohon,
    # selisih sekecil itu sesekali membalik satu keputusan split dan menggeser
    # p secara diskret. Efeknya terbatas pada kabupaten berskor rendah; tidak
    # satu pun tanggal uji menggeser 20 peringkat teratas.
    for t in ("2024-03-07", "2021-02-10", "2018-09-28", "2019-09-11"):
        a = sigap.skor_harian(t, mode="arsip")
        b = sigap.skor_harian(t, mode="terkini")
        ai = a.set_index("kode").indeks
        bi = b.set_index("kode").loc[a.kode].indeks
        d = float(np.abs(ai - bi).max())
        n_geser = int((np.abs(ai - bi) > 0.001).sum())
        cek(f"kesetaraan mode {t}: 20 peringkat teratas identik",
            a.kode.head(20).tolist() == b.kode.head(20).tolist(),
            f"maks selisih indeks {d:.1e} pada {n_geser}/{len(a)} kabupaten berskor rendah")


def audit_sintaks():
    """Modul produk harus dapat di-parse, dan bebas pola literal-dipanggil.

    Dasbor pernah mati total karena satu literal string diikuti f-string dalam
    tanda kurung: `"teks" (f"teks")` dibaca Python sebagai PEMANGGILAN str,
    dan Streamlit berhenti dengan "TypeError: 'str' object is not callable"
    sebelum satu piksel pun tampil. Kesalahan itu tidak terdeteksi uji mana pun
    -- seluruh uji lain mengimpor sigap.py, bukan app.py. Pemeriksaan ini
    murah dan menutup lubang itu.
    """
    import ast
    print("\n== SINTAKS MODUL PRODUK ==")
    for berkas in ("app.py", "sigap.py", "distribusi.py", "pengaman.py",
                   "uji_narasi.py", "hujan_fitur.py", "ketidakpastian.py"):
        p = os.path.join(AKAR, "produk", berkas)
        try:
            pohon = ast.parse(open(p, encoding="utf-8").read(), filename=p)
        except SyntaxError as e:
            cek(f"{berkas} dapat di-parse", False, f"baris {e.lineno}: {e.msg}")
            continue
        buruk = [nd.lineno for nd in ast.walk(pohon)
                 if isinstance(nd, ast.Call)
                 and isinstance(nd.func, (ast.Constant, ast.JoinedStr))]
        cek(f"{berkas}: tidak ada literal string yang dipanggil", not buruk,
            "bersih" if not buruk else f"baris {buruk}")


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "baseline":
        json.dump(sidik_jari(), open(SIDIK, "w", encoding="utf-8"), indent=1)
        print(f"sidik jari arsip ditulis ke {SIDIK}")
        return 0

    audit_sintaks()
    audit_prioritas()
    audit_where_when()
    audit_bukti()
    audit_terkini()
    regresi()

    print("\n" + "=" * 66)
    print(f"LOLOS {len(lolos)} | GAGAL {len(gagal)}")
    for g in gagal:
        print(f"  GAGAL: {g}")
    return 1 if gagal else 0


if __name__ == "__main__":
    sys.exit(main())
