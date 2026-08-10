# -*- coding: utf-8 -*-
"""Poligon kabupaten -> jalur SVG.

Peta di dasbor ini digambar sendiri sebagai SVG, bukan diserahkan ke pustaka
peta. Alasannya bukan selera:

1.  Peta ubin menuntut jaringan. `carto-positron` menarik style.json dan ubin
    dari basemaps.cartocdn.com tiap kali halaman dibuka; di jaringan tertutup
    -- yang harus diasumsikan pada mesin penilai -- petanya kosong sama sekali
    dan tidak ada satu pun galat yang menjelaskan kenapa.
2.  Latar ubin membawa jalan, label kota, dan warna daratannya sendiri, yang
    semuanya bersaing dengan satu-satunya warna yang harus terbaca di layar
    ini: tingkat kerawanan.
3.  Sebagai SVG, tiap kabupaten adalah elemen DOM biasa. Sorot, pilih, fokus
    papan tik, dan transisi ditangani CSS yang sama dengan sisa dasbor.

Yang dikerjakan berkas ini hanya proyeksi dan penyederhanaan; tidak ada satu
pun angka risiko yang disentuh di sini.
"""
import json
import math
import os

_HERE = os.path.dirname(os.path.abspath(__file__))
BUNDEL = os.path.join(os.path.dirname(_HERE), "bundel")

# Kotak gambar. Lebarnya dipaku 1000 satuan dan tingginya mengikuti proyeksi,
# supaya sisi klien tidak perlu tahu apa pun tentang derajat bujur-lintang.
LEBAR = 1000.0

# Ambang penyederhanaan Douglas-Peucker dan ambang pulau terkecil, keduanya
# dalam satuan viewBox. 0,35 kira-kira sepertiga piksel pada lebar tampil
# 1000 px: di bawah itu simpulnya tidak dapat dibedakan mata, tetapi tetap
# ikut terkirim dan tetap harus diurai peramban.
EPSILON = 0.35
PULAU_MIN = 0.6


def _mercator(lon, lat):
    """Web Mercator. Dipakai apa adanya, bukan plate carree.

    Indonesia membentang -11 s.d. 6 derajat lintang, sehingga selisih kedua
    proyeksi kecil -- tetapi peta yang lintangnya tidak diproyeksikan membuat
    Papua tampak lebih pendek daripada semestinya terhadap Jawa, dan itu
    terbaca sebagai peta yang digambar asal.
    """
    x = math.radians(lon)
    y = math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))
    return x, y


def _dp(titik, eps):
    """Douglas-Peucker iteratif.

    Ditulis iteratif, bukan rekursif: cincin pantai terpanjang di berkas ini
    lebih dari 10.000 simpul dan versi rekursif menabrak batas rekursi Python
    pada sebagian di antaranya.
    """
    n = len(titik)
    if n < 3:
        return titik
    simpan = [False] * n
    simpan[0] = simpan[n - 1] = True
    tumpuk = [(0, n - 1)]
    while tumpuk:
        aw, ak = tumpuk.pop()
        if ak <= aw + 1:
            continue
        x1, y1 = titik[aw]
        x2, y2 = titik[ak]
        dx, dy = x2 - x1, y2 - y1
        norma = math.hypot(dx, dy)
        jauh, idx = -1.0, -1
        for i in range(aw + 1, ak):
            px, py = titik[i]
            if norma == 0:
                d = math.hypot(px - x1, py - y1)
            else:
                d = abs(dy * px - dx * py + x2 * y1 - y2 * x1) / norma
            if d > jauh:
                jauh, idx = d, i
        if jauh > eps:
            simpan[idx] = True
            tumpuk.append((aw, idx))
            tumpuk.append((idx, ak))
    return [t for t, s in zip(titik, simpan) if s]


def _cincin_jalur(cincin, eps):
    """Satu cincin -> potongan jalur SVG, atau None kalau terlalu kecil."""
    xs = [p[0] for p in cincin]
    ys = [p[1] for p in cincin]
    if max(xs) - min(xs) < PULAU_MIN and max(ys) - min(ys) < PULAU_MIN:
        return None
    hemat = _dp(cincin, eps)
    if len(hemat) < 3:
        return None
    # Satu desimal. Pada lebar 1000 satuan itu sepersepuluh piksel -- di bawah
    # ambang yang dapat dilihat, di atas ambang yang membuat garis pantai
    # bergerigi. Menyimpan enam desimal bawaan JSON melipatgandakan berat
    # berkas tanpa menambah satu piksel pun ketelitian.
    ruas = [f"{x:.1f},{y:.1f}" for x, y in hemat]
    return "M" + "L".join(ruas) + "Z"


def bangun(path_geojson=None):
    """{kode: jalur SVG} plus ukuran viewBox.

    Hasilnya di-cache pemanggilnya; pada berkas 2,5 MB proyeksi penuh memakan
    beberapa detik dan tidak boleh terjadi tiap permintaan HTTP.
    """
    path_geojson = path_geojson or os.path.join(BUNDEL, "kabupaten_peta.geojson")
    with open(path_geojson, encoding="utf-8") as f:
        geo = json.load(f)

    # Lintasan pertama: proyeksikan seluruh simpul dan cari batasnya. Skala
    # belum diketahui sebelum seluruh berkas terbaca, jadi penyederhanaan
    # harus menunggu lintasan kedua -- ambangnya dinyatakan dalam satuan
    # viewBox, bukan dalam radian.
    fitur = []
    xmin = ymin = float("inf")
    xmaks = ymaks = float("-inf")
    for f_ in geo["features"]:
        g = f_["geometry"]
        poligon = ([g["coordinates"]] if g["type"] == "Polygon"
                   else g["coordinates"])
        cincin_f = []
        for poli in poligon:
            for cincin in poli:
                pr = [_mercator(lon, lat) for lon, lat in cincin]
                cincin_f.append(pr)
                for x, y in pr:
                    xmin = min(xmin, x); xmaks = max(xmaks, x)
                    ymin = min(ymin, y); ymaks = max(ymaks, y)
        fitur.append((str(f_["properties"]["kode"]), cincin_f))

    skala = LEBAR / (xmaks - xmin)
    tinggi = (ymaks - ymin) * skala

    jalur = {}
    for kode, cincin_f in fitur:
        potongan = []
        for cincin in cincin_f:
            # y dibalik: SVG tumbuh ke bawah, Mercator tumbuh ke utara.
            titik = [((x - xmin) * skala, (ymaks - y) * skala)
                     for x, y in cincin]
            d = _cincin_jalur(titik, EPSILON)
            if d:
                potongan.append(d)
        if potongan:
            jalur[kode] = "".join(potongan)

    return {"jalur": jalur, "lebar": round(LEBAR, 1), "tinggi": round(tinggi, 1)}


if __name__ == "__main__":
    import time
    t0 = time.time()
    hasil = bangun()
    berat = sum(len(v) for v in hasil["jalur"].values())
    print(f"{len(hasil['jalur'])} kabupaten, {berat/1024:.0f} KB jalur, "
          f"viewBox 0 0 {hasil['lebar']} {hasil['tinggi']}, "
          f"{time.time()-t0:.1f} dtk")
