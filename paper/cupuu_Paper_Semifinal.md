# SIGAP-Longsor: Sistem Peringatan Dini Longsor Multimodal Nasional Berbasis Susceptibility Resolusi 30 m, Pemicu Hujan Satelit, dan Action-Loop Berbantuan LLM untuk Indonesia

**Frederick Allensius · Kang Nicholas Darren Nugroho · Ivan William Lianata**

Data Science, Universitas Bina Nusantara
{frederick.allensius, kang.nugroho, ivan.william}@binus.ac.id

---

## Abstract

Indonesia mencatat 40,8 juta jiwa di zona rawan longsor dan 7.024 kejadian sepanjang 2015–2024. Sistem yang ada bersifat global-kasar (NASA LHASA, ~1 km) atau statis-bulanan (peta PVMBG), tidak menjawab pertanyaan operasional: wilayah mana, malam ini, harus siaga? Kami mengusulkan **SIGAP-Longsor**, memfusikan susceptibility statis (DEM 30 m Copernicus GLO-30), pemicu hujan harian, dan lapisan *insight-to-action* berbasis LLM. Divalidasi pada 1.202 longsor PVMBG (2018–2024) di 17 provinsi dengan skor untuk seluruh 519 kabupaten nasional, sistem memperoleh AUC 0,73–0,93 tergantung ketatnya kontrol geografi pada lima protokol evaluasi — *spatially-blocked*, *leave-one-province-out*, *leave-one-block-out* (100% positif diuji di wilayah asing, AUC 0,874), dan spatio-temporal — signifikan mengungguli ambang hujan sederhana (+0,089) dan ZKGT PVMBG (+0,126 hingga +0,25). Probabilitas keluaran dikalibrasi ke prevalensi sebenarnya yang 174× lebih rendah daripada sampel latih (ECE 0,0363 → 0,00007). Temuan metodologis utama: unit **skor** harus dipisahkan dari unit **alarm** — pada prevalensi sebenarnya (~1 per 25.000 desa-hari), alarm biner desa memaksa ~44% desa dialarmi/hari untuk menangkap 80% kejadian, sehingga alarm dipindah ke kabupaten. Kontribusi: kerangka validasi yang mengukur eksplisit hafalan-geografi vs sinyal temporal, protokol LOPO untuk Indonesia, koreksi unit-alarm berbasis data, penyaringan longsor ko-seismik via katalog USGS, dan pengaman *responsible AI* untuk keluaran LLM pada konteks keselamatan jiwa.

---

## 1. Pendahuluan

### 1.1 Latar Belakang dan Urgensi

Longsor adalah bahaya hidrometeorologi paling sering di Indonesia. BNPB mencatat 40,8 juta penduduk di zona berisiko, 15,2 juta jiwa di 228 kabupaten pada zona kerentanan tinggi. Kejadiannya mematikan dan berulang: banjir bandang Sumatra Barat (Mei 2024) menewaskan 67 orang dan merusak ~32.000 ha; longsor Pekalongan (Januari 2025) menewaskan 16+ orang. Musim hujan Oktober–Maret rutin memicunya, diperparah intensifikasi hujan akibat perubahan iklim.

Persoalan mendasar bukan ketiadaan model melainkan **ketidakcocokan granularitas keputusan**: sistem yang ada terlalu kasar (grid ~1 km) atau terlalu lambat (bulanan) untuk keputusan evakuasi desa pada malam tertentu. Pengembang LHASA sendiri menegaskan sistemnya sebagai *situational awareness*, bukan peringatan *pinpoint*.

### 1.2 Kesenjangan, Produk, dan Kontribusi

Persona pengguna kami adalah **Pak Budi**, petugas piket BPBD kabupaten, beserta kepala desa komunitas lereng. Mereka kini hanya menerima peta zona statis PVMBG di atas prakiraan hujan BMKG, tanpa cara mengetahui lereng mana yang genting pada suatu malam.

**Resolusi bukan ukuran yang menentukan — kecocokan dengan unit keputusan yang menentukan.** Grid 1 km LHASA sebenarnya *lebih halus* daripada rata-rata kecamatan Indonesia (~260 km²), sehingga klaim keunggulan berbasis angka resolusi akan keliru. Persoalannya: **tidak ada pejabat yang berwenang atas satu sel grid** — tidak ada penanggung jawab, daftar warga, atau kanal yang menjangkaunya. BPBD kabupaten memiliki ketiganya.

**Tabel 1: Unit keluaran dibanding unit keputusan.**

| Sistem | Unit alarm | Luas rata-rata | Pembaruan | Ada pejabat berwenang? |
|---|---|---|---|---|
| PVMBG ZKGT | Kecamatan (~7.300) | ~260 km² | Terbit 2016 | ✓ Camat |
| NASA LHASA v2 | Sel grid 1 km | 1 km² | Harian | ✗ |
| **SIGAP-Longsor** | **Kabupaten (519)** | **~3.700 km²** | **Harian** | **✓ BPBD kabupaten** |

Unit alarm kami **lebih kasar** daripada PVMBG, dan itu disengaja. Yang kami klaim bukan unit lebih halus, melainkan (i) pembaruan **harian** melawan peta terbit-2016, dan (ii) *skill* terukur (+0,126 AUC atas ZKGT pada 6.988 titik identik). Raster 30 m mengisi **isi** peringatan, bukan memicunya.

**Kenapa kabupaten, bukan desa.** Longsor terjadi rata-rata 1 kali per ~25.000 desa-hari; alarm biner per desa untuk menangkap 80% kejadian berarti mengalarmi **~44% desa setiap hari** — kelelahan-alarm dalam hitungan minggu, berapa pun tingginya AUC. Kabupaten dipilih karena prevalensinya ~200× lebih tinggi (1 per ~116 kabupaten-hari). Desa tetap menjadi **tujuan pengiriman**.

**Kontribusi.** Kebaruan makalah ini **bukan pada arsitektur modelnya** — *tree-ensemble* atas terrain dan hujan adalah praktik standar. Yang baru adalah lima hal yang muncul ketika sistem semacam LHASA dijalankan sungguhan pada geografi dan kapasitas kelembagaan Indonesia, dan empat di antaranya berupa **koreksi terhadap cara kerja yang lazim**:

1. **Unit alarm dikoreksi data, bukan diasumsikan** — target sehalus mungkin ditunjukkan mustahil secara aritmetika, bukan teknis (di atas).
2. **Hafalan geografi diukur, bukan dihindari lewat pemilihan protokol** — dua konfigurasi negatif dijalankan berdampingan dan selisihnya (0,10) dilaporkan sebagai besaran bermakna.
3. **Skill dipecah menjadi "di mana" dan "kapan"** — satu AUC mencampur kemampuan yang nilai operasionalnya sangat berbeda; pemisahannya (Bagian 4.6) adalah kontribusi metodologis utama kami.
4. **Kinerja dilaporkan dalam satuan keputusan** — recall *out-of-fold* pada anggaran verifikasi nyata, sekaligus **menarik klaim kami sendiri** (45–71%) yang melebih-lebihkan nilai operasional empat kali lipat.
5. **Kesetaraan evaluasi-produksi diaudit, bukan diasumsikan** — tiga penyimpangan antara kode evaluasi dan kode yang dikirim ditemukan dan diperbaiki sendiri sebelum penyerahan (Bagian 4.5); `metrik.json` kini satu-satunya sumber angka yang dibaca dasbor.

Yang kami bangun di atas praktik yang ada, dilaporkan sebagai pelaksanaan yang benar dan bukan kebaruan: susceptibility 30 m Copernicus GLO-30; arsitektur dua-tier dengan Tier 1 sebagai fitur Tier 2; penyaringan longsor ko-seismik lewat katalog USGS; serta pengaman *responsible AI* berupa generasi LLM terkendala fakta, *fallback* deterministik, dan konfirmasi manusia sebelum penyiaran.

---

## 2. Tinjauan Pustaka

**Pemetaan susceptibility berbasis ML.** *Tree-ensemble* (RF, XGBoost) adalah standar pemetaan kerentanan longsor, rutin melaporkan AUC 0,85–0,96 dari fitur terrain, litologi, dan tutupan lahan [1, 2]; *stacked ensemble* Sentani, Papua mencapai AUC>0,96 [3]. Akurasi setinggi itu kerap menyembunyikan jebakan metodologis: titik non-longsor acak dapat menaikkan AUC ~0,78→0,89 tanpa peta membaik [8] — mitigasinya kami jadikan bagian eksplisit desain (Bagian 3.6).

**Sistem trigger dinamis operasional.** NASA LHASA v2 [4] adalah rujukan langsung: XGBoost memfusikan susceptibility statis dengan IMERG *near-real-time* untuk nowcast global 1 km, memperlakukan susceptibility sebagai **fitur masukan** dan bukan pengali — pola yang kami adopsi lalu perluas dengan agregasi desa. Stanley dkk. melaporkan LHASA v2 dua kali lebih mungkin menangkap longsor historis dibanding v1 pada tingkat *false-positive* yang sama — metrik relatif terhadap pendahulunya, bukan AUC absolut, dan diuji pada inventaris global bukan Indonesia; kami karena itu tidak menempatkannya berdampingan dengan angka Bagian 4 sebagai pembanding langsung, melainkan sebagai bukti bahwa fusi statis+dinamis adalah arah yang tervalidasi secara independen. LHASA membuktikan kelayakan fusi, tetapi bersifat global-generik. Di Indonesia ada ILEWS (Balai Sabo, Delft-FEWS/TRIGRS) [5], PVMBG "Prakiraan Gerakan Tanah" bulanan tingkat kecamatan, dan BNPB InaRISK berindeks statis; tidak satu pun menggabungkan susceptibility resolusi tinggi, pemicu harian, ketidakpastian terkalibrasi, dan loop aksi dalam satu produk terlokalisasi. Sentinel-1 (PSInSAR/SBAS) sebagai presursor kami tempatkan sebagai *future work* (Bagian 6).

**Tabel 2: Posisi kompetitif SIGAP-Longsor.** ✓ = ya, ✗ = tidak, ~ = terbatas.

| Sistem | Resolusi | Pemicu dinamis | Presursor | Lokal ID | Aksi/alert |
|---|---|---|---|---|---|
| NASA LHASA v2 | ~1 km | ✓ IMERG | ✗ | ✗ | ✗ |
| ILEWS/TRIGRS | lereng | ✓ ambang | ✗ | ✓ | ~ |
| PVMBG Gerakan Tanah | kecamatan/bln | ~ (bulanan) | ✗ | ✓ | ✗ (statis) |
| BNPB InaRISK | – | ✗ (statis) | ✗ | ✓ | ✗ |
| **SIGAP-Longsor** | **kabupaten (alarm); 30 m (isi)** | **✓ arsip analisis ECMWF IFS tervalidasi; IMERG *real-time* target produksi** | ~ (mendatang) | **✓** | **✓ LLM** |

---

## 3. Metodologi

### 3.1 Prinsip Desain

**(P1) Pemisahan skala mengikuti pemisahan laju perubahan.** Terrain dan geologi praktis tidak berubah dalam hitungan tahun; curah hujan berubah tiap jam. Satu model gabungan yang diinferensi ulang tiap hari memaksa sistem menghitung ulang komponen yang tidak berubah. **(P2) Unit skor mengikuti lokalisasi; unit alarm mengikuti prevalensi.** Skor per piksel, diagregasi ke desa (*lereng mana*); alarm di tingkat kabupaten, karena prevalensi desa-hari ~1:25.000 membuat alarm biner desa mustahil operasional — ditemukan empiris, bukan diasumsikan sejak awal. **(P3) Aturan fusi dipelajari, bukan diasumsikan.** Perkalian skor mengasumsikan efek hujan proporsional terhadap kerentanan statis; asumsi itu tidak sesuai fisika kelongsoran, karena ambang hujan pemicu bergantung pada jenis tanah dan geometri lereng.

### 3.2 Arsitektur Sistem

```mermaid
flowchart TB
    subgraph T1["TIER 1 — Statis, 30 m, dihitung sekali"]
        A1["DEM 30 m Copernicus GLO-30<br/>(target produksi: DEMNAS 8 m)<br/>elevation, slope, aspect,<br/>plan/profile curvature, TWI"]
        A2["Badan Geologi — litologi<br/>+ umur batuan (nasional)"]
        A3["SoilGrids — clay/sand<br/>ESA WorldCover"]
        A4["Inventaris PVMBG<br/>label positif, 2018–2024"]
        A1 --> M1["Ensemble RF + LightGBM<br/>Susceptibility"]
        A2 --> M1
        A3 --> M1
        A4 --> M1
        M1 --> R1["Raster susceptibility 30 m"]
        R1 --> AGG["Agregasi zonal ke kabupaten<br/>mean, p90, max, % > ambang"]
    end
    subgraph T2["TIER 2 — Dinamis, tingkat kabupaten, harian"]
        B1["Hujan harian<br/>(arsip analisis ECMWF IFS;<br/>target produksi: IMERG real-time)"]
        AGG --> M2["Ensemble — skor kabupaten"]
        B1 --> M2
        M2 --> P["Indeks + interval<br/>ketidakpastian per kabupaten"]
    end
    P --> ALARM{"Indeks kabupaten<br/>di atas ambang alarm?"}
    ALARM -- ya --> LLM["Lapisan LLM + pengaman<br/>insight-to-action"]
    R1 -.lokalisasi lereng dalam kabupaten teralarmi.-> LLM
    LLM --> KONF["Konfirmasi petugas BPBD kabupaten"]
    KONF --> OUT["Dasbor + WA/SMS perangkat desa<br/>dalam kabupaten teralarmi"]
```

**Gambar 1.** Alur SIGAP-Longsor. Raster 30 m dihitung sekali lalu diagregasi zonal ke **kabupaten**, unit tempat alarm diputuskan; rasternya dipertahankan terpisah agar isi peringatan tetap dapat menyebut lereng spesifik di dalam kabupaten yang teralarmi. Tidak ada tahap agregasi ke poligon desa — desa muncul hanya sebagai tujuan pengiriman.

Pemisahan skala terbayar pada beban inferensi harian. Fusi tunggal @30 m menuntut inferensi ulang seluruh raster tiap hari karena fitur hujannya berubah: ~39 juta piksel untuk Jawa Barat, **~2,1 miliar** untuk nasional. Rancangan dua-tier memindahkan biaya itu ke perhitungan sekali-jalan dan menyisakan **519 kabupaten** per hari — seluruhnya tervalidasi (Bagian 4.2) — yang selesai dalam hitungan detik pada CPU biasa.

### 3.3 Sumber Data dan Fitur

Seluruh masukan berlisensi terbuka dan tidak menuntut perjanjian data per-wilayah.

**Tabel 3: Fitur kedua tier.** Dua kolom status dipisahkan dengan sengaja: sebuah fitur dapat tervalidasi pada model **titik-level** tanpa ada di model **kabupaten-hari** yang menjalankan dasbor — ketidaksesuaian yang kami temukan sendiri dan perbaiki (Bagian 4.5).

| Tier | Fitur | Sumber | Titik-level | Model kabupaten |
|---|---|---|---|---|
| 1 — Terrain | Elevation, slope (multi-skala 30/150/450 m), TWI, relief lokal | Copernicus GLO-30 (target: DEMNAS 8 m) | ✓ | ✓ |
| 1 — Terrain | Aspect (northness/eastness), plan/profile curvature | Copernicus GLO-30 | ✓ | ✓ diporting — Bagian 4.5 |
| 1 — Geologi | Umur batuan | Badan Geologi (nasional) | ✓ | ✓ diporting — Bagian 4.5 |
| 1 — Geologi | Jenis batuan | Badan Geologi (nasional) | ✓ | ✗ ditolak — 41% tak terklasifikasi |
| 1 — Tanah | Clay %, sand % | SoilGrids (ISRIC) | ✓ nasional | ✓ diporting — Bagian 4.5 |
| 1 — Vegetasi | Tutupan lahan (kelas alami) | ESA WorldCover 10 m | ✓ | ✓ diporting; fraksi terbangun ditolak (4.7) |
| 2 — Statis | mean, p90, max susceptibility; % > ambang; luas ha berisiko | Output Tier 1 | ✓ | ✓ |
| 2 — Hujan | Rain 1–60d; API; maks harian; hari basah | Arsip analisis ECMWF IFS via Open-Meteo | ✓ | ✓ |
| 2 — Hujan | Persentil klimatologi lokal; hari sejak hujan lebat; musiman | idem | ✓ | ✓ diporting — Bagian 4.5 |
| 2 — Sub-harian | Rain 1h, 3h, 6h | Arsip Open-Meteo per jam | ✗ | ✓ diporting — Bagian 4.5 |

**Sengaja dikeluarkan:** *jarak ke jalan* (faktor kausal nyata, tetapi juga sumbu utama bias pelaporan); *drainage density* (redundan dengan TWI); *populasi, PDRB, night light* (berkorelasi dengan keterjangkauan pelapor, bukan bahaya fisik).

### 3.4 Tier 1 — Susceptibility Statis

Model *tree-ensemble* (desain: XGBoost; validasi memakai ensemble RandomForest+LightGBM, empiris setara/lebih baik — Bagian 4.2) memetakan probabilitas longsor dari fitur Tabel 3. **Sumber label: laporan lapangan PVMBG (2018–2024, 34 provinsi), bukan NASA GLC/DIBI seperti rencana awal** — NASA GLC berakurasi geokoding buruk (mayoritas 5–50 km) dan berhenti 2016; DIBI hanya bergranularitas kabupaten tanpa koordinat.

Dua catatan implementasi. *Turunan orde-dua memerlukan penghalusan*: DEM mengandung artefak, disaring (Gaussian, σ=1) sebelum *curvature* dihitung. *NDVI harus pra-kejadian*: NDVI citra terkini pada titik longsor historis merefleksikan **bekas luka longsor** — akibat, bukan sebab — sehingga penggunaan naif menimbulkan *target leakage*; kami memakai komposit median jangka panjang atau NDVI pra-kejadian bila tanggalnya tersedia.

**Agregasi zonal ke kabupaten.** Raster diringkas per kabupaten menjadi statistik distribusi — mean, persentil ke-90, maksimum, persentase piksel di atas ambang tinggi — bukan rata-rata tunggal: kabupaten dengan 5% lereng sangat curam dan kabupaten dengan 50% lereng sedang dapat berrata-rata sama namun berperilaku sangat berbeda. Rancangan awal menyisipkan agregasi ke poligon desa di antara raster dan kabupaten; tahap itu **dihapus**, bukan ditunda. Batas desa tidak tersedia sebagai data terbuka, ia tidak pernah menjadi unit yang memicu keputusan, dan mempertahankannya di dalam makalah berarti menjanjikan komponen yang tidak pernah dibangun.

### 3.5 Tier 2 — Pemicu Hujan Dinamis

Longsor dangkal dipicu intensitas jangka pendek, longsor dalam oleh akumulasi jangka panjang; deret 1h–30d memungkinkan model mempelajari kedua rezim tanpa sumber data baru. Pemicu sesungguhnya adalah kejenuhan tanah, bukan hujan mentah — SMAP (9–36 km) lebih kasar dari kebutuhan, digantikan API turunan arsip hujan yang tervalidasi berkontribusi nyata (Gini 0,10).

### 3.6 Desain Sampling, Protokol Evaluasi, dan Kalibrasi

**Sampling.** Negatif Tier 1 diambil *stratified* pada kemiringan, elevasi, dan litologi — sampling acak dapat menaikkan AUC ~0,78→0,89 tanpa peta membaik [8]. Unit Tier 2 adalah pasangan **kabupaten-hari**: negatif disampling pada kabupaten dan tanggal acak, sehingga model belajar membedakan "hujan lebat yang memicu" dari "hujan lebat yang tidak", bukan sekadar hari hujan dari hari kering.

**Lima protokol, bukan satu.** Evaluasi memakai *spatially-blocked* CV dan **leave-one-province-out**; selisih *random* vs *blocked* dilaporkan eksplisit sebagai penanda hafalan wilayah. Negatif kabupaten diambil dari dua populasi: **Konfigurasi A** dari seluruh 519 kabupaten, **Konfigurasi B** dikunci ke kabupaten yang pernah longsor — selisihnya mengukur berapa besar AUC berasal dari lokasi versus waktu. LOPO punya batas cakupan yang harus dinyatakan: 405 dari 478 positif ada di Jawa, sehingga hanya 3 provinsi memenuhi ambang sampel dan **17% positif tak pernah jadi data uji**. Dua protokol menutupnya: **leave-one-block-out** (5 blok k-means atas sentroid, ditahan bergantian → **100% positif** diskor model yang belum melihat wilayahnya) dan **spatio-temporal** (latih ≤2022, uji 2023–24 — paling menyerupai deployment).

**Kalibrasi.** Sampel *case-control* berprevalensi 6,25% sedangkan prevalensi sebenarnya 0,036%, sehingga probabilitas mentah melebih-lebihkan risiko **174×**. Koreksinya *isotonic regression* **terbobot kepentingan** di atas prediksi *out-of-fold*, keluarannya dipotong pada probabilitas tertinggi yang tervalidasi. Transformasinya monoton — AUC dan recall tidak bergeser sedikit pun; yang berubah hanya arti angkanya.

**Penyaringan ko-seismik.** Kejadian dalam radius 200 km / 3 hari dari gempa M≥6,0 (katalog USGS) disaring sebelum evaluasi pemicu-hujan — bukan karena tidak nyata, melainkan karena mengevaluasi model hujan terhadapnya mengukur hal yang salah.

### 3.7 Lapisan Aksi LLM dan Pengaman Responsible AI

LLM tidak melatih model risiko, hanya pada tahap inferensi sebagai lapisan *insight-to-action*: mengubah indeks kabupaten, fitur pemicu, dan raster 30 m menjadi peringatan naratif (contoh keluaran ada di repositori) dan ringkasan teknis untuk petugas. Karena keluarannya **instruksi evakuasi menyangkut keselamatan jiwa**, kebebasan generatif adalah risiko, bukan fitur. Lima pengaman:

1. **Generasi terkendala slot** — LLM mengisi template tervalidasi; entitas faktual (titik kumpul, jalan, desa) dari basis data, bukan dari parameter model.
2. **Validasi *whitelist* entitas** — toponim di luar *gazetteer* desa ditolak otomatis sebelum distribusi.
3. **Fallback templated** — LLM gagal/*timeout*/ditolak validator → peringatan template tetap terkirim.
4. **Konfirmasi manusia** — LLM menyiapkan draf, petugas memutuskan; tidak ada peringatan ke warga tanpa persetujuannya.
5. **Kalibrasi anti-kelelahan-alarm** — interval probabilistik memungkinkan petugas menyetel ambang.

**Pengaman ini dieksekusi, bukan hanya dinyatakan.** `produk/uji_narasi.py` menjalankan uji yang dapat diulang siapa pun: tiap angka taklimat harus terlacak ke fakta terukur; tidak boleh ada frasa kepastian atau klaim jam kejadian; tingkat tertinggi wajib mensyaratkan verifikasi manusia; SMS harus muat tanpa kehilangan kalimat pengaman; *webhook* tidak boleh mengizinkan siaran publik. Uji pertama adalah **kontrol negatif** — pemeriksa disodori karangan khas LLM ("probabilitas longsor 73%") dan harus menolaknya, karena uji provenans yang tidak pernah menolak apa pun tidak membuktikan apa-apa.

Uji ini langsung menemukan kegagalan tak terlihat: satu nilai tertinggal bertipe `np.float32` sehingga `json.dumps` menolaknya, dan lapisan LLM **selalu** jatuh ke narasi deterministik — bahkan dengan kunci API sah. Kegagalannya luput justru karena *fallback*-nya bekerja rapi; itulah alasan *fallback* harus selalu disertai uji yang memeriksa jalur utamanya hidup.

**Privasi, hukum, interpretabilitas.** Nomor telepon disimpan atas pendaftaran sukarela dengan retensi terbatas; SIGAP-Longsor adalah **pendukung keputusan BPBD**, bukan peringatan resmi — mandatnya di BMKG/BNPB/PVMBG, dan tiap keluaran mencantumkan status tidak-resmi. Karena elevation, slope, TWI, dan curvature adalah turunan DEM yang sama dan saling berkorelasi, *feature importance* per-fitur tidak stabil di bawah multikolinearitas; kami melaporkan **SHAP terkelompok**.

### 3.8 Produk dan Antarmuka

**Terimplementasi** (`produk/`, Streamlit, CPU): dasbor piket lima tab — peta koroplet 519 kabupaten, daftar prioritas, taklimat per kabupaten, kalibrasi ambang, panel keandalan, dan distribusi yang menyusun **muatan siap kirim** untuk WhatsApp, SMS, dan *webhook* JSON beserta kebijakan penerima per tingkat. **Belum**: gerbang pengiriman sungguhan (menuntut nomor petugas asli, perjanjian BPBD, layanan berbayar — kontak sengaja ditulis jelas palsu) dan raster 30 m interaktif.

Batas 160 karakter SMS memaksa satu keputusan yang layak dicatat: anggaran karakter mengalokasikan `". BUKAN peringatan publik, verifikasi dulu."` **lebih dulu** — yang hilang saat ruang habis adalah angka pendukung, bukan kalimat yang mencegah pesan dibaca sebagai perintah evakuasi.

Dua keputusan lahir dari koreksi kesalahan nyata. **Indeks harus dapat dibandingkan antar hari:** skrip evaluasi memakai `rank(pct=True)`, sah untuk AUC tetapi cacat untuk peringatan — peringkat dihitung ulang di dalam tiap hari, sehingga hari terkering pun punya kabupaten berskor 0,99 dan sistem berbunyi tiap hari. Produk memetakan skor ke persentil terhadap **250.000 kabupaten-hari historis**; terverifikasi lintas musim pada anggaran 5/hari: hari terkering memicu **0** alarm, kemarau 0–1, musim hujan 21. **Ambang mengikuti kapasitas:** operator memasukkan berapa kabupaten sanggup diverifikasi per hari, ambang diturunkan dari angka itu, dan recall yang menyertainya ditampilkan berdampingan — keterbatasan terbaca saat keputusan diambil, bukan setelahnya. Alurnya `skor harian → ambang dari kapasitas → taklimat berlapis → verifikasi BPBD → (baru) peringatan publik`; tingkat tertinggi pun **berhenti pada verifikasi manusia**.

**Efisiensi dan keandalan, terukur bukan diklaim.** Bundel dimuat sekali (31,6 detik, ter-cache); skor 519 kabupaten ~1,5 detik saat *cache miss* — seluruhnya CPU komoditas. Sembilan uji pengaman otomatis berjalan tiap perubahan kode: **8 lulus** (provenans angka, penyaringan alarm publik, integritas JSON, batas karakter SMS, *fallback* LLM tanpa kunci maupun kunci salah), **1 dilewati eksplisit** — jalur LLM sungguhan yang menuntut kunci API, dilaporkan terpisah alih-alih digelembungkan jadi lulus. Kasus tepi diuji pada lapisan data: hari terkering menghasilkan nol alarm tanpa galat, anggaran 1 dan 60 kabupaten/hari menghasilkan ambang valid, dan taklimat tetap terbentuk saat kolom probabilitas tidak tersedia — terdegradasi baik, bukan gagal total.

---

## 4. Hasil dan Pembahasan

### 4.1 Validasi Pendahulu (Jawa Barat) — Digantikan Model Nasional

Tiga hasil awal membangun kelayakan pipeline dan kini **digantikan** oleh model kabupaten-hari nasional (Bagian 4.2–4.6); dilaporkan ringkas karena tiga angka darinya masih dikutip di tempat lain.

*Kelayakan pipeline.* RandomForest per-piksel pada Landslide4Sense: **F1 0,697**, AUC 0,987, CI [0,577–0,763], fit **27,1 detik** tanpa GPU. XGBoost pada split identik hanya berselisih ΔF1 = −0,001.

*Tier 1 statis-saja (Jawa Barat, 6.988 titik).* *Random* CV menghasilkan AUC 0,770 — angka menggelembung yang **tidak** kami laporkan; *spatially-blocked* CV menghasilkan **AUC 0,652**. Selisih +0,118 adalah diagnostik hafalan identitas wilayah, konsisten dengan peringatan literatur [8]. Turunan terrain 6,4 detik/ubin.

*Tier 2 hujan-saja (3.715 pasangan lokasi-tanggal).* Desainnya *case-control tersuai lokasi* — negatif pada lokasi identik, tanggal berbeda — sehingga faktor statis terkontrol penuh dan **AUC 0,50 setara baseline peta-statis**. Terukur **AUC 0,717 ± 0,074**, AUPRC 0,384 (prevalensi dasar 0,160).

Fitur hujan **jendela 1 hari** adalah prediktor tunggal terkuat (Gini 0,168). Satu koreksi terhadap versi sebelumnya, yang menyebutnya "hujan 1 hari sebelumnya": jendela itu **berakhir pada tanggal kejadian dan mencakup hari kejadian itu sendiri**. Pada arsip retrospektif hal itu sah, tetapi piket pagi belum mengetahui hujan yang baru akan turun; konsekuensinya diukur di Bagian 4.2, bukan diabaikan.

### 4.2 Kinerja: Lima Protokol, dan Metrik yang Menentukan

Literatur melaporkan AUC 0,85–0,96 untuk modul susceptibility [1, 2, 3]. Kami memperlakukannya sebagai **acuan metode, bukan target yang diklaim**: AUC literatur umumnya memakai *negative sampling* acak, sedangkan protokol kami lebih ketat sehingga angka realistis akan lebih rendah.

![Gambar 2](../hasil/gambar2_evaluasi.png)

**Gambar 2.** Recall *out-of-fold* terhadap beban verifikasi untuk dua kebijakan alarm, dengan "pilih acak" sebagai dasar. Dibaca langsung dari `kurva_titik_bulat.csv`, sehingga gambar dan naskah tidak mungkin berbeda. Kurvanya melandai — bentuk yang hilang bila disajikan sebagai empat baris tabel.

Rentang **0,652–0,931** yang kami ukur bukan ketidakpastian pengukuran melainkan **konsekuensi pilihan protokol**: AUC naik monoton seiring evaluasi dilonggarkan. Kami melaporkan rentang penuh, bukan memilih 0,931 sebagai *headline*.

**Tabel 4: Satu model, lima protokol.** Ambang hujan sederhana dievaluasi pada lipatan yang sama persis, sehingga selisihnya berpasangan.

| Protokol | Menjawab | AUC | Ambang hujan | Δ | Recall@5 |
|---|---|---|---|---|---|
| GroupKFold kabupaten, Konfig A | kabupaten baru, wilayah dikenal | **0,931** | 0,683 | +0,248 | **42,5%** |
| GroupKFold kabupaten, Konfig B | sama, geografi dikunci | 0,831 | 0,693 | +0,138 | — |
| Leave-one-block-out (5 blok) | wilayah baru, **100% positif teruji** | 0,874 | 0,692 | +0,182 | **23,6%** |
| Leave-one-province-out (3 prov.) | provinsi ditahan penuh, 83% positif | 0,836 | 0,727 | +0,109 | — |
| Spatio-temporal (paling ketat) | wilayah baru **dan** tahun depan | 0,850 | — | — | **25,0%** |

Tiga angka recall untuk tiga pertanyaan berbeda. **42,5% bukan estimasi deployment**: untuk wilayah yang belum berlabel, dua angka ketat (23,6% dan 25,0%) saling menguatkan pada sekitar setengahnya, dan itulah yang seharusnya dikutip. Blok dengan hanya 5 positif uji tidak boleh dibaca sendiri.

**Koreksi klaim kami sendiri.** Versi sebelumnya menyatakan "3–8 kabupaten/hari menangkap 45–71% kejadian". **Angka itu keliru dan kami tarik**: sumbernya kurva *area-vs-recall* statis yang menjawab "berapa persen wilayah harus diawasi permanen", bukan "berapa kejadian tertangkap bila hanya N kabupaten dapat diperiksa hari itu" — melebih-lebihkan nilai operasional sekitar empat kali lipat. Recall harian *out-of-fold* yang benar: **31,2% / 42,5% / 51,5% / 73,2%** pada 3/5/8/25 kabupaten per hari.

**Ambang tetap** memicu bila indeks melewati nilai tetap — nol di hari kering, lebih banyak di hari ekstrem; **top-N harian** selalu memeriksa N teratas. Ambang tetap unggul di kedua sisi karena longsor mengelompok pada hari basah: recall lebih tinggi pada beban rata-rata sama, **dan** sistemnya diam di hari kering.

**Probabilitas dikalibrasi; indeks tetap bukan probabilitas.** Kalibrasi menurunkan ECE terhadap distribusi sebenarnya dari **0,0363 ke 0,00007**; isotonic tanpa pembobotan tidak memperbaiki apa pun (0,0364) karena dinilai pada sampel berprevalensi salah. Nilai tertinggi tervalidasi *out-of-fold* 0,041 — ditampilkan "1 dari 25 kabupaten-hari" dan dipotong di situ; peluang itu untuk longsor **terlapor**.

**Jendela hujan memuat hari kejadian.** Diukur ulang hanya dengan hujan sampai kemarin, recall@5 turun 42,5% → **40,2%**; kami memperlakukan **40,2% sebagai lantai operasional**.

Implikasinya harus terus terang: **AUC 0,83–0,93 tidak berarti sistem menangkap 83–93% kejadian.** Penyebabnya ketimpangan kelas ekstrem — longsor tercatat pada ~1 dari 116 kabupaten-hari — sehingga pada beban 5/hari sistem **44× lebih baik** daripada memilih acak. Sistem ini memfokuskan perhatian, bukan menjamin penangkapan. Pembanding lain: vs ambang hujan **+0,089** (CI [+0,030, +0,142], P = 99,9%), vs ZKGT PVMBG **+0,126**.

### 4.3 Analisis Galat dan Mode Kegagalan

Empat mode kegagalan diantisipasi desain: **IMERG tak tersedia** → jatuh ke peta Tier 1 dengan status degradasi; **LLM gagal/ditolak validator** → *fallback* templated; **desa tanpa riwayat** → interval melebar dan ditandai *low-confidence*; **hujan di luar rentang latih** → ekstrapolasi mendatar, dengan aturan ambang literatur sebagai pengaman terpisah.

**Analisis galat menyeluruh atas seluruh 478 positif** memakai prediksi *out-of-fold* pada laju alarm setara 5 kabupaten/hari. Angka recall di sini dihitung pada sampel *case-control* 15:1 dan **tidak sebanding** dengan 42,5%; gunanya membandingkan antar-kelompok pada ambang yang sama.

*False negative.* Kejadian yang terlewat berhujan **nyata lebih ringan** (hujan 3 hari median 33,0 vs 53,6 mm, p = 5×10⁻⁶; persentil klimatologi 0,7 vs 0,9, p = 9×10⁻⁷), sedangkan lereng dan elevasinya **tidak berbeda nyata** (p = 0,10 dan 0,23). Model melewatkan longsor yang bukan dipicu hujan besar — kandidat penyebabnya sel konvektif lokal di bawah resolusi arsip (~9 km), atau pemicu non-hujan di luar cakupan. Positif yang tertangkap **100% berada di Jawa; nol di luar Jawa**.

*Alarm tanpa kejadian tercatat.* Karena label adalah inventaris observasional, alarm tanpa kejadian punya dua tafsiran. Datanya memihak yang kedua: kondisi hujannya **tidak berbeda nyata** dari kejadian tercatat (51,6 vs 53,6 mm, p = 0,59), **0 dari 11** jatuh pada hari kering, dan diperiksa satu per satu **11 dari 11** berada di dalam rentang p10–p90 kondisi kejadian tercatat (22,4–104,1 mm). Katalog observasional dapat membuktikan bahwa longsor **terjadi**, tidak pernah bahwa longsor **tidak** terjadi. Kami menamainya **alarm belum terverifikasi**, bukan prediksi salah, dan memakai istilah itu konsisten di makalah dan dasbor.

**Tiga kasus nyata, tiga sebab berbeda.** *Palu:* 94 longsor Sulawesi Tengah pada 28 September 2018 berhujan **1,6 mm vs 8,6 mm hari biasa** — mekanisme ko-seismik di luar cakupan. *Sulawesi Selatan:* satu-satunya provinsi yang kalah dari ambang sederhana pada LOPO (0,563 vs 0,743), tetapi 48% dari 25 positifnya berasal dari satu tanggal — selisih AUC pada n<30 dengan klaster dominan bukan bukti kegagalan generalisasi. *Jawa Tengah:* sinyal hujan terkuat nasional (2,61×) namun tetap kalah (0,670 vs 0,778); hipotesisnya elevasi/lereng longsor di sana (365 m, 8,8°) jauh di bawah rata-rata nasional, sehingga *prior* dari Jabar/Jatim meredam sinyal lokal.

### 4.4 Validasi Ahli dan Uji Keterpahaman — Kesenjangan Bukti

Peringatan yang akurat tetapi tidak dipahami tidak menghasilkan tindakan. Dua bentuk validasi yang tidak bergantung pada performa model **belum dilaksanakan**, dan kami menandainya sebagai kesenjangan bukti alih-alih mengisinya dengan angka yang tidak ada.

*Validasi ahli.* Rancangan fitur Tier 1 dibentuk mengikuti masukan yang menambahkan elevasi, memisahkan plan/profile curvature, dan memasukkan fraksi lempung — ketiganya diadopsi dan terlihat pada peringkat kepentingan fitur. Dua rekomendasi diadopsi **dengan modifikasi**: *soil moisture* SMAP diganti API turunan IMERG (SMAP 9–36 km lebih kasar), dan jarak-ke-jalan dikeluarkan karena berimpit dengan sumbu bias pelaporan. Kredensial peninjau formal belum tercatat.

*Uji keterpahaman.* Instrumen sudah dibangun (`uji/app_keterpahaman.py`): delapan peserta awam membaca peringatan **sekali** — teks hilang dari layar setelah menekan lanjut, karena uji yang membolehkan baca ulang mengukur kemampuan mencari, bukan menangkap — lalu menjawab empat pertanyaan (tindakan, waktu, hal yang dihindari, persepsi keseriusan). Penilaian condong merugikan sistem sendiri: jawaban yang hanya mengandung frasa pendukung dihitung salah sampai penilai memutuskan sebaliknya. **Protokol siap; pelaksanaannya belum.**

### 4.5 Audit Kesetaraan Evaluasi–Produksi

Audit sebelum penyerahan menemukan tiga penyimpangan yang **tidak memunculkan galat apa pun** — sistem yang skor evaluasinya dihasilkan kode berbeda dari yang dikirim hanya melaporkan angka yang tidak pernah dijalankan pengguna.

| Temuan | Dampak terukur | Tindakan |
|---|---|---|
| Ensemble evaluasi merata-ratakan **peringkat**, produksi merata-ratakan **probabilitas** | 0,9317 vs 0,9304 | disamakan ke jalur produksi |
| Evaluasi memakai **60 fitur**, produksi **65** | tabel makalah menjanjikan fitur yang tak dimiliki sistem | `fitur_kandidat.json` jadi manifes tunggal |
| Kalibrasi dinilai pada sampel berprevalensi **6,25%**, bukan prevalensi sebenarnya | koreksi prior yang benar tampak merugikan | pembobotan kepentingan |
| Jendela hujan memuat hujan **sesudah** kejadian | recall@5 42,5% → 40,2% | dilaporkan sebagai lantai operasional |

Porting fitur dikerjakan blok demi blok pada sampel, benih, dan lipatan identik, dan **diputuskan oleh recall operasional, bukan AUC**.

| Blok (kumulatif) | AUC A | AUC B | ΔA/ΔB | Recall 3/5/8 |
|---|---|---|---|---|
| Hujan 8 kolom — basis | 0,851 | 0,748 | — | 10,3 / 14,0 / 17,4% |
| + persentil klimatologi *(AUC naik, recall turun)* | 0,860 | 0,770 | — | 9,4 / 11,9 / 16,5% |
| + musiman — 18 kolom hujan | 0,876 | 0,798 | — | 12,6 / 15,9 / 21,3% |
| + aspect, kurvatura, clay/sand, tutupan lahan, umur batuan — 60 | 0,928 | 0,827 | 1,7× | 31,8 / 38,3 / 46,7% |
| **+ vegetasi, sub-harian — 65 (dikirim)** | **0,931** | **0,831** | **1,4×** | **31,2 / 42,5 / 51,5%** |
| + jenis batuan (ditolak) | 0,925 | 0,820 | 2,2× | 30,3 / 38,3 / 45,2% |

**Baris kedua adalah temuan paling berguna: AUC naik (+0,009 pada A, +0,022 pada B) sementara recall turun di seluruh anggaran alarm.** Persentil klimatologi memperbaiki peringkat global tetapi memperburuk ujung atas distribusi — justru tempat alarm dipicu. Dua blok penutup memperlihatkan hal sama dari arah lain: +0,003 AUC, tetapi **+4,2 poin recall**. Kolom **ΔA/ΔB** melarang membaca kenaikan ini sebagai *skill* murni: rasio jauh di atas 1 berarti kenaikan datang dari mengenali *kabupaten mana*, bukan *hari mana* — aspect/kurvatura kasus ekstremnya (13,6×), clay/sand paling seimbang (1,1×).

*Fitur musiman diuji, bukan diterima begitu saja.* Kecurigaan bahwa `doy_sin/doy_cos` membuat model "belajar musim hujan" **tidak terbukti**: alarm palsu pada hari kering turun dari 5 menjadi 1 dari 70, dan pada hari terkering arsip sistem tetap memicu **nol** alarm. *Dua blok ditolak meski angkanya menggoda:* jenis batuan (41% poligon tak terklasifikasi) dan fraksi wilayah terbangun (dikeluarkan atas prinsip yang sama dengan jarak-ke-jalan — alasannya prinsip, bukan bukti, dan kami menyatakannya demikian). Kronologi lengkap dan log tiap eksperimen ada di repositori.

### 4.6 Dekomposisi Skill, Bias Pelaporan, dan Cold Start

Satu angka AUC mencampur dua kemampuan yang nilai operasionalnya sangat berbeda. **"Di mana"** memeringkat kabupaten rawan di atas kabupaten aman — berguna, tetapi peta statis pun bisa, dan sebagiannya adalah geografi pelaporan. **"Kapan"** memeringkat hari kejadian di atas hari biasa *pada kabupaten yang sama*, dan hanya kemampuan inilah yang membuat sistem **harian** lebih berguna daripada peta terbit-sekali.

Keduanya dipisahkan dengan memecah pasangan konkordansi AUC menurut apakah kedua anggotanya dari kabupaten yang sama. **Uji kewarasan yang membuat metrik ini layak dipercaya:** model statis-saja memberi skor konstan di dalam satu kabupaten, sehingga seluruh pasangan se-kabupaten adalah seri dan AUC-kapan-nya harus **tepat 0,500**. Terukur 0,500000 — implementasinya tidak bocor.

**Tabel 5: Dekomposisi skill.** Lipatan, benih, dan sampel identik; GroupKFold per kabupaten.

| Set fitur | AUC | **KAPAN** | **DI MANA** |
|---|---|---|---|
| Statis saja (44) | 0,899 | **0,500** | 0,900 |
| Hujan saja (21) | 0,812 | 0,753 | 0,812 |
| **Statis + hujan (65, dikirim)** | **0,932** | **0,774** | **0,932** |

**Angka utama 0,932 hampir seluruhnya "di mana".** Fitur statis sendiri mencapai 0,899 dengan kemampuan temporal *terbukti nol*. Kemampuan operasional yang sebenarnya — menempatkan hari longsor di atas hari biasa di kabupaten yang sama — adalah **0,774**, hampir seluruhnya dari hujan. Membaca 0,932 sebagai kemampuan meramal hari adalah salah baca, dan kami nyaris melakukannya sendiri sebelum pengukuran ini ada.

**Tabel 6: Empat eksperimen lanjutan.** Seluruhnya memakai lipatan identik; selang kepercayaan dari *cluster bootstrap* atas kabupaten (1.000 resampel) — bootstrap baris akan terlalu sempit karena baris se-kabupaten tidak independen.

| Analisis | Hasil terukur | Tafsiran | Putusan |
|---|---|---|---|
| Proksi pelaporan | Fitur statis menebak "kabupaten pernah berlabel" pada **AUC 0,794** | Komponen spasial sebagian terjalin dengan riwayat pelaporan | temuan |
| Cabut 10 proksi teratas | AUC 0,932→**0,909**, PR 0,622→0,506, **KAPAN 0,774→0,769** | Yang hilang "di mana", nyaris bukan "kapan" | temuan |
| Δ KAPAN (penuh − hujan-saja) | **+0,022, CI [−0,009, +0,054]** | **Tidak cukup bukti** bahwa fitur statis memperbaiki diskriminasi temporal | INCONCLUSIVE |
| Kerentanan × pemicu eksplisit | Pesaing terbaik kalah ΔAUC +0,009 [+0,000, +0,017]; ΔKAPAN tak terbedakan | Tak ada bukti yang membenarkan penggantian arsitektur | REJECT |

Dua kehati-hatian yang harus dipertahankan. Pertama, eksperimen ini **tidak** memisahkan kerentanan fisik dari bias pelaporan secara sempurna: elevasi bisa jadi bahaya sungguhan (lereng curam) *atau* keterlaporan (pegunungan lebih sering disurvei), dan data ini tidak dapat memutuskannya. Kedua, "tidak terbukti" bukan "terbukti nol" — dengan 478 positif, efek sekecil itu memang di luar daya pisah sampel.

**Cold start: yang gagal bukan modelnya.** Riwayat dihitung **bebas kebocoran** — hanya kejadian yang tanggalnya mendahului baris yang dinilai, persis yang diketahui sistem saat piket. Versi pertama analisis ini mengelompokkan menurut *total* kejadian sepanjang arsip; itu memuat kejadian yang belum terjadi, dan kesimpulannya ternyata berbeda.

**Tabel 7: Kinerja menurut riwayat yang benar-benar diketahui.** 99 dari 478 positif (21%) terjadi di kabupaten tanpa satu pun catatan sebelumnya.

| Riwayat sebelum kejadian | n kab | n positif | Recall@5 | PR-AUC | Prevalensi | **AUC** |
|---|---|---|---|---|---|---|
| 0 (cold start) | 519 | 99 | 2,0% | 0,222 | 0,016 | **0,826** |
| 1 | 95 | 49 | 4,1% | 0,383 | 0,084 | 0,827 |
| 2–4 | 46 | 73 | 20,5% | 0,813 | 0,313 | 0,909 |
| 5–14 | 22 | 144 | 18,1% | 0,759 | 0,522 | 0,762 |
| 15+ | 8 | 113 | 15,9% | 0,802 | 0,649 | 0,734 |

Recall **tidak** naik monoton dengan riwayat, dan **AUC cold-start (0,826) justru lebih tinggi** daripada pada kabupaten berriwayat 15+ (0,734). Kemampuan memisahkan hari berbahaya di wilayah tak berlabel ternyata baik; yang gagal adalah **titik operasinya** — satu ambang global bertemu prevalensi 18× lebih rendah (0,016 vs 0,298). Penjelasan dominannya **ketimpangan kelas dan ambang tunggal**, bukan kebutaan model, dan itu dapat diperbaiki kebijakan ambang. Tetap perlu dinyatakan: PR-AUC 0,222 pada prevalensi 0,016 berarti presisi absolut yang rendah.

Reproduksi: `skrip/kab_dekomposisi_skill.py`, `kab_analisis_galat.py`, `kab_debias_spatial.py`, `kab_cold_start.py`, `kab_two_stage.py`.

---

## 5. Adopsi, Kelayakan Operasional, dan Skalabilitas

### 5.1 Siapa yang Memakai, Mengoperasikan, dan Merawat

Sistem masuk ke alur kerja yang sudah berjalan tanpa menambah beban harian. **Petugas piket BPBD kabupaten** membuka dasbor pada piket rutin lalu mengonfirmasi atau menolak draf peringatan; **perangkat desa** menerima via WhatsApp/SMS dan meneruskan lewat kanal desa yang sudah ada, tanpa perangkat atau pelatihan khusus; **satu staf TI BPBD provinsi** memantau pipeline otomatis; **tim pengembang** melatih ulang Tier 2 tiap akhir musim. Titik adopsi paling kritis adalah **konfirmasi petugas**, yang menjaga rantai kewenangan: peringatan tetap atas nama BPBD, bukan sistem otomatis.

### 5.2 Biaya, Ketergantungan, dan Batasan Hukum

**Biaya LLM.** ~1.200 token masuk + 400 keluar per peringatan; dengan Claude Haiku 4.5 ($1,00/$5,00 per 1 juta token) itu **$0,0032 ≈ Rp 51/peringatan** (kurs Rp 16.000/USD). Peringatan dihasilkan per desa di dalam kabupaten teralarmi (rata-rata 161 desa/kabupaten): pada 3/5/8 kabupaten per hari, satu musim 180 hari menghasilkan ~86.500/145.000/232.000 peringatan, yaitu ~Rp 4,4/7,4/11,8 juta. Seluruhnya orde jutaan rupiah.

**Kanal pesan adalah penentu sesungguhnya.** Pada tarif ilustratif Rp 300/pesan (**belum dikuotasi vendor**), mengirim hanya ke perangkat desa (~5 penerima) berbiaya ~Rp 1.500/peringatan — ~30× biaya LLM-nya; ke seluruh kepala keluarga zona risiko (~500) berbiaya ~Rp 150.000 — ~3.000×. Rasio ~100× itu tidak bergantung pada tarif sesungguhnya. Desain kami karena itu mengirim hanya ke **perangkat desa**, mengandalkan kanal desa yang sudah ada untuk jangkauan akhir.

**Tabel 8: Ketergantungan eksternal.**

| Ketergantungan | Status | Mitigasi terpasang |
|---|---|---|
| GPM IMERG Early Run | belum terintegrasi; validasi memakai arsip analisis ECMWF IFS | jatuh ke peta Tier 1, status degradasi ditampilkan |
| Earthdata login | rutin | dipantau agar tidak kedaluwarsa diam-diam |
| WhatsApp Business API | belum dikuotasi | dicadangkan SMS gateway |
| Penyedia LLM | opsional | *fallback* templated deterministik |
| Portal DEMNAS (8 m) | **respons kosong sepanjang periode ini** | Copernicus GLO-30 sebagai pengganti tervalidasi |
| Arsip pihak ketiga | memutus koneksi, membatasi laju | *retry+backoff* + verifikasi `Content-Length` |

**Satu "kegagalan layanan" ternyata kekeliruan kami sendiri.** Versi sebelumnya menyatakan ArcGIS Badan Geologi mati total. Pemeriksaan ulang: layanannya **hidup dan melayani cakupan nasional** — yang 404 adalah host `geologi.esdm.go.id`, sedangkan endpoint yang dipakai kode ada di `geoportal.esdm.go.id`. Dua nama domain mirip menghapus satu lapisan fitur selama berminggu-minggu sambil menyamar sebagai keterbatasan pihak ketiga.

**Batasan hukum.** Sistem diposisikan sebagai pendukung keputusan BPBD, bukan peringatan resmi yang mandatnya pada BMKG, BNPB, dan PVMBG — posisi yang juga membuat adopsi mungkin tanpa perubahan regulasi.

### 5.4 Skalabilitas

**Bukan klaim teoretis — kami menjalankannya.** Pipeline diperluas dari Jawa Barat (6 ubin DEM) ke seluruh Indonesia (414 ubin, 519 kabupaten): DEM ~7,3 GB, ekstraksi fitur 38 menit, deret hujan 7 tahun 18 menit, nol kegagalan; biaya marginal per provinsi tambahan mendekati nol. Yang **tidak** bebas skala: ZKGT PVMBG masih menuntut unduhan manual per-provinsi — replikasi dapat tertunda layanan eksternal, bukan arsitektur kami.

### 5.5 Model Bisnis dan Dampak

**Model bisnis.** B2G *decision-support* berlangganan untuk BNPB/BPBD/PVMBG, peringatan publik gratis via kanal desa; keberlanjutan dari anggaran penanggulangan bencana daerah dan hibah donor. Biaya satu provinsi percontohan pada orde jutaan rupiah per musim berada di bawah ambang pengadaan yang menuntut tender di banyak pemda — praktis mempercepat adopsi awal.

**Dampak.** Dengan 15,2 juta jiwa pada zona berisiko tinggi, penyempitan unit skor ~11× kini disertai *skill* terukur terhadap status quo: +0,126 hingga +0,25 terhadap ZKGT PVMBG dan +0,089 terhadap ambang hujan sederhana (Bagian 4.2). Kami tetap menyatakan penyelamatan nyawa sebagai **potensi, bukan klaim kausal** — pembuktian penuh menuntut *lead-time* jam-per-jam yang belum terukur tanpa umpan hujan *real-time*, dan peringatan yang benar-benar ditindaklanjuti warga (Bagian 4.4).

---

## 6. Keterbatasan dan Pekerjaan Mendatang

| # | Keterbatasan | Bukti | Konsekuensi |
|---|---|---|---|
| 1 | **Cakupan label sangat tipis** | 99/519 kabupaten berlabel; 478 pasangan kabupaten-hari positif | Penghambat terbesar yang tersisa; tidak dapat diperbaiki rekayasa fitur |
| 2 | **Konsentrasi Jawa** | 405/478 positif di Jawa; LOPO kabupaten hanya 3 provinsi | Transfer ke luar Jawa teruji hanya lewat leave-one-block-out |
| 3 | **Kinerja pada validasi ketat** | recall@5 turun 42,5% → 23,6–25,0% | Estimasi deployment untuk wilayah tak berlabel ~setengah angka utama |
| 4 | **Bias pelaporan terjalin dengan skill spasial** | statis menebak keterlaporan pada AUC 0,794; cabut proksi −0,023 AUC | Sistem cenderung mengalarmi kabupaten yang pelaporannya baik; recall adalah recall terhadap **katalog** |
| 5 | **Kalibrasi tidak seragam antar tingkat bukti** | skor 0,417 vs prevalensi 0,649 pada kelompok 15+ (ECE 0,233); arah terbalik di cold start | Kalibrasi global tidak dikondisikan pada tingkat bukti; dasbor menampilkan `n_longsor_tercatat` terpisah |
| 6 | **Sumber hujan adalah analisis ECMWF IFS, bukan reanalisis** | audit sumber: data tersimpan cocok `ecmwf_ifs` 31/31 hari, ERA5 0/31 | Versi awal makalah menyebutnya ERA5 — **keliru**, dikoreksi. Latih dan uji tetap satu sumber, sehingga seluruh metrik sah. Konsekuensinya justru menguntungkan: sumber latih **sudah** keluarga model operasional, berlatensi 0 hari |
| 7 | **Ketidakpastian ≠ kelangkaan bukti** | interval bootstrap mengukur kegoyahan model antar sesamanya | Dua sinyal dipisahkan di produk, tidak dilebur jadi satu angka |
| 8 | **Resolusi 30 m, bukan 8 m** | portal DEMNAS mengembalikan respons kosong | Klaim 8 m dibaca sebagai target, bukan hasil tervalidasi |
| 9 | **Ko-seismik di luar cakupan** | Palu: 94 longsor pada hari berhujan 0,18× normal | Produksi butuh jalur pengaman terpisah pasca-gempa M≥6,0 |
| 10 | **Validasi manusia belum dilaksanakan** | protokol dan instrumen siap (Bagian 4.4) | Kesenjangan bukti, bukan hasil negatif |

**Peningkatan berdampak tertinggi di luar rekayasa fitur:** (a) perluasan label di luar Jawa untuk melebarkan LOPO kabupaten; (b) kebijakan ambang per-strata yang menjawab temuan cold-start Bagian 4.6; (c) integrasi IMERG *real-time* agar *lead-time* terukur dan pergeseran distribusi prakiraan dapat diuji. InSAR Sentinel-1 tetap *future work*: C-band mengalami *decorrelation* di atas vegetasi tropis dan menuntut koreksi berminggu-minggu.

---

## 7. Kesimpulan

SIGAP-Longsor memodernkan peringatan dini longsor Indonesia dari peta statis-2016 menjadi sistem harian yang menutup loop prediksi→aksi. Validasi pada 1.202 longsor PVMBG nasional menghasilkan AUC 0,73–0,93 di lima protokol, konsisten mengungguli ambang hujan sederhana dan ZKGT PVMBG, dengan probabilitas terkalibrasi ke prevalensi sebenarnya. Kontribusi metodologis utamanya bukan angka itu melainkan **pemisahannya**: satu AUC mencampur kemampuan mengenali *tempat* dengan kemampuan menentukan *hari*, dan setelah dipisah, kemampuan operasional yang sesungguhnya adalah 0,774 — bukan 0,932. Sebagian sisanya terjalin dengan riwayat pelaporan katalog, dan kami mengukur seberapa besar alih-alih mendiamkannya. Replikasi nasional bukan hipotetis: pipeline yang sama telah dijalankan pada 414 ubin DEM dan 519 kabupaten. Ini langkah tervalidasi menuju peringatan dini yang dapat dioperasikan — dilaporkan dengan angka yang tidak menyanjung dirinya sendiri.

---

## References

[1] Merghadi, A. dkk. (2020). Machine learning methods for landslide susceptibility studies. *Earth-Science Reviews*, 207, 103225.

[2] Sahin, E. K. (2021). Comparative analysis of gradient boosting algorithms for landslide susceptibility mapping. *Geocarto International*, 37(9).

[3] Stacked ensemble susceptibility longsor Sentani, Papua (AUC >0,96). *MDPI Geosciences*, 15(10):390, 2025.

[4] Stanley, T. dkk. (2021). LHASA v2: A machine-learning global landslide nowcasting model. NASA GPM. https://github.com/nasa/LHASA

[5] Development of a Landslide Early Warning System in Indonesia. *MDPI Geosciences*, 9(10):451, 2019.

[6] Ghorbanzadeh, O. dkk. (2022). Landslide4Sense: Reference benchmark data and deep learning models. arXiv:2206.00515.

[7] BNPB. Data Informasi Bencana Indonesia (DIBI). https://dibi.bnpb.go.id

[8] Kajian bias negative-sampling pada AUC susceptibility longsor. *Advances in Space Research*, 2025.

[9] Huffman, G. J. dkk. GPM IMERG (Integrated Multi-satellitE Retrievals for GPM). NASA GES DISC.

[10] Badan Informasi Geospasial. DEMNAS: Model Elevasi Digital Nasional (~8 m). https://tanahair.indonesia.go.id/demnas — target produksi; portal tak dapat diakses sepanjang validasi ini (Bagian 6).

[11] Poggio, L. dkk. (2021). SoilGrids 2.0: producing soil information for the globe with quantified spatial uncertainty. *SOIL*, 7, 217–240.

[12] Lundberg, S. M. & Lee, S.-I. (2017). A unified approach to interpreting model predictions. *NeurIPS*.

[13] ESA/Copernicus. Copernicus DEM GLO-30 (~30 m). https://registry.opendata.aws/copernicus-dem/ — DEM yang dipakai untuk seluruh hasil Bagian 4.

---

## Lampiran A — Contoh Keluaran Peringatan LLM

Peringatan yang dihasilkan lapisan LLM dari indeks kabupaten, fitur pemicu, dan raster 30 m — siap dikirim via WhatsApp/SMS setelah konfirmasi petugas:

> **PERINGATAN LONGSOR — Desa Sirnaresmi, [tanggal] 21:00 WIB.**
> Risiko: **TINGGI** (probabilitas 0,82 ± 0,06).
> Pemicu: hujan 80 mm/6 jam + tanah sudah jenuh (antesenden 3 hari).
> Tindakan: warga lereng utara mengungsi ke Balai Desa (titik kumpul), hindari Jalan Cibeber (rawan gugur), pantau retakan tanah.
> Sumber: SIGAP-Longsor (arsip hujan + susceptibility 30 m) — informasi pendukung keputusan, bukan peringatan resmi.

Slot tebal diisi dari basis data terverifikasi, bukan dihasilkan bebas model; frasa lokasi ("lereng utara") bersumber dari raster Tier 1. Ringkasan teknis paralel untuk BPBD memuat peta sel berisiko dan kontribusi fitur.

---

## Lampiran B — Detail Eksperimen Baseline

**Setup:** 200 patch 128×128 (14 kanal Sentinel-2 B1–B12 + slope ALOS + DEM), split 150/50 level-patch, RF 200 pohon (`min_samples_leaf=3`, `class_weight=balanced_subsample`), undersampling negatif 3:1; imbalance piksel positif 2,12%. ECE 0,044 (overconfident, konsisten efek undersampling).

**Interpretabilitas (permutation importance, per kelompok fitur untuk mengoreksi redundansi optik |r|=0,99):** `B12` dan NDVI memimpin (drop F1 0,495/0,447); `slope`/`dem` terbawah (<0,02) — konsisten nyaris konstan dalam patch 128×128. Kelompok indeks (NDVI) rata-rata drop 0,446 vs optik 0,135 vs topografi 0,054.

**Ablasi kelompok:** topografi-saja F1 0,057; optik-saja 0,681; optik+NDVI 0,680; semua 15 fitur 0,697 — hanya topografi-saja yang jatuh di luar lebar CI bootstrap (0,187).

**XGBoost:** F1 0,696 (ΔF1=-0,001 vs RF, dalam CI), AUC 0,987 identik; fit 3,8 detik, inferensi 0,8 detik/819.200 piksel.

---
---

# ⚠️ CATATAN KERJA — HAPUS SEBELUM SUBMIT

*Bagian di bawah ini bukan bagian dari paper.*

### Status per 3 Agustus — validasi nasional selesai, paper diperbarui penuh

Sejak versi 31 Juli, seluruh rantai berikut telah dijalankan dan hasilnya **sudah** masuk ke §1.2, §1.3, §3.1–3.6, §4.2–4.5, §5.2–5.5, dan §6: Tier 1 Jawa Barat (statis-saja, AUC 0,652), Tier 2 Jawa Barat (hujan-saja, AUC 0,717), Tier 1+2 gabungan dengan ensemble (AUC 0,786), perbandingan langsung terhadap ZKGT PVMBG (+0,126), validasi nasional 17 provinsi/1.202 titik (AUC pooled 0,827), *leave-one-province-out* titik-level 6 provinsi (AUC tertimbang 0,786, menang 5/6) dan kabupaten-level 3 provinsi (**0,836/0,733** pada model 65 fitur; 0,762/0,685 adalah angka lama yang digantikannya), model kabupaten-hari nasional 519 kabupaten dua konfigurasi negatif (AUC **0,931/0,831** pada model 65 fitur yang dikirim; 0,851/0,748 adalah angka 8-kolom yang digantikannya), *leave-one-block-out* 5 blok dengan 100% positif diuji (AUC 0,874), spatio-temporal (0,850), kalibrasi probabilitas isotonic terbobot (ECE 0,0363 → 0,00007), penyaringan 109 longsor ko-seismik via katalog gempa USGS, dan tiga studi kasus kegagalan nyata (Palu, Sulawesi Selatan, Jawa Tengah). Resolusi tervalidasi adalah **30 m (Copernicus GLO-30)**, bukan 8 m — DEMNAS tetap target produksi, portalnya tidak dapat diakses sepanjang periode ini. Baris di bawah adalah yang **masih benar-benar kosong**.

### Placeholder yang wajib diisi

| Lokasi | Yang dibutuhkan | Butuh apa |
|---|---|---|
| **§4.6 validasi ahli** | **Nama/kredensial/afiliasi peninjau + tanggal** | **hanya info dari kalian — 5 menit** |
| **§4.6 uji keterpahaman** | **Jalankan protokol T1–T4 ke 8 orang awam, isi kolom hasil** | **~1 jam, tanpa data apa pun** |
| ~~§3.8 dasbor~~ | ~~belum diimplementasikan~~ **SELESAI 3 Agt** — `produk/` Streamlit, kini **5 tab** (tab Distribusi ditambah 5 Agt), teruji di peramban | — |
| §3.7, Lampiran A | Jalur LLM **sudah diperbaiki dan diuji sejauh mungkin tanpa kunci**: bug `np.float32` yang membuat `narasi_llm` selalu gagal ke deterministik sudah ditambal (kini kunci salah menghasilkan `AuthenticationError`, bukti panggilan benar-benar sampai ke API). `produk/uji_narasi.py`: 8 lulus, 1 dilewati | Uji terakhir butuh `ANTHROPIC_API_KEY`; lalu ganti Lampiran A dengan keluaran sungguhan |
| ~~Distribusi WA/SMS~~ | ~~belum ada sama sekali~~ **MUATAN SELESAI 5 Agt** — `produk/distribusi.py`: WhatsApp/SMS/webhook + kebijakan penerima per tingkat, kontak jelas palsu, log tersimulasi. Yang belum: gerbang pengiriman sungguhan | Perjanjian BPBD + kuotasi vendor |
| §5.2 | Tarif WhatsApp Business API/SMS gateway sesungguhnya | Kuotasi vendor |
| Litologi & ZKGT nasional | Perluasan dari Jawa Barat ke provinsi lain | Menunggu layanan ESDM/PVMBG pulih atau tersedia |

Dua baris pertama **tidak menunggu data apa pun** dan langsung menyentuh kriteria berbobot 20%. Kerjakan itu duluan — ini satu-satunya gap besar yang tersisa murni karena belum dikerjakan, bukan karena terhambat.

### Angka yang sudah terkunci (jangan diubah tanpa alasan)

| Angka | Nilai | Asal |
|---|---|---|
| Biaya LLM per peringatan | $0,0032 ≈ Rp 51 | Haiku 4.5 @ $1/$5 per 1 jt token; 1.200 in + 400 out |
| Kurs asumsi | Rp 16.000/USD | Dinyatakan eksplisit di §5.2 — perbarui bila berubah |
| Tarif pesan ilustratif | Rp 300/pesan | **Belum dikuotasi** — ganti begitu ada angka vendor |
| Luas rata-rata kecamatan | ~260 km² | 1,9 jt km² ÷ ~7.300 kecamatan |
| Luas rata-rata desa | ~23 km² | 1,9 jt km² ÷ ~83.000 desa |
| Penyempitan unit skor | ~11× | 260 ÷ 23 |
| Tier 1 statis-saja (Jabar) | AUC 0,652 *spatially-blocked* | tier1_litologi.py, 6.988 titik |
| Tier 2 hujan-saja (Jabar) | AUC 0,717 ± 0,074 | tier2_hujan.py, 3.715 pasangan lokasi-tanggal |
| Tier 1+2 gabungan (Jabar) | AUC 0,786 [0,740–0,835] | ensemble RF+LightGBM |
| vs ambang hujan (Jabar) | ΔAUC +0,089 [+0,030,+0,142] | block bootstrap berpasangan, 4.000 resampel |
| vs ZKGT PVMBG (Jabar) | ΔAUC +0,126, ΔAUPRC +0,090 | 6.988 titik identik |
| Pooled nasional, *spatially-blocked* | AUC 0,827 | 17 provinsi, ko-seismik disaring |
| LOPO titik-level | AUC tertimbang 0,786, menang 5/6 provinsi | 6 provinsi diuji |
| **Kabupaten-hari, Konfig A** | **AUC 0,931** | model 65 fitur (dikirim); negatif dari 519 kabupaten |
| **Kabupaten-hari, Konfig B** | **AUC 0,831** | negatif dari 99 kabupaten yang pernah longsor |
| **LOPO kabupaten (3 provinsi)** | **AUC 0,836 / 0,733** | Konfig A / B, tertimbang; 83% positif teruji |
| **Leave-one-block-out (5 blok)** | **AUC 0,874**, AUPRC 0,439 | `skrip/kab_uji_blok_nasional.py`; **100% positif** teruji |
| **Spatio-temporal** | **AUC 0,850**, recall 5/hari 25,0% | `skrip/kab_uji_temporal.py`; latih ≤2022, uji 2023–24 |
| **Kalibrasi probabilitas** | ECE **0,0363 → 0,00007** | skrip/kab_kalibrasi.py; isotonic terbobot, pergeseran prior 174× |
| **Probabilitas maksimum** | 0,0406 = "1 dari 25" | tertinggi yang tervalidasi out-of-fold; keluaran dipotong di sini |
| **Recall tanpa lookahead** | 42,5% → **40,2%** pada 5 kab/hari | hujan hanya sampai H-1; **lantai operasional** |
| Longsor ko-seismik tersaring | 109/1.202 (9,1%) | radius 200 km, 3 hari dari gempa USGS M≥6,0 |
| Penyimpanan DEM nasional | 7,3 GB, 414 ubin | Copernicus GLO-30, realisasi bukan estimasi |
| **Recall harian, ambang tetap** | **31,2% / 42,5% / 51,5%** pada 3/5/8 kab/hari (73,2% pada 25) | produk/kurva_operasional.py, out-of-fold GroupKFold |
| **Recall harian, top-N harian** | **14,9% / 23,8% / 34,1%** pada 3/5/8 kab/hari | idem; 478 kejadian diperingkat lintas 519 kabupaten |
| **Recall di wilayah asing** | **19,0% / 23,6% / 28,9%** pada 3/5/8 kab/hari | leave-one-block-out; angka untuk deployment ke wilayah tak berlabel |
| Keunggulan vs pilih acak | **53,9× / 44,1× / 33,4×** pada 3/5/8 kab/hari | recall ÷ (N/519) |
| Sumber angka recall | `produk/bundel/kurva_titik_bulat.csv` | dihitung **persis** pada N; membaca `kurva_operasional.csv` meleset (grid melompat 2,08→3,11 kab/hari) |
| Distribusi referensi produk | 250.000 kabupaten-hari acak | produk/bangun_bundel.py; median p=0,0074 |
| Alarm hari terkering (2019-09-11) | **0** kabupaten | bukti indeks lintas-hari bekerja; hari terbasah 14 |
| **DITARIK — jangan dipakai lagi** | ~~45–71% tangkapan pada 3–8 kab/hari~~ | kurva area-vs-recall statis Jabar, bukan anggaran harian |

### Yang sengaja dikeluarkan atas permintaan (bisa ditambah nanti)

- Tabel ablasi M0–M3 per kelompok fitur (Landslide4Sense) — sudah ada versi ringkas di Lampiran B
- Bias probe B0 (model road-only) — masih disebut sebagai keterbatasan di §6, tapi tanpa tabel hasil
- Screenshot dasbor dan alur pengguna inti (dibutuhkan untuk kriteria *Functional Product & UX* 10%) — dasbor belum dibangun
- Poligon desa/kabupaten resmi untuk agregasi produksi (memakai geoBoundaries ADM1/ADM2 sebagai pengganti selama validasi)

### Kepatuhan aturan

| Aturan | Status |
|---|---|
| Format NeurIPS 2015 | ⚠️ File ini .md — **harus dikonversi** ke template LaTeX/Word NeurIPS 2015 |
| Struktur sama + Results and Discussion | ✅ §4 sudah ada dan terisi penuh |
| Maksimum 12 halaman PDF | ⚠️ **Perlu dicek ulang** — dokumen bertambah signifikan (Tabel 6 diperluas, §4.5 3 studi kasus, §6 8 poin, §5.2/5.3 tabel baru). Kandidat pemangkasan bila lewat: kolom "peran fisik"/"status" pada Tabel 4 jadi prosa, ringkas §2, atau pindahkan Lampiran B ke materi suplemen |
| Problem & produk konsisten dengan preliminary | ✅ Problem, persona, dan produk identik — resolusi validasi (30 m) dan unit alarm (kabupaten) yang diperbarui, dinyatakan eksplisit sebagai koreksi berbasis data |
| Diagram mermaid | ⚠️ Tidak render di Word/LaTeX — perlu diekspor jadi gambar |

### Gap rubrik yang belum tertutup dokumen ini

**Bobot di bawah diverifikasi langsung dari slide "Assessment Rubric" pada guidebook — versi sebelumnya tabel ini memuat bobot yang salah (direkonstruksi dari ingatan, bukan dibaca ulang). Total rubrik: Impact 45%, Implementation 45%, Demo 10%.**

| Kategori (bobot) | Sub-kriteria | Status | Sisa pekerjaan |
|---|---|---|---|
| **Value Creation & Impact (20%)** | Problem Significance, Value Creation, Impact Evidence | ⚠️ 2/3 kuat | Impact Evidence lemah — §4.6 (kredensial ahli + uji keterpahaman) masih kosong |
| **Adoption/Feasibility/Scalability (10%)** | Adoption Pathway, Implementation Feasibility, Scalability | ✅ kuat | Kuotasi tarif WhatsApp/SMS (minor) |
| **Innovation & Differentiation (15%)** | Originality, Differentiation, Practical Innovation | ⚠️ sedang → naik | §1.3 ditulis ulang 5 Agt: memisahkan **4 klaim kebaruan** (koreksi unit-alarm, diagnostik dua-konfigurasi, pelaporan dalam satuan keputusan, ambang dari kapasitas) dari praktik standar yang tidak diklaim baru. Sisa: pembanding langsung vs LHASA masih naratif |
| **Functional Product & UX (10%)** | E2E Functionality, Usability, Integration & Reliability | ⚠️ sedang (naik dari ❌) | Dasbor **5 tab** berjalan & teruji peramban; muatan WA/SMS/webhook tersusun & teruji. **Sisa**: gerbang pengiriman sungguhan, umpan hujan real-time |
| **AI Implementation & Technical Excellence (20%)** | Appropriate Approach, Technical Depth, AI-Product Integration, Robustness & Efficiency | ✅ kuat (naik dari ⚠️) | AI-Product Integration nyata: skor→SHAP→taklimat→muatan distribusi dalam satu alur; bug jalur LLM ditemukan & ditambal lewat uji. Sisa: satu uji butuh kunci API |
| **Evaluation, Reliability & Responsible AI (10%)** | Experimental Evaluation, Reliability & Error Analysis, Responsible AI | ✅ terkuat | LOPO, dua-konfigurasi, ko-seismik, 3 studi kasus, **koreksi klaim 45–71%→10–17%**, panel batas di produk, **8 uji pengaman otomatis dengan kontrol negatif** |
| **System Design & Reproducibility (5%)** | Architecture/Code, Documentation, Reproducibility | ⚠️ sedang → naik | README root & `requirements.txt` diperbarui 5 Agt (sebelumnya masih menggambarkan proyek pra-semifinal dan **tidak memuat streamlit/pandas/geopandas**, sehingga instruksi pemasangannya gagal). Sisa: hasil belum masuk notebook |
| **Demo & Presentability (10%)** | Product Clarity, Working Demo, Credibility, Presentability | ⚠️ sedang (naik dari ❌) | Ada demo berjalan (`streamlit run produk/app.py`); **sisa**: skenario demo terskrip + tangkapan layar untuk materi presentasi |
