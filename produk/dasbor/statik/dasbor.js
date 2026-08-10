/* =====================================================================
   SIGAP-Longsor -- logika sisi klien.

   TIDAK ADA SATU PUN ANGKA RISIKO YANG DIHITUNG DI BERKAS INI. Indeks,
   probabilitas, persentil kontribusi, dan tingkat seluruhnya datang dari
   sigap.py lewat /api/. Yang dikerjakan di sini hanya menyusunnya jadi
   piksel, ditambah dua turunan yang rumusnya disalin persis dari Python dan
   ditandai di tempatnya.

   Kenapa anggaran verifikasi dihitung ulang di sini alih-alih diminta ke
   server: menggeser slider harus mengubah daftar pada frame berikutnya. Versi
   Streamlit menjalankan ulang seluruh skrip untuk tiap geseran, sehingga
   daftarnya baru menyusul setelah seluruh halaman dirender ulang -- jeda yang
   membuat kendali terasa mati. Umpan balik harus berlangsung SELAMA
   interaksi, bukan sesudahnya.
   ===================================================================== */
"use strict";

const J = (id) => JSON.parse(document.getElementById(id).textContent);
const JALUR = J("data-jalur");
const KURVA = J("data-kurva");
const TINGKAT = J("data-tingkat");
const BUKTI = J("data-bukti");
const METRIK = J("data-metrik");
const INFO_KINI = window.SIGAP_INFO_KINI;

const $ = (s) => document.querySelector(s);
const el = (t, c, h) => {
  const e = document.createElement(t);
  if (c) e.className = c;
  if (h !== undefined) e.innerHTML = h;
  return e;
};

const WARNA = { waspada: "#b91c1c", siaga: "#ea580c",
                pantau: "#ca8a04", normal: "#4d7c0f" };
const WARNA_BUKTI = { kosong: ["#7c3aed", "#f3e8ff"],
                      terbatas: ["#a16207", "#fef3c7"],
                      sedang: ["#0369a1", "#e0f2fe"],
                      kaya: ["#15803d", "#dcfce7"] };
const DIMANA = "#7c3aed", KAPAN = "#2563eb";

const state = {
  tgl: null, mode: "arsip", budget: 5,
  data: null, kode: null, tab: "prioritas", tglMode: "signifikan",
};

/* --------------------------------------------------------------- angka */

// Salinan sigap.mutu(). Angka telanjang "100%" terlalu mudah dibaca sebagai
// "100% kemungkinan longsor"; kata mendahului angka supaya artinya terbaca
// lebih dulu daripada besarannya.
function mutu(p) {
  if (p >= 0.90) return "Sangat tinggi";
  if (p >= 0.70) return "Tinggi";
  if (p >= 0.40) return "Sedang";
  return "Rendah";
}

// Salinan sigap.peringkat(). ARAHNYA PENTING dan sempat terbalik di Python:
// pct = 1,0 adalah kontribusi TERTINGGI dan harus tampil sebagai peringkat 1,
// bukan 519. Kalau rumus di sana berubah, yang ini harus ikut.
function peringkat(pct, n) {
  if (pct === null || pct === undefined || Number.isNaN(pct)) return null;
  return Math.round(n - Math.round(pct * (n - 1)));
}

// Salinan app.prioritas_operasional(). Tidak ada status yang berarti "aman":
// kabupaten berperingkat rendah hanya berprioritas rendah HARI INI --
// katalog observasional tidak dapat membuktikan ketiadaan bahaya.
function prioritasOperasional(rank, budget, bukti, diAtasAmbang) {
  if (rank !== null && rank <= budget) {
    if (bukti === "kosong" || bukti === "terbatas") {
      return ["PRIORITAS TINGGI · BUKTI TERBATAS", "#a16207",
        "Verifikasi lapangan sebelum eskalasi — sinyal model tinggi, tetapi " +
        "cakupan bukti historis tipis di wilayah ini."];
    }
    return ["PRIORITAS TINGGI", "#b91c1c",
      "Masuk anggaran verifikasi hari ini. Prioritaskan pemeriksaan lapangan."];
  }
  if (diAtasAmbang) {
    return ["PANTAU", "#ea580c",
      "Di atas ambang, tetapi di luar anggaran verifikasi hari ini. " +
      "Tetap dipantau."];
  }
  return ["PRIORITAS RENDAH", "#4d7c0f",
    "Prioritas rendah untuk hari ini. Ini bukan pernyataan bahwa wilayah ini aman."];
}

const nf = (v, d = 0) =>
  v === null || v === undefined || Number.isNaN(v) ? "—"
    : v.toLocaleString("id-ID", { minimumFractionDigits: d,
                                  maximumFractionDigits: d });

/* ----------------------------------------------------------- skala peta */
// Titik henti yang sama persis dengan choropleth versi Streamlit, supaya peta
// di kedua antarmuka tidak pernah mewarnai satu kabupaten berbeda.
const HENTI = [[0.0, [22, 101, 52]], [0.7, [253, 224, 71]],
               [0.9, [234, 88, 12]], [1.0, [127, 29, 29]]];

function warnaIndeks(v) {
  v = Math.max(0, Math.min(1, v));
  for (let i = 1; i < HENTI.length; i++) {
    if (v <= HENTI[i][0]) {
      const [p0, c0] = HENTI[i - 1], [p1, c1] = HENTI[i];
      const t = p1 === p0 ? 0 : (v - p0) / (p1 - p0);
      const c = c0.map((x, k) => Math.round(x + (c1[k] - x) * t));
      return `rgb(${c[0]},${c[1]},${c[2]})`;
    }
  }
  return "rgb(127,29,29)";
}

/* ------------------------------------------------------------------ peta */
const NS = "http://www.w3.org/2000/svg";
const petaSvg = $("#peta");
const petaPath = {};
let petaCincin = null;

function bangunPeta() {
  const frag = document.createDocumentFragment();
  for (const kode in JALUR) {
    const p = document.createElementNS(NS, "path");
    p.setAttribute("d", JALUR[kode]);
    p.setAttribute("fill", "#e2e8f0");
    p.dataset.kode = kode;
    frag.appendChild(p);
    petaPath[kode] = p;
  }
  petaSvg.appendChild(frag);
  // Cincin pilihan digambar terakhir supaya selalu berada DI ATAS seluruh
  // poligon. Sebagai stroke pada poligon terpilih, separuhnya akan tertimpa
  // tetangga yang kebetulan digambar sesudahnya.
  petaCincin = document.createElementNS(NS, "path");
  petaCincin.setAttribute("class", "peta-pilih");
  petaSvg.appendChild(petaCincin);

  petaSvg.addEventListener("click", (e) => {
    const k = e.target?.dataset?.kode;
    if (k) pilihKabupaten(k);
  });

  // Gradien legenda memakai fungsi warna yang sama dengan petanya, bukan
  // daftar warna kedua yang harus dijaga tetap sinkron.
  const stop = [];
  for (let i = 0; i <= 20; i++) stop.push(warnaIndeks(i / 20));
  $("#petaSkala").style.background =
    `linear-gradient(to right, ${stop.join(",")})`;
}

function warnaiPeta() {
  for (const b of state.data.baris) {
    const p = petaPath[b.kode];
    if (p) p.setAttribute("fill", warnaIndeks(b.indeks));
  }
}

function sorotPeta() {
  const d = state.kode && JALUR[state.kode] ? JALUR[state.kode] : "";
  petaCincin.setAttribute("d", d);
}

/* --------------------------------------------------------------- turunan */
function hitung() {
  const d = state.data;
  const n = d.n_kabupaten;
  // Ambang dari distribusi HISTORIS, bukan kuantil skor hari ini. Memakai
  // kuantil harian akan selalu memunculkan tepat `budget` kabupaten --
  // termasuk di hari terkering sepanjang arsip. Rumus ini disalin persis dari
  // app.py: karena indeks sudah merupakan persentil terhadap arsip, ambangnya
  // cukup 1 - budget/n.
  const ambang = 1 - state.budget / n;
  const urut = d.baris.slice().sort((a, b) => b.indeks - a.indeks);
  const terpicu = urut.filter((r) => r.indeks >= ambang);
  return { ambang, urut, terpicu, n };
}

/* -------------------------------------------------------------- render */
function renderKepala() {
  $("#kepalaTgl").textContent = state.data.tanggal_panjang;
  $("#kepalaMode").textContent = state.mode === "terkini"
    ? "Mode terkini — EKSPERIMENTAL"
    : "Data historis — arsip ECMWF IFS";
}

function renderKpi(h) {
  const d = state.data;
  const nPrioritas = Math.min(state.budget, h.terpicu.length);
  $("#kpiPrioritas").textContent = nPrioritas;
  $("#kpiPrioritasKet").textContent = `dari kapasitas ${state.budget}/hari`;
  $("#kpiAmbang").textContent = h.terpicu.length;
  $("#kpiAmbangKet").textContent = `dari ${d.baris.length} wilayah dipantau`;
  $("#kpiHujan").textContent = `${nf(d.hujan_nasional)} mm`;

  // Ditampilkan sebagai "1 : N" karena 0,041 tidak berarti apa pun bagi
  // petugas piket, sedangkan "1 dari 25 kabupaten-hari" langsung terbaca.
  let pmaks = 0;
  for (const r of d.baris) if (r.probabilitas) pmaks = Math.max(pmaks, r.probabilitas);
  if (d.ada_probabilitas && pmaks > 0) {
    $("#kpiPeluang").textContent = `1 : ${nf(1 / pmaks)}`;
    $("#kpiPeluangKet").textContent = "kabupaten-hari";
  } else {
    $("#kpiPeluang").textContent = "—";
    $("#kpiPeluangKet").textContent = "bundel tanpa kalibrasi";
  }
}

function renderStatus(h) {
  let kunci, pesan;
  if (!h.terpicu.length) {
    kunci = "normal";
    // "Tidak ada prioritas" bukan "aman".
    pesan = "Tidak ada wilayah melewati ambang verifikasi hari ini — tidak ada " +
      "yang perlu diperiksa lebih dulu. Ini <b>bukan</b> pernyataan bahwa tidak " +
      "akan ada longsor; sistem yang sehat memang lebih sering diam.";
  } else {
    kunci = h.terpicu.reduce((a, r) =>
      TINGKAT[r.tingkat].urut > TINGKAT[a].urut ? r.tingkat : a, "normal");
    const tipis = h.terpicu.slice(0, state.budget)
      .filter((r) => r.tingkat_bukti === "kosong" || r.tingkat_bukti === "terbatas")
      .length;
    pesan = `<b>${Math.min(state.budget, h.terpicu.length)} wilayah teratas</b> ` +
      `masuk anggaran verifikasi Anda hari ini, dari <b>${h.terpicu.length}</b> ` +
      "yang melewati ambang. Periksa mengikuti urutan pada daftar prioritas.";
    if (tipis) {
      pesan += ` <b>${tipis}</b> di antaranya berbukti historis tipis — ` +
        "verifikasi lapangan sebelum eskalasi.";
    }
  }
  $("#status").style.borderLeftColor = WARNA[kunci];
  const l = $("#statusLencana");
  l.textContent = TINGKAT[kunci].label;
  l.style.background = WARNA[kunci];
  $("#statusPesan").innerHTML = pesan;
}

function barSinyal(label, nilai, warna, n, ekor) {
  const r = peringkat(nilai, n);
  return `<div class="sinyal-item"><div class="sinyal-lbl">${label}</div>
    <div class="bar"><i style="width:${Math.max(2, nilai * 100).toFixed(0)}%;
      background:${warna}"></i></div>
    <div class="sinyal-nilai"><b>${mutu(nilai)}</b> · peringkat ${r}/${n}${ekor || ""}</div>
  </div>`;
}

function renderLedger(h) {
  const box = $("#ledger");
  box.textContent = "";
  $("#ledKet").textContent = `${h.terpicu.length} di atas ambang`;

  if (!h.terpicu.length) {
    box.appendChild(el("div", "kosong",
      "Tidak ada kabupaten melewati ambang pada tanggal ini. Pada hari kering, " +
      "sistem yang sehat memang diam — tidak ada yang perlu diverifikasi."));
    $("#ledCatatan").textContent = "";
    $("#semuaWilayah").hidden = true;
    return;
  }
  $("#semuaWilayah").hidden = false;

  const frag = document.createDocumentFragment();
  h.terpicu.slice(0, 8).forEach((r, i) => {
    const rank = i + 1;
    const bk = r.tingkat_bukti || "kosong";
    const [wb, lb] = WARNA_BUKTI[bk];
    const [status, ws] = prioritasOperasional(rank, state.budget, bk, true);
    const b = el("button", "led-baris");
    b.type = "button";
    b.dataset.kode = r.kode;
    if (String(r.kode) === String(state.kode)) b.setAttribute("aria-current", "true");
    b.innerHTML = `
      <div class="led-kepala">
        <span class="led-rank">${String(rank).padStart(2, "0")}</span>
        <div style="min-width:0">
          <div class="led-nama">${r.nama}</div>
          <div class="led-prov">${r.provinsi}</div>
        </div>
        <div class="led-kanan">
          <div class="led-status" style="color:${ws}">${status}</div>
          <span class="lencana-bukti" style="color:${wb};background:${lb}">${BUKTI[bk].label}</span>
          <div class="led-riwayat">${r.n_longsor_tercatat || 0} kejadian tercatat</div>
        </div>
      </div>
      <div class="sinyal">
        ${barSinyal("Di mana · struktural", r.where_pct ?? 0.5, DIMANA, h.n, "")}
        ${barSinyal("Kapan · hujan", r.when_pct ?? 0.5, KAPAN, h.n,
                    ` · ${nf(r.hujan_3h)} mm/3h`)}
      </div>`;
    b.addEventListener("click", () => pilihKabupaten(r.kode));
    frag.appendChild(b);
  });
  box.appendChild(frag);

  $("#ledCatatan").innerHTML =
    `<b>Di mana</b> dan <b>Kapan</b> adalah <b>peringkat relatif kontribusi ` +
    `model</b> — bukan probabilitas longsor. "Peringkat 1/${h.n}" berarti ` +
    `kontribusinya tertinggi di antara ${h.n} kabupaten hari ini. <b>Bukti</b> ` +
    `menyatakan berapa kejadian ada di katalog PVMBG, bukan seberapa yakin ` +
    `model. Peringkat 1–${state.budget} masuk anggaran verifikasi hari ini.` +
    (h.terpicu.length > 8
      ? ` Menampilkan 8 teratas dari ${h.terpicu.length} wilayah di atas ambang.`
      : "");

  $("#semuaLabel").textContent = `Lihat semua ${h.terpicu.length} wilayah`;
  renderTabelSemua(h);

  const nRendah = h.terpicu.filter((r) => r.kepercayaan === "rendah").length;
  $("#stabilitasCatatan").innerHTML = nRendah
    ? `${nRendah} kabupaten berstabilitas <b>rendah</b> — 12 model bootstrap ` +
      "tidak sepakat pada tingkat skor itu. Ini mengukur <b>kegoyahan model</b>, " +
      "bukan kelangkaan bukti historis (itu ditunjukkan kolom Bukti). " +
      "Prioritaskan verifikasi lapangan, jangan turunkan."
    : "";
}

function renderTabelSemua(h) {
  // Kolom "Di mana" dan "Kapan" SENGAJA tidak diformat sebagai persen.
  // "100%" untuk kontribusi tertinggi, di sebelah kolom "Peluang", tidak
  // punya peluang dibaca sebagai apa pun selain probabilitas kejadian.
  const adaProb = state.data.ada_probabilitas;
  const kepala = ["Kabupaten", "Provinsi", "Indeks",
                  `Di mana (per. /${h.n})`, `Kapan (per. /${h.n})`]
    .concat(adaProb ? ["Peluang"] : [])
    .concat(["Hujan 3h (mm)", "Bukti historis"])
    .concat(h.terpicu.some((r) => r.kepercayaan) ? ["Stabilitas model"] : []);

  const baris = h.terpicu.map((r) => {
    const sel = [r.nama, r.provinsi, r.indeks.toFixed(3),
                 peringkat(r.where_pct ?? 0.5, h.n),
                 peringkat(r.when_pct ?? 0.5, h.n)];
    if (adaProb) sel.push(r.satu_dari ? `1 : ${nf(r.satu_dari)}` : "—");
    sel.push(nf(r.hujan_3h), BUKTI[r.tingkat_bukti || "kosong"].label);
    if (kepala.includes("Stabilitas model")) sel.push(r.kepercayaan || "—");
    return sel;
  });

  $("#tabelSemua").innerHTML =
    `<table><thead><tr>${kepala.map((k, i) =>
      `<th${i >= 2 ? ' class="n"' : ""}>${k}</th>`).join("")}</tr></thead>
     <tbody>${baris.map((r) => `<tr>${r.map((c, i) =>
      `<td${i >= 2 ? ' class="n"' : ""}>${c}</td>`).join("")}</tr>`).join("")}
     </tbody></table>`;
}

/* ------------------------------------------------------------- tolok ukur */
function renderTolok() {
  // Kurva operasional dibaca di sisi klien supaya angka ini ikut berubah pada
  // frame yang sama dengan sliderya.
  let k = KURVA[0];
  for (const r of KURVA) {
    if (Math.abs(r.kab_per_hari - state.budget) <
        Math.abs(k.kab_per_hari - state.budget)) k = r;
  }
  const n = state.data ? state.data.n_kabupaten : 519;
  const lift = k.recall / (state.budget / n);
  $("#tolokAngka").textContent = `${(k.recall * 100).toFixed(0)}%`;
  // Disebut "tolok ukur peringkat", bukan "perkiraan recall": angka ini diukur
  // pada kabupaten baru di WILAYAH YANG SUDAH DIKENAL.
  $("#tolokKet").innerHTML =
    `≈ ${lift.toFixed(0)}× lebih baik daripada memilih ${state.budget} ` +
    "kabupaten acak. Di wilayah tanpa label, perkirakan sekitar setengahnya " +
    "(tab Keandalan).";
  $("#kapasitasRingkas").textContent =
    `Pada anggaran ${state.budget} kabupaten/hari: recall ` +
    `${(k.recall * 100).toFixed(0)}%, sekitar ${lift.toFixed(0)}x lebih baik ` +
    "daripada memilih acak.";
  gambarKurva();
}

/* ------------------------------------------------------------ tab detail */
function isiPilihKab(h) {
  const daftar = h.terpicu.length ? h.terpicu : h.urut.slice(0, 20);
  const s = $("#pilihKab");
  s.textContent = "";
  for (const r of daftar) {
    const o = el("option");
    o.value = r.kode;
    o.textContent = `${r.nama}, ${r.provinsi} — indeks ${r.indeks.toFixed(3)}`;
    s.appendChild(o);
  }
  // Pemuncak daftar dijadikan nilai bawaan pemilih tab Detail, tetapi TIDAK
  // dijadikan pilihan pengguna: menyorot baris teratas saat halaman baru
  // dibuka membuat layar mengaku ada yang sudah dipilih padahal belum ada satu
  // pun klik, dan cincin pilihan pada peta ikut muncul tanpa sebab.
  if (state.kode && daftar.some((r) => String(r.kode) === String(state.kode))) {
    s.value = state.kode;
  } else if (daftar.length) {
    s.value = String(daftar[0].kode);
  }
}

/** Kabupaten yang sedang ditampilkan tab Detail: pilihan pengguna kalau ada,
 *  kalau belum ada, pemuncak daftar prioritas. */
function kodeDetail() {
  return state.kode || $("#pilihKab").value || null;
}

async function renderDetail() {
  const kode = kodeDetail();
  if (!kode) return;
  const h = hitung();
  const r = state.data.baris.find((b) => String(b.kode) === String(kode));
  if (!r) return;

  const bk = r.tingkat_bukti || "kosong";
  const [wb, lb] = WARNA_BUKTI[bk];
  const idx = h.terpicu.findIndex((x) => String(x.kode) === String(kode));
  const rank = idx >= 0 ? idx + 1 : null;
  const [status, ws, saran] =
    prioritasOperasional(rank, state.budget, bk, r.indeks >= h.ambang);

  const lenc = $("#detailLencana");
  lenc.textContent = TINGKAT[r.tingkat].label;
  lenc.style.background = WARNA[r.tingkat];

  $("#detailStatus").innerHTML = status +
    (rank ? ` &nbsp;·&nbsp; peringkat verifikasi #${rank}` : "");
  $("#detailStatus").style.color = ws;

  const wp = r.where_pct ?? 0.5, np = r.when_pct ?? 0.5;
  const nRiw = r.n_longsor_tercatat || 0;
  $("#detailSinyal").innerHTML = `
    <div class="jelas-baris">
      <div class="jelas-nama alis">Di mana<span>struktural</span></div>
      <div class="jelas-bar"><i style="width:${Math.max(2, wp * 100).toFixed(0)}%;background:${DIMANA}"></i></div>
      <div class="jelas-nilai">${mutu(wp)}<span>peringkat ${peringkat(wp, h.n)}/${h.n}</span></div>
    </div>
    <div class="jelas-baris">
      <div class="jelas-nama alis">Kapan<span>hujan</span></div>
      <div class="jelas-bar"><i style="width:${Math.max(2, np * 100).toFixed(0)}%;background:${KAPAN}"></i></div>
      <div class="jelas-nilai">${mutu(np)}<span>peringkat ${peringkat(np, h.n)}/${h.n} · ${nf(r.hujan_3h)} mm/3h</span></div>
    </div>
    <div class="jelas-baris">
      <div class="jelas-nama alis">Bukti<span>katalog</span></div>
      <div class="jelas-bar"><i style="width:${Math.min(100, Math.max(2, nRiw / 2)).toFixed(0)}%;background:${wb}"></i></div>
      <div class="jelas-nilai"><span class="lencana-bukti" style="color:${wb};background:${lb}">${BUKTI[bk].label}</span><span>${nRiw} kejadian tercatat</span></div>
    </div>`;

  // Interpretasi disusun dari kombinasi kedua sinyal, bukan kalimat tetap:
  // wilayah yang naik karena bentuk lereng menuntut respons berbeda dari
  // wilayah yang naik karena hujan hari ini.
  let tafsir;
  if (wp >= 0.8 && np >= 0.7) {
    tafsir = "Kombinasi kontribusi struktural yang tinggi <b>dan</b> kondisi " +
      "hujan yang sedang meningkat menempatkan wilayah ini di peringkat atas hari ini.";
  } else if (wp >= 0.8) {
    tafsir = "Peringkatnya terutama ditopang <b>kontribusi struktural</b> yang " +
      "menetap, bukan lonjakan hujan hari ini — perlakukan sebagai kerawanan berkelanjutan.";
  } else if (np >= 0.7) {
    tafsir = "Peringkatnya terutama ditopang <b>kondisi hujan terkini</b>, bukan " +
      "bentuk lereng — sinyal ini dapat surut bersama hujannya.";
  } else {
    tafsir = "Kedua kontribusi berada di tingkat menengah; peringkatnya berasal " +
      "dari gabungan keduanya, bukan satu faktor dominan.";
  }
  $("#detailTafsir").innerHTML = tafsir;
  $("#detailTindakan").innerHTML = `<b>Tindakan:</b> ${saran}`;

  // Angka-angka ini dihitung sigap.py sejak awal: probabilitas terkalibrasi
  // dan interval, dua hal yang justru dijanjikan Gambar 1 makalah.
  if (state.data.ada_probabilitas && r.probabilitas) {
    const blok = [`<b>Peluang terkalibrasi</b> &nbsp; 1 dari <b>${nf(1 / r.probabilitas)}</b> ` +
      `kabupaten-hari &nbsp;<span style="color:#6b7280">(${r.probabilitas.toFixed(4)})</span>`];
    if (r.indeks_bawah !== null && r.indeks_bawah !== undefined) {
      blok.push(`<b>Interval indeks</b> &nbsp; ${r.indeks_bawah.toFixed(3)} – ` +
        `${r.indeks_atas.toFixed(3)} &nbsp;<span style="color:#6b7280">` +
        "(sebaran 12 model bootstrap)</span>");
    }
    if (r.kepercayaan) {
      const wr = r.kepercayaan === "rendah" ? "#b91c1c" : "#4d7c0f";
      blok.push(`<b>Stabilitas model</b> &nbsp; <span style="color:${wr};font-weight:700">${r.kepercayaan}</span>`);
    }
    $("#detailPeluang").innerHTML = blok.join("<br>");
    $("#detailPeluangPanel").hidden = false;
    $("#detailPeluangKet").hidden = false;
  } else {
    $("#detailPeluangPanel").hidden = true;
    $("#detailPeluangKet").hidden = true;
  }

  gambarAndil(r.porsi_hujan ?? 0.5);
  $("#detailNarasi").innerHTML = '<p class="ket">Menyusun taklimat…</p>';

  try {
    const res = await fetch(
      `/api/kabupaten/${encodeURIComponent(kode)}?tgl=${state.tgl}&mode=${state.mode}`);
    const d = await res.json();
    if (d.galat) throw new Error(d.galat);
    $("#detailNarasi").innerHTML = markdownRingkas(d.narasi);
    $("#detailRiwayat").innerHTML =
      `Riwayat PVMBG 2018–2024: <b>${d.fakta.longsor_tercatat} longsor</b> ` +
      "tercatat di kabupaten ini.";
    gambarHujan(d.hujan);
  } catch (e) {
    $("#detailNarasi").innerHTML =
      `<div class="pesan pesan--galat"><b>Taklimat gagal disusun.</b> ${e.message}</div>`;
  }
}

// Penerjemah Markdown seadanya. Menarik pustaka Markdown penuh untuk lima
// penanda adalah beban 40 KB tanpa alasan -- tetapi kelimanya HARUS ditangani.
// Yang benar-benar dikeluarkan sigap.narasi() dan distribusi.pesan_whatsapp():
//
//     **tebal**      judul bagian ("Kondisi terukur", "Tindakan")
//     - butir        kondisi terukur
//     1. butir       daftar tindakan, BERURUTAN dan urutannya bermakna
//     > kutipan      catatan "kerawanan menetap, bukan lonjakan mendadak"
//     # judul        tidak dipakai narasi, tetapi murah untuk ikut ditangani
//
// Versi pertama berkas ini melewatkan dua yang terakhir, sehingga tanda ">"
// tampil apa adanya di layar dan daftar tindakan yang bernomor kehilangan
// bentuk daftarnya. Keduanya bukan hiasan: catatan itu yang membedakan
// kerawanan menetap dari lonjakan, dan tindakan bernomor dibaca berurutan.
function markdownRingkas(md) {
  const aman = String(md)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  const tebal = (t) => t.replace(/\*\*(.+?)\*\*/g, "<b>$1</b>")
                        .replace(/`(.+?)`/g, "<code>$1</code>");
  const keluar = [];
  let buka = null;  // "ul" | "ol" | "blockquote" | null

  const tutup = () => { if (buka) { keluar.push(`</${buka}>`); buka = null; } };
  const bukaSebagai = (tag) => {
    if (buka !== tag) { tutup(); keluar.push(`<${tag}>`); buka = tag; }
  };

  for (const mentah of aman.split("\n")) {
    const b = mentah.trim();
    if (!b) { tutup(); continue; }

    const h = b.match(/^(#{1,4})\s+(.*)$/);
    if (h) {
      tutup();
      keluar.push(`<h${Math.min(4, h[1].length + 2)}>${tebal(h[2])}</h${Math.min(4, h[1].length + 2)}>`);
      continue;
    }
    // "&gt;" karena tanda kurung sudut sudah dilarikan di atas.
    if (/^&gt;\s*/.test(b)) {
      bukaSebagai("blockquote");
      keluar.push(`<p>${tebal(b.replace(/^&gt;\s*/, ""))}</p>`);
      continue;
    }
    if (/^\d+\.\s+/.test(b)) {
      bukaSebagai("ol");
      keluar.push(`<li>${tebal(b.replace(/^\d+\.\s+/, ""))}</li>`);
      continue;
    }
    if (/^[-*]\s+/.test(b)) {
      bukaSebagai("ul");
      keluar.push(`<li>${tebal(b.replace(/^[-*]\s+/, ""))}</li>`);
      continue;
    }
    tutup();
    keluar.push(`<p>${tebal(b)}</p>`);
  }
  tutup();
  return keluar.join("");
}

/* ------------------------------------------------------------- grafik SVG */
// Grafik digambar sendiri. Tiga grafik sederhana tidak sebanding dengan
// memuat pustaka grafik 3 MB, dan menggambarnya sendiri berarti sumbu, kisi,
// dan hurufnya memakai token yang sama dengan sisa dasbor.
function sumbuSvg(svg, x0, y0, w, h) {
  const g = document.createElementNS(NS, "g");
  const l = (x1, y1, x2, y2, c) => {
    const e = document.createElementNS(NS, "line");
    e.setAttribute("x1", x1); e.setAttribute("y1", y1);
    e.setAttribute("x2", x2); e.setAttribute("y2", y2);
    e.setAttribute("class", c);
    g.appendChild(e);
  };
  l(x0, y0 + h, x0 + w, y0 + h, "sumbu");
  l(x0, y0, x0, y0 + h, "sumbu");
  svg.appendChild(g);
  return g;
}

function teks(svg, x, y, s, anchor, extra) {
  const t = document.createElementNS(NS, "text");
  t.setAttribute("x", x); t.setAttribute("y", y);
  if (anchor) t.setAttribute("text-anchor", anchor);
  if (extra) for (const k in extra) t.setAttribute(k, extra[k]);
  t.textContent = s;
  svg.appendChild(t);
  return t;
}

function gambarHujan(hujan) {
  const svg = $("#grafikHujan");
  svg.textContent = "";
  const X0 = 38, Y0 = 8, W = 428, H = 140;
  const v = hujan.nilai;
  const maks = Math.max(10, ...v);
  sumbuSvg(svg, X0, Y0, W, H);
  for (let i = 0; i <= 4; i++) {
    const y = Y0 + H - (H * i) / 4;
    const ln = document.createElementNS(NS, "line");
    ln.setAttribute("x1", X0); ln.setAttribute("y1", y);
    ln.setAttribute("x2", X0 + W); ln.setAttribute("y2", y);
    ln.setAttribute("class", "kisi");
    svg.appendChild(ln);
    teks(svg, X0 - 6, y + 3.5, ((maks * i) / 4).toFixed(0), "end");
  }
  const bw = W / v.length;
  v.forEach((y, i) => {
    const th = (y / maks) * H;
    const r = document.createElementNS(NS, "rect");
    r.setAttribute("x", (X0 + i * bw + bw * 0.12).toFixed(2));
    r.setAttribute("y", (Y0 + H - th).toFixed(2));
    r.setAttribute("width", Math.max(0.8, bw * 0.76).toFixed(2));
    r.setAttribute("height", Math.max(0, th).toFixed(2));
    r.setAttribute("class", "batang");
    const ttl = document.createElementNS(NS, "title");
    ttl.textContent = `${hujan.tanggal[i]} — ${y.toFixed(0)} mm`;
    r.appendChild(ttl);
    svg.appendChild(r);
  });
  // Hanya empat label tanggal: 60 label pada lebar 428 px akan bertumpuk.
  [0, 20, 40, v.length - 1].forEach((i) => {
    if (i < 0 || i >= v.length) return;
    teks(svg, X0 + i * bw + bw / 2, Y0 + H + 16,
         hujan.tanggal[i].slice(5), "middle");
  });
  teks(svg, 10, Y0 + H / 2, "mm/hari", "middle",
       { transform: `rotate(-90 10 ${Y0 + H / 2})` });
}

function gambarAndil(porsiHujan) {
  const svg = $("#grafikAndil");
  svg.textContent = "";
  const X0 = 58, Y0 = 10, W = 400, H = 68;
  const data = [["Hujan", porsiHujan, KAPAN], ["Lereng", 1 - porsiHujan, DIMANA]];
  data.forEach(([nama, v, c], i) => {
    const y = Y0 + i * 34;
    teks(svg, X0 - 8, y + 18, nama, "end");
    const bg = document.createElementNS(NS, "rect");
    bg.setAttribute("x", X0); bg.setAttribute("y", y + 4);
    bg.setAttribute("width", W); bg.setAttribute("height", 20);
    bg.setAttribute("rx", 5); bg.setAttribute("fill", "#eef2f7");
    svg.appendChild(bg);
    const r = document.createElementNS(NS, "rect");
    r.setAttribute("x", X0); r.setAttribute("y", y + 4);
    r.setAttribute("width", Math.max(2, v * W).toFixed(1));
    r.setAttribute("height", 20); r.setAttribute("rx", 5);
    r.setAttribute("fill", c);
    svg.appendChild(r);
    teks(svg, X0 + Math.max(2, v * W) - 8, y + 18,
         `${(v * 100).toFixed(0)}%`, "end", { fill: "#fff", "font-weight": "650" });
  });
  teks(svg, X0 + W / 2, Y0 + H + 26, "andil |SHAP|", "middle");
}

function gambarKurva() {
  const svg = $("#grafikKurva");
  if (!svg) return;
  svg.textContent = "";
  const X0 = 56, Y0 = 16, W = 812, H = 296;
  const maksX = 60;
  const px = (v) => X0 + (Math.min(v, maksX) / maksX) * W;
  const py = (v) => Y0 + H - (v / 100) * H;

  for (let i = 0; i <= 5; i++) {
    const y = Y0 + H - (H * i) / 5;
    const ln = document.createElementNS(NS, "line");
    ln.setAttribute("x1", X0); ln.setAttribute("y1", y);
    ln.setAttribute("x2", X0 + W); ln.setAttribute("y2", y);
    ln.setAttribute("class", "kisi");
    svg.appendChild(ln);
    teks(svg, X0 - 8, y + 3.5, `${i * 20}`, "end");
  }
  sumbuSvg(svg, X0, Y0, W, H);
  for (let v = 0; v <= maksX; v += 10) {
    teks(svg, px(v), Y0 + H + 18, `${v}`, "middle");
  }

  const dalam = KURVA.filter((r) => r.kab_per_hari <= maksX);
  const jalur = (fy) => dalam.map((r, i) =>
    `${i ? "L" : "M"}${px(r.kab_per_hari).toFixed(1)},${fy(r).toFixed(1)}`).join("");

  const acak = document.createElementNS(NS, "path");
  acak.setAttribute("class", "garis-acak");
  acak.setAttribute("d", jalur((r) =>
    py((r.kab_per_hari / (state.data ? state.data.n_kabupaten : 519)) * 100)));
  svg.appendChild(acak);

  // Kurva sistem digambar navy, bukan merah. Merah di dasbor ini berarti
  // WASPADA; memakainya untuk kurva performa menipiskan artinya.
  const sis = document.createElementNS(NS, "path");
  sis.setAttribute("class", "garis-sistem");
  sis.setAttribute("d", jalur((r) => py(r.recall * 100)));
  svg.appendChild(sis);

  const vx = px(state.budget);
  const vl = document.createElementNS(NS, "line");
  vl.setAttribute("x1", vx); vl.setAttribute("y1", Y0);
  vl.setAttribute("x2", vx); vl.setAttribute("y2", Y0 + H);
  vl.setAttribute("class", "garis-anggaran");
  svg.appendChild(vl);
  teks(svg, vx + 6, Y0 + 12, `anggaran Anda: ${state.budget}/hari`, "start",
       { fill: "#2563eb", "font-weight": "650" });

  teks(svg, X0 + W / 2, Y0 + H + 40,
       "kabupaten diverifikasi per hari (dari 519)", "middle");
  teks(svg, 14, Y0 + H / 2, "kejadian tertangkap (%)", "middle",
       { transform: `rotate(-90 14 ${Y0 + H / 2})` });

  // Legenda memakai potongan garis sungguhan, bukan tanda hubung yang
  // dibentuk dari huruf: "--" tidak pernah menyerupai garis putus-putus yang
  // sedang dijelaskannya, dan lebarnya berubah mengikuti huruf.
  const swatch = (y, cls) => {
    const l = document.createElementNS(NS, "line");
    l.setAttribute("x1", X0 + W - 168); l.setAttribute("y1", y);
    l.setAttribute("x2", X0 + W - 140); l.setAttribute("y2", y);
    l.setAttribute("class", cls);
    svg.appendChild(l);
  };
  swatch(Y0 + 1, "garis-sistem");
  teks(svg, X0 + W - 132, Y0 + 5, "SIGAP-Longsor", "start",
       { fill: "#172b4d", "font-weight": "650" });
  swatch(Y0 + 19, "garis-acak");
  teks(svg, X0 + W - 132, Y0 + 23, "pilih acak", "start", { fill: "#94a3b8" });
}

function renderTabelKurva() {
  const b = KURVA.filter((r) => r.kab_per_hari >= 1 && r.kab_per_hari <= 60)
    .slice().sort((x, y) => x.kab_per_hari - y.kab_per_hari);
  $("#tabelKurva").innerHTML =
    `<table><thead><tr><th>Kabupaten/hari</th><th class="n">Recall (%)</th>
      <th class="n">Tertangkap</th><th class="n">Total kejadian</th></tr></thead>
     <tbody>${b.map((r) => `<tr><td>${r.kab_per_hari.toFixed(1)}</td>
       <td class="n">${(r.recall * 100).toFixed(1)}</td>
       <td class="n">${r.n_tertangkap}</td><td class="n">${r.n_positif}</td></tr>`)
      .join("")}</tbody></table>`;
}

/* --------------------------------------------------------- kontrak produk */
function renderKontrak() {
  const tb = $("#tabelKontrak");
  if (!tb || !METRIK || !METRIK.kontrak_produk) return;
  const kp = METRIK.kontrak_produk;
  const urutan = ["where_skill", "when_skill", "rainfall_when_skill",
                  "static_when_skill", "reporting_bias", "cold_start",
                  "operational_budget", "strict_validation",
                  "forecast_validation", "human_validation"];
  const NAMA = {
    where_skill: "Di mana (spasial)", when_skill: "Kapan (temporal)",
    rainfall_when_skill: "Kapan — hujan saja",
    static_when_skill: "Kapan — statis saja",
    reporting_bias: "Keterjalinan bias pelaporan",
    cold_start: "Wilayah tanpa riwayat",
    operational_budget: "Tolok ukur operasional",
    strict_validation: "Validasi ketat",
    forecast_validation: "Kalibrasi prakiraan",
    human_validation: "Validasi manusia",
  };
  const baris = [];
  for (const k of urutan) {
    const v = kp[k];
    if (!v) continue;
    let n = v.nilai ?? v.auc ?? v.status;
    if (k === "strict_validation") {
      n = `${(v.rentang[0] * 100).toFixed(1)}%–${(v.rentang[1] * 100).toFixed(1)}%`;
    } else if (k === "operational_budget") {
      n = `${(v.nilai * 100).toFixed(1)}% @ ${v.beban}/hari`;
    } else if (typeof n === "number") {
      n = n.toFixed(3);
    }
    baris.push(`<tr><td>${NAMA[k]}</td><td class="n">${n}</td>
      <td style="white-space:normal">${v.ui}</td></tr>`);
  }
  tb.innerHTML = baris.join("");
}

/* ------------------------------------------------------------- simulasi */
let simulasiUntuk = null;

async function renderSimulasi() {
  const kunci = `${state.tgl}|${state.mode}|${state.budget}`;
  if (simulasiUntuk === kunci) return;
  simulasiUntuk = kunci;
  const box = $("#simulasiIsi");
  box.innerHTML = '<p class="ket">Memuat muatan distribusi…</p>';
  try {
    const res = await fetch(
      `/api/distribusi?tgl=${state.tgl}&mode=${state.mode}&budget=${state.budget}`);
    const rc = await res.json();
    if (rc.galat) throw new Error(rc.galat);
    if (!rc.kiriman || !rc.kiriman.length) {
      box.innerHTML = `<div class="pesan pesan--baik">Tidak ada kabupaten ` +
        `melewati ambang pada ${state.tgl} — tidak ada pesan yang perlu ` +
        "disusun. Sistem peringatan yang sehat lebih sering diam daripada berbunyi.</div>";
      return;
    }
    const hit = {};
    for (const k of rc.kiriman) {
      for (const kanal in k.muatan) {
        if (kanal !== "webhook") {
          hit[kanal] = (hit[kanal] || 0) + k.penerima.length;
        }
      }
    }
    const kpi = [`<div class="kpi-sel"><div class="alis">Kabupaten</div>
      <div class="kpi-angka">${rc.kiriman.length}</div></div>`];
    for (const kanal of Object.keys(hit).sort()) {
      const label = kanal.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
      kpi.push(`<div class="kpi-sel"><div class="alis">${label}</div>
        <div class="kpi-angka">${hit[kanal]}</div></div>`);
    }
    box.innerHTML = `
      <section class="kpi" style="grid-template-columns:repeat(${kpi.length},1fr)">
        ${kpi.join("")}</section>
      <p class="ket">Penerima berbeda per tingkat — mengirim segalanya ke semua
        orang adalah cara tercepat membuat peringatan diabaikan. PANTAU hanya
        masuk laporan harian; hanya WASPADA membangunkan pusdalops provinsi.</p>
      <label class="alis" for="pilihKirim">Lihat muatan untuk</label>
      <select id="pilihKirim" style="margin:.5rem 0 1.25rem">
        ${rc.kiriman.map((k) => `<option>${k.kabupaten}</option>`).join("")}
      </select>
      <div id="muatanIsi"></div>`;
    const sel = $("#pilihKirim");
    const tampil = () => gambarMuatan(rc.kiriman.find((k) => k.kabupaten === sel.value));
    sel.addEventListener("change", tampil);
    tampil();
  } catch (e) {
    box.innerHTML = `<div class="pesan pesan--galat"><b>Gagal menyusun muatan
      distribusi.</b> ${e.message}</div>`;
  }
}

function gambarMuatan(kir) {
  if (!kir) return;
  const sn = kir.sumber_narasi || "";
  let status;
  // Sumber narasi ditampilkan sebagai status eksplisit, bukan catatan kaki.
  // Kalau gerbang menolak keluaran model bahasa, petugas berhak tahu bahwa
  // yang dibacanya adalah teks deterministik -- dan kenapa.
  if (sn.toLowerCase().startsWith("claude")) {
    status = `<div class="pesan pesan--baik"><b>Taklimat disusun lapisan
      bahasa</b> — ${sn}. Seluruh angka tetap berasal dari mesin deterministik.</div>`;
  } else if (sn.includes("ditolak validator")) {
    status = `<div class="pesan pesan--galat"><b>Keluaran lapisan bahasa DITOLAK
      gerbang pengaman</b> — ${sn}. Yang ditampilkan di bawah adalah taklimat
      deterministik. Inilah perilaku yang dirancang: teks yang tidak lolos
      pemeriksaan tidak pernah sampai ke layar.</div>`;
  } else {
    status = `<div class="pesan pesan--info"><b>Taklimat deterministik</b> — ${sn}.</div>`;
  }

  const pen = kir.penerima || [];
  const kolom = pen.length ? Object.keys(pen[0]) : [];
  let html = status +
    `<h4 style="margin-top:1.25rem">Penerima — tingkat <code>${kir.tingkat}</code></h4>
     <div class="tabel-gulir" style="margin-top:.5rem"><table>
       <thead><tr>${kolom.map((k) => `<th>${k}</th>`).join("")}</tr></thead>
       <tbody>${pen.map((p) => `<tr>${kolom.map((k) => `<td>${p[k]}</td>`).join("")}</tr>`).join("")}
       </tbody></table></div>
     <p class="ket">Nomor sengaja ditulis jelas palsu
       (<code>+62-XXX-DEMO-nn</code>). Tidak ada nomor petugas sungguhan di
       dalam repositori ini.</p>`;

  if (kir.muatan.sms) {
    html += `<h4 style="margin-top:1.25rem">SMS — ${kir.muatan.sms.panjang}/160 karakter</h4>
      <pre class="kode">${kir.muatan.sms.badan.replace(/</g, "&lt;")}</pre>
      <p class="ket">Anggaran karakter mengalokasikan kalimat pengaman lebih
        dulu, baru sisanya diisi angka. Kalau ruang habis, yang hilang adalah
        angka pendukung — bukan kalimat yang mencegah pesan ini dibaca sebagai
        perintah evakuasi.</p>`;
  }
  if (kir.muatan.whatsapp) {
    const wa = kir.muatan.whatsapp;
    html += `<details><summary><span class="kaki"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><use href="#i-panah"/></svg></span> WhatsApp — ${wa.judul}</summary>
      <div class="isi"><div class="narasi">${markdownRingkas(wa.badan)}</div>
      <h4 style="margin-top:1rem">Tombol tindak lanjut</h4>
      <ul class="ket">${(wa.aksi || []).map((a) =>
        `<li>${a.label} (<code>${a.jenis}</code>)</li>`).join("")}</ul></div></details>`;
  }
  html += `<details><summary><span class="kaki"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><use href="#i-panah"/></svg></span> Webhook JSON — untuk
      integrasi sistem BPBD</summary><div class="isi">
      <pre class="kode">${JSON.stringify(kir.muatan.webhook, null, 2)
        .replace(/</g, "&lt;")}</pre>
      <p class="ket">Tiga bendera terakhir bukan hiasan: sistem penerima mana pun
        membaca <code>boleh_siarkan_ke_publik: false</code> dan
        <code>indeks_adalah_probabilitas: false</code> sebelum memutuskan apa
        pun.</p></div></details>`;

  // Langkah terakhir alur: tombol yang MENOLAK mengirim. Gerbang yang hanya
  // dijelaskan di paragraf mudah dianggap belum dipikirkan; gerbang yang
  // ditekan lalu menolak dengan alasan jelas menunjukkan batasnya memang
  // tertanam di produk, bukan di catatan kaki.
  html += `<hr><h4>Langkah terakhir — gerbang pengiriman</h4>
    <div style="display:flex;gap:1rem;align-items:center;flex-wrap:wrap;margin-top:.75rem">
      <button class="tombol" id="tombolKirim">Kirim ke penerima</button>
      <p class="ket" style="flex:1;min-width:18rem">Alur penuh: pilih prioritas →
        susun muatan → pratinjau → <b>verifikasi manusia</b> → kirim. Tombol ini
        berada SESUDAH verifikasi manusia, dan pada demo ini sengaja tidak
        tersambung ke gerbang mana pun.</p>
    </div><div id="hasilKirim"></div>`;

  $("#muatanIsi").innerHTML = html;
  $("#tombolKirim").addEventListener("click", () => {
    const n = (kir.penerima || []).length;
    $("#hasilKirim").innerHTML = `<div class="pesan pesan--galat">
      <b>TIDAK DIKIRIM — mode demo.</b> ${n} pesan tersusun penuh untuk
      ${kir.kabupaten} dan berhenti di gerbang. Pengiriman sungguhan menuntut
      nomor petugas asli, perjanjian dengan BPBD, dan gerbang berbayar — tiga
      hal yang tidak dimiliki proyek ini dan tidak boleh dipalsukan.</div>`;
  });
}

/* ---------------------------------------------------------------- render */
function render() {
  const h = hitung();
  renderKepala();
  renderKpi(h);
  renderStatus(h);
  renderLedger(h);
  renderTolok();
  isiPilihKab(h);
  sorotPeta();
  if (state.tab === "detail") renderDetail();
  if (state.tab === "simulasi") renderSimulasi();
}

function pilihKabupaten(kode) {
  state.kode = String(kode);
  sorotPeta();
  document.querySelectorAll(".led-baris").forEach((b) => {
    if (b.dataset.kode === state.kode) b.setAttribute("aria-current", "true");
    else b.removeAttribute("aria-current");
  });
  const r = state.data.baris.find((b) => String(b.kode) === state.kode);
  if (r) {
    const [wb] = WARNA_BUKTI[r.tingkat_bukti || "kosong"];
    const sel = [`<b>Indeks</b> ${r.indeks.toFixed(3)}`,
      `<span style="display:inline-block;width:7px;height:7px;border-radius:50%;
        margin-right:5px;vertical-align:middle;background:${WARNA[r.tingkat]}"></span>
       <b>${TINGKAT[r.tingkat].label}</b>`,
      `<b>Hujan 3 hari</b> ${nf(r.hujan_3h)} mm`];
    if (r.satu_dari) sel.push(`<b>Peluang</b> 1 : ${nf(r.satu_dari)}`);
    $("#petaTerpilih").innerHTML =
      `<div style="border-left:4px solid ${WARNA[r.tingkat]};padding-left:.75rem">
        <span class="led-nama">${r.nama}</span>
        <span class="led-prov" style="display:inline">${r.provinsi}</span><br>
        <span class="ket">${sel.join(" &nbsp;·&nbsp; ")}</span></div>
       <p class="ket" style="margin-top:.5rem">Klik wilayah lain pada peta untuk
         mengganti pilihan.</p>`;
  }
  const s = $("#pilihKab");
  if (s && [...s.options].some((o) => o.value === state.kode)) s.value = state.kode;
  if (state.tab === "detail") renderDetail();
}

/* ------------------------------------------------------------------ muat */
async function muat(tgl, mode) {
  try {
    const res = await fetch(`/api/hari?tgl=${tgl}&mode=${mode}`);
    const d = await res.json();
    if (d.galat) {
      $("#statusPesan").innerHTML =
        `<b>${d.galat}</b> ${d.saran || ""}`;
      return;
    }
    state.data = d;
    state.tgl = d.tanggal;
    state.mode = d.mode;
    warnaiPeta();
    render();
  } catch (e) {
    $("#statusPesan").innerHTML =
      `<b>Gagal memuat data.</b> Periksa apakah server masih berjalan.`;
  }
}

/* ---------------------------------------------------------------- kendali */
function hariSignifikan() {
  // Hari terakhir yang tersedia diletakkan paling atas pada mode terkini:
  // itulah satu-satunya alasan mode ini ada. Dua hari musim hujan ditambahkan
  // di bawahnya karena hari terakhir jatuh di musim kemarau dan menghasilkan
  // NOL prioritas -- benar, dan memang perilaku yang diinginkan, tetapi tidak
  // menunjukkan apa pun tentang cara kerja sistem.
  const dasar = [
    ["Hujan nasional terberat", "2024-03-07"],
    ["Hari terkering", "2019-09-11"],
    ["Gempa Palu", "2018-09-28"],
    ["Puncak musim hujan", "2020-01-01"],
  ];
  if (state.mode === "terkini" && INFO_KINI) {
    return [["Hari terakhir tersedia", INFO_KINI.tgl_akhir],
            ["Musim hujan 2026", "2026-01-20"],
            ["Musim hujan 2025", "2025-11-15"]].concat(dasar);
  }
  return dasar;
}

function renderHariDaftar() {
  const box = $("#hariDaftar");
  box.textContent = "";
  for (const [label, tgl] of hariSignifikan()) {
    const b = el("button", null,
      `${label}<small>${tgl}</small>`);
    b.type = "button";
    b.dataset.tgl = tgl;
    if (tgl === state.tgl) b.setAttribute("aria-current", "true");
    b.addEventListener("click", () => {
      state.tgl = tgl;
      $("#tglBebas").value = tgl;
      renderHariDaftar();
      muat(tgl, state.mode);
    });
    box.appendChild(b);
  }
}

function pasangSlider() {
  const s = $("#budget");
  const perbarui = () => {
    state.budget = parseInt(s.value, 10);
    $("#budgetNilai").textContent = state.budget;
    // Isian track digambar dari nilai supaya bagian kiri thumb berwarna biru.
    s.style.setProperty("--isi",
      `${((state.budget - s.min) / (s.max - s.min)) * 100}%`);
    if (state.data) render();
  };
  // `input`, bukan `change`: umpan balik harus berlangsung SELAMA geseran.
  s.addEventListener("input", perbarui);
  perbarui();
}

function pasangSegmen(id, kunci, saat) {
  const box = $(id);
  if (!box) return;
  box.addEventListener("click", (e) => {
    const b = e.target.closest("button");
    if (!b) return;
    box.querySelectorAll("button").forEach((x) =>
      x.setAttribute("aria-checked", String(x === b)));
    saat(b.dataset[kunci]);
  });
}

function pasangTabs() {
  const nav = $(".tabs");
  nav.addEventListener("click", (e) => {
    const b = e.target.closest("button[role=tab]");
    if (!b) return;
    nav.querySelectorAll("button").forEach((x) => {
      const aktif = x === b;
      x.setAttribute("aria-selected", String(aktif));
      document.getElementById(x.getAttribute("aria-controls")).hidden = !aktif;
    });
    state.tab = b.id.replace("t-", "");
    if (state.tab === "detail") renderDetail();
    if (state.tab === "kapasitas") gambarKurva();
    if (state.tab === "simulasi") renderSimulasi();
  });
  // Panah kiri/kanan pada tablist: perilaku yang diharapkan dari sebuah
  // tablist dan yang dicari pembaca layar.
  nav.addEventListener("keydown", (e) => {
    if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
    const t = [...nav.querySelectorAll("button[role=tab]")];
    const i = t.indexOf(document.activeElement);
    if (i < 0) return;
    const j = (i + (e.key === "ArrowRight" ? 1 : t.length - 1)) % t.length;
    t[j].focus();
    t[j].click();
    e.preventDefault();
  });
}

/* ------------------------------------------------------------------ boot */
function boot() {
  bangunPeta();
  state.data = J("data-awal");
  state.tgl = state.data.tanggal;
  state.mode = state.data.mode;

  pasangSlider();
  pasangTabs();
  renderHariDaftar();
  renderTabelKurva();
  renderKontrak();

  pasangSegmen("#segMode", "mode", (m) => {
    state.mode = m;
    const nota = $("#notaMode");
    if (m === "terkini" && INFO_KINI) {
      nota.className = "nota nota--awas";
      nota.innerHTML = `<div class="nota-atas">
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none"
          stroke="currentColor" stroke-width="2" stroke-linecap="round"
          stroke-linejoin="round"><use href="#i-awas"/></svg>
        <b>Mode terkini — EKSPERIMENTAL</b></div>
        Hujan s.d. <b>${INFO_KINI.tgl_akhir}</b><br>
        Sumber: ${INFO_KINI.sumber}<br>
        Diunduh: ${String(INFO_KINI.diunduh).slice(0, 16).replace("T", " ")}<br>
        Arsip tervalidasi berakhir ${INFO_KINI.batas_arsip}; hari sesudahnya
        memakai sumber yang sama tetapi <b>belum tervalidasi terhadap
        distribusi latih</b>.`;
      $("#tglBebas").max = INFO_KINI.tgl_akhir;
    } else {
      nota.className = "nota";
      nota.innerHTML = `<div class="nota-atas">
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none"
          stroke="currentColor" stroke-width="2" stroke-linecap="round"
          stroke-linejoin="round"><use href="#i-info"/></svg>
        <b>Mode arsip — tervalidasi</b></div>
        Hujan memakai arsip analisis ECMWF IFS 2018–2024. Ini mode acuan yang
        seluruh angkanya divalidasi.`;
    }
    renderHariDaftar();
    simulasiUntuk = null;
    muat(state.tgl, state.mode);
  });

  pasangSegmen("#segTgl", "tglmode", (t) => {
    state.tglMode = t;
    $("#hariDaftar").hidden = t !== "signifikan";
    $("#tglBebas").hidden = t !== "bebas";
  });

  $("#tglBebas").addEventListener("change", (e) => {
    if (!e.target.value) return;
    state.tgl = e.target.value;
    renderHariDaftar();
    simulasiUntuk = null;
    muat(state.tgl, state.mode);
  });

  warnaiPeta();
  render();
}

document.addEventListener("DOMContentLoaded", boot);
