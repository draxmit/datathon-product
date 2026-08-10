# Dasbor SIGAP-Longsor — antarmuka mandiri

Antarmuka piket BPBD tanpa Streamlit. Seluruh tampilan ditulis sendiri:
HTML, CSS, dan SVG, termasuk petanya.

```bash
python produk/dasbor/server.py
# buka http://127.0.0.1:8530   (ganti port lewat PORT=8600)
```

---

## Kenapa ada dua antarmuka

| | `produk/app.py` | `produk/dasbor/` |
|---|---|---|
| Kerangka | Streamlit | Starlette + HTML/CSS/JS |
| Status | **Tervalidasi**, dipakai demo makalah | Antarmuka kerja |
| Kendali tampilan | Terbatas pada apa yang Streamlit gambar | Penuh |
| Geser slider anggaran | Seluruh skrip dijalankan ulang | Tanpa perjalanan ke server |
| Peta | Plotly + ubin carto (butuh jaringan) | SVG digambar sendiri (luring) |

Keduanya memanggil `sigap.py` dan `distribusi.py` yang sama. **Tidak ada satu
pun angka risiko yang dihitung di lapisan tampilan mana pun**, sehingga angka
di kedua layar tidak dapat berbeda.

`produk/app.py` sengaja dipertahankan dan tetap berjalan. Dasbor ini tidak
menggantikannya sampai ada keputusan untuk itu.

---

## Isi

```
server.py            Starlette: 1 halaman + 3 endpoint JSON
peta.py              GeoJSON 519 kabupaten -> jalur SVG (Mercator + Douglas-Peucker)
templat/index.html   Struktur halaman; bagian Keandalan dirender dari metrik.json
statik/gaya.css      Sistem token: warna, tipografi, jarak, kedalaman, gerak
statik/dasbor.js     Logika klien: peta, daftar prioritas, grafik, muatan distribusi
                     (huruf dibaca dari produk/aset/, satu salinan untuk kedua antarmuka)
```

### Endpoint

| Rute | Isi |
|---|---|
| `GET /` | Halaman, dengan data hari pertama sudah tertanam |
| `GET /api/hari?tgl=&mode=` | Skor 519 kabupaten untuk satu tanggal |
| `GET /api/kabupaten/{kode}?tgl=&mode=` | Taklimat deterministik + hujan 60 hari |
| `GET /api/distribusi?tgl=&mode=&budget=` | Muatan SMS/WhatsApp/webhook (simulasi) |

---

## Keputusan yang perlu diketahui sebelum mengubahnya

**Anggaran verifikasi dihitung di sisi klien.** `hitung()` di `dasbor.js`
menyalin rumus ambang dari `app.py` (`1 - budget/n`). Ini disengaja: menggeser
slider harus mengubah daftar pada frame berikutnya, bukan setelah seluruh
halaman dirender ulang. Konsekuensinya rumus itu ada di dua tempat — kalau yang
di Python berubah, yang di JS harus ikut. Hal yang sama berlaku untuk
`peringkat()` dan `mutu()`; ketiganya diberi tanda di tempatnya.

**Peta tidak memakai ubin.** `peta.py` memproyeksikan poligon ke jalur SVG
(241 KB untuk 519 kabupaten) sekali per proses. Tidak ada permintaan jaringan
ke luar, sehingga peta tetap tampil di jaringan tertutup — kondisi yang harus
diasumsikan pada mesin penilai. Ambang penyederhanaan ada di `EPSILON` dan
`PULAU_MIN`.

**Huruf disematkan lokal.** Inter dimuat dari `statik/`, bukan dari
fonts.googleapis.com. Satu-satunya alasan memilih Inter adalah tampil sama di
tiap mesin; menggantungkannya pada jaringan membatalkan alasan itu.

**Merah dan oranye hanya berarti tingkat kerawanan.** Warna antarmuka biru.
Kalau warna peringatan juga dipakai untuk tombol dan grafik performa, mata
berhenti membedakan mana yang berarti bahaya.

**Tidak ada yang bergerak sendiri.** Gerak hanya sebagai umpan balik atas
tindakan pengguna, dan terjadi saat ditekan — bukan saat dilepas.
`prefers-reduced-motion` dan `prefers-contrast` keduanya dihormati.

---

## Yang belum ada

- Geser dan cubit pada peta (saat ini peta tidak dapat diperbesar).
- Tombol kirim tetap **menolak mengirim**, sama seperti di `app.py`. Itu bukan
  pekerjaan yang belum selesai, melainkan perilaku yang dirancang.
- Lapisan bahasa (`pakai_llm`) belum disambungkan ke antarmuka ini; taklimat
  selalu deterministik. Jalur LLM tetap tersedia di `app.py`.
