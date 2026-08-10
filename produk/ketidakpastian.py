# -*- coding: utf-8 -*-
"""Interval ketidakpastian per kabupaten, lewat ensemble bootstrap.

Makalah dan Gambar 1 menjanjikan "indeks + interval ketidakpastian", dan
Bagian 4.5 menjanjikan kabupaten berdata tipis ditandai low-confidence. Sampai
audit ini mesin inferensi hanya mengeluarkan satu angka. Dua ukuran yang lebih
murah dicoba lebih dulu dan keduanya gagal; keduanya dicatat di sini karena
masing-masing terlihat sah di dasbor dan tidak akan memicu kecurigaan.

PERCOBAAN 1 -- sebaran probabilitas antar-pohon RandomForest. Tidak berguna:
dengan `min_samples_leaf=3` daun tiap pohon nyaris murni, sehingga tiap pohon
memilih 0 atau 1. Persentil 10-90 dari sebaran biner hanya menghasilkan 0,000
atau 1,000 -- pada hari kering lebarnya nol, di zona alarm lebarnya satu. Itu
pembulatan, bukan ketidakpastian.

PERCOBAAN 2 -- dukungan daun (berapa contoh latih menyokong tiap prediksi).
Lebih buruk daripada tidak berguna: ia berkorelasi TERBALIK dengan risiko.
Positif langka, jadi daun yang memuat positif selalu kecil; kabupaten dengan
riwayat longsor terbanyak justru ditandai "kepercayaan rendah". Ukuran itu
akan berkata "jangan percaya" tepat pada saat sistem berbunyi.

YANG DIPAKAI: ensemble bootstrap. K model dilatih pada resampel data latih
yang berbeda-beda, dan sebaran prediksinya menjadi interval. Ini mengukur
ketidakpastian yang memang relevan -- seberapa besar kesimpulan berubah bila
kejadian yang kebetulan tercatat berbeda -- dan ia melebar secara alami di
wilayah yang datanya tipis, tanpa memerlukan ambang buatan.

YANG TETAP TIDAK DIUKUR, dan harus dinyatakan supaya tidak disalahbaca:
interval ini tidak memuat galat arsip hujan (~11 km, melewatkan sel konvektif
lokal), tidak memuat bias pelaporan inventaris, dan tidak memuat kesalahan
spesifikasi model. Ia menjawab "seberapa goyah kesimpulan terhadap data latih
yang kebetulan ada", bukan "seberapa mungkin longsor benar-benar terjadi".
"""
import numpy as np
from sklearn.ensemble import RandomForestClassifier

K = 12                    # jumlah model bootstrap
N_POHON = 150             # per model; ditekan agar bundel tetap wajar
Q_BAWAH, Q_ATAS = 10, 90


def latih_bootstrap(X, y, seed=42):
    """K model pada resampel data latih. Resampling dilakukan atas BARIS.

    Stratifikasi dipertahankan supaya tiap resampel memuat jumlah positif yang
    sebanding: tanpa itu sebagian model bootstrap nyaris tidak melihat positif
    sama sekali, dan intervalnya melebar karena alasan yang salah.
    """
    rng = np.random.RandomState(seed)
    Xv = np.asarray(X, dtype=np.float32)
    yv = np.asarray(y)
    i_pos = np.where(yv == 1)[0]
    i_neg = np.where(yv == 0)[0]
    model = []
    for k in range(K):
        pilih = np.concatenate([rng.choice(i_pos, len(i_pos), replace=True),
                                rng.choice(i_neg, len(i_neg), replace=True)])
        m = RandomForestClassifier(
            n_estimators=N_POHON, min_samples_leaf=3,
            class_weight="balanced_subsample", random_state=seed + k,
            n_jobs=-1).fit(Xv[pilih], yv[pilih])
        model.append(m)
    return model


def sebaran(model, X):
    """Matriks (n_sampel x K) prediksi tiap model bootstrap."""
    Xv = np.asarray(X, dtype=np.float32)
    return np.column_stack([m.predict_proba(Xv)[:, 1] for m in model])


def interval(model, X):
    """-> (bawah, atas, lebar) pada skala probabilitas mentah."""
    p = sebaran(model, X)
    bawah = np.percentile(p, Q_BAWAH, axis=1)
    atas = np.percentile(p, Q_ATAS, axis=1)
    return bawah, atas, atas - bawah


# Lebar interval TIDAK dapat dibandingkan langsung antar kabupaten, dan ini
# perangkap ketiga yang kami masuki. Pada skala probabilitas, lebar selalu
# mengecil di dekat p=0: kabupaten kering diprediksi ~0 oleh semua model
# bootstrap, jadi lebarnya nyaris nol. Ambang mutlak karena itu menandai
# justru kabupaten berskor tinggi sebagai "tidak pasti" -- yang mengukur
# bentuk p(1-p), bukan kelangkaan data. Versi kedua skrip ini menghasilkan
# korelasi +0,22 antara lebar dan jumlah riwayat longsor, arah yang persis
# terbalik dari yang dijanjikan Bagian 4.5.
#
# Perbaikannya: bandingkan lebar terhadap lebar KHAS pada tingkat skor yang
# sama. Pertanyaannya menjadi "apakah prediksi ini luar biasa goyah untuk
# skor sebesar ini", yang memang pertanyaan yang ingin dijawab.
N_BIN = 20


def profil_lebar(p_referensi, lebar_referensi, fraksi=0.20):
    """-> (tepi_bin, ambang_per_bin) dari distribusi referensi."""
    tepi = np.quantile(p_referensi, np.linspace(0, 1, N_BIN + 1))
    tepi = np.unique(tepi)
    idx = np.clip(np.searchsorted(tepi, p_referensi, side="right") - 1,
                  0, len(tepi) - 2)
    ambang = np.array([
        np.quantile(lebar_referensi[idx == b], 1 - fraksi)
        if (idx == b).any() else np.inf
        for b in range(len(tepi) - 1)])
    return tepi, ambang


def label_kepercayaan(p, lebar, tepi, ambang):
    """'rendah' bila lebarnya melebihi lebar khas pada tingkat skor yang sama."""
    idx = np.clip(np.searchsorted(np.asarray(tepi), p, side="right") - 1,
                  0, len(ambang) - 1)
    return np.where(lebar >= np.asarray(ambang)[idx], "rendah", "wajar")
