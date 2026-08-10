# -*- coding: utf-8 -*-
"""Membangun PDF makalah bergaya NeurIPS 2015 dari berkas markdown.

Panitia meminta format NeurIPS 2015, maksimum 12 halaman, dikumpulkan sebagai
PDF. Mesin ini tidak punya LaTeX maupun pandoc, jadi jalurnya markdown -> .docx
(python-docx, geometri NeurIPS ditiru persis) -> PDF (Word COM). Yang ditiru:
kertas Letter, blok teks 5,5 x 9 inci, Times 10 pt, judul 17 pt, tajuk bagian
12 pt tebal, abstrak menjorok di kedua sisi.

Dua hal yang tidak dapat dibawa markdown ke PDF ditangani khusus:
diagram mermaid diganti gambar hasil skrip/gambar1_arsitektur.py, dan seluruh
bagian "CATATAN KERJA" dipotong -- bagian itu catatan tim, bukan makalah.

    python skrip/bangun_pdf_neurips.py            # docx + pdf + hitung halaman
    python skrip/bangun_pdf_neurips.py --docx     # berhenti di docx
"""
import os
import re
import sys

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

HERE = os.path.dirname(os.path.abspath(__file__))
# Akar dicari dengan menaiki direktori sampai menemukan paper/, bukan dengan
# satu ".." tetap. Skrip ini pernah berada di skrip/ lalu dipindah ke
# dump/skrip-paper-tools/, dan ".." diam-diam menunjuk dump/ sebagai akar.
AKAR = HERE
while not os.path.isdir(os.path.join(AKAR, "paper")):
    _naik = os.path.dirname(AKAR)
    if _naik == AKAR:
        raise SystemExit(f"Akar proyek tidak ditemukan di atas {HERE}: "
                         "tidak ada direktori paper/.")
    AKAR = _naik
SUMBER = os.path.join(AKAR, "paper", "cupuu_Paper_Semifinal.md")
DOCX = os.path.join(AKAR, "paper", "cupuu_Paper_Semifinal.docx")
PDF = os.path.join(AKAR, "paper", "cupuu_Paper_Semifinal.pdf")
GAMBAR1 = os.path.join(AKAR, "hasil", "gambar1_arsitektur.png")

# Geometri nips_2015.sty: textwidth 5.5in, textheight 9in, kertas Letter.
LEBAR_TEKS = 5.5
FONT = "Times New Roman"
PT_BADAN = 10
PT_TABEL = 7.2
PT_KAPSI = 8.5
PT_RUJUKAN = 7.9

# Tuas kerapatan. Batas 12 halaman dikejar dari sini dulu -- memampatkan jarak
# antarparagraf tidak menghilangkan satu kalimat pun, sedangkan memotong isi
# menghilangkan argumen. Ukuran huruf badan sengaja TIDAK ikut dikecilkan:
# 10 pt adalah bagian dari format yang diminta panitia, bukan tuas.
SPASI_PARAGRAF = 1.6      # pt sesudah paragraf badan
SPASI_TAJUK = (5.5, 3)      # pt sebelum tajuk (bagian, subbagian)
SPASI_SESUDAH_TAJUK = 1.5
LEBAR_GAMBAR1 = 3.3      # inci; diagram arsitektur
LEBAR_GAMBAR2 = 4.2      # inci; kurva recall vs beban
SPASI_TABEL = 3           # pt sesudah tabel

BATAS_MARKDOWN = "# ⚠️ CATATAN KERJA"

# Bagian yang dikeluarkan dari PDF demi batas 12 halaman. Markdown sengaja
# dibiarkan utuh: memotong di sini membuat setiap pemangkasan terlihat, dapat
# dibatalkan dengan menghapus satu baris, dan tidak menghilangkan tulisan yang
# sudah dikerjakan. Tulis persis seperti tajuknya di markdown.
POTONG_BAGIAN = [
    "Lampiran B — Detail Eksperimen Baseline",
    "Lampiran A — Contoh Keluaran Peringatan LLM",
]


# --------------------------------------------------------------------- utilitas
def _xml(tag, **atribut):
    el = OxmlElement(tag)
    for k, v in atribut.items():
        el.set(qn(f"w:{k}"), str(v))
    return el


def garis_sel(sel, sisi, ukuran):
    """Garis horizontal ala booktabs. ukuran dalam 1/8 pt."""
    tcPr = sel._tc.get_or_add_tcPr()
    borders = tcPr.find(qn("w:tcBorders"))
    if borders is None:
        borders = _xml("w:tcBorders")
        tcPr.append(borders)
    lama = borders.find(qn(f"w:{sisi}"))
    if lama is not None:
        borders.remove(lama)
    borders.append(_xml(f"w:{sisi}", val="single", sz=ukuran,
                        space=0, color="000000"))


def kepala_berulang(tabel):
    """Ulang baris kepala di tiap halaman, dan larang baris terbelah.

    Tanpa ini sebuah tabel yang jatuh di batas halaman meninggalkan kepalanya
    di halaman sebelumnya -- pembaca melihat deretan angka tanpa nama kolom,
    dan itu terjadi pada Tabel 1 sebelum kontrol ini ada.
    """
    for i, baris in enumerate(tabel.rows):
        trPr = baris._tr.get_or_add_trPr()
        trPr.append(_xml("w:cantSplit"))
        if i == 0:
            trPr.append(_xml("w:tblHeader"))


def rapatkan_sel(tabel, atas=1, bawah=1, kiri=4, kanan=4):
    """Kurangi padding sel; tabel NeurIPS rapat, bukan lapang."""
    tblPr = tabel._tbl.tblPr
    mar = _xml("w:tblCellMar")
    for sisi, nilai in (("top", atas), ("bottom", bawah),
                        ("left", kiri), ("right", kanan)):
        mar.append(_xml(f"w:{sisi}", w=nilai * 20, type="dxa"))
    tblPr.append(mar)


def jaga_bersama(p):
    """Cegah tajuk terdampar sendirian di kaki halaman."""
    p.paragraph_format.keep_with_next = True


# ------------------------------------------------------------- format inline
PENANDA = "\x00"
POLA_INLINE = re.compile(r"(\*\*.+?\*\*|\*[^*\n]+?\*|`[^`\n]+?`)")


def potongan(teks):
    """-> [(teks, {bold/italic/mono})]"""
    teks = teks.replace(r"\*", PENANDA).replace(r"\|", "|")
    hasil = []
    for bagian in POLA_INLINE.split(teks):
        if not bagian:
            continue
        if bagian.startswith("**") and bagian.endswith("**") and len(bagian) > 4:
            hasil.append((bagian[2:-2], {"bold": True}))
        elif bagian.startswith("`") and bagian.endswith("`") and len(bagian) > 2:
            hasil.append((bagian[1:-1], {"mono": True}))
        elif bagian.startswith("*") and bagian.endswith("*") and len(bagian) > 2:
            hasil.append((bagian[1:-1], {"italic": True}))
        else:
            hasil.append((bagian, {}))
    return [(t.replace(PENANDA, "*"), f) for t, f in hasil if t]


def tulis(p, teks, ukuran=PT_BADAN, tebal=False, miring=False, warna=None):
    for isi, fmt in potongan(teks):
        r = p.add_run(isi)
        r.font.name = "Consolas" if fmt.get("mono") else FONT
        r.font.size = Pt(ukuran * (0.92 if fmt.get("mono") else 1))
        r.bold = tebal or fmt.get("bold", False)
        r.italic = miring or fmt.get("italic", False)
        if warna:
            r.font.color.rgb = warna
    return p


# ------------------------------------------------------------------- pembaca
def blok_markdown(baris):
    """Pecah markdown jadi blok bertipe. Generator (jenis, muatan)."""
    i, n = 0, len(baris)
    while i < n:
        s = baris[i]
        t = s.strip()

        if not t:
            i += 1
            continue

        if t.startswith(BATAS_MARKDOWN):
            return

        if t.startswith("```"):
            j = i + 1
            isi = []
            while j < n and not baris[j].strip().startswith("```"):
                isi.append(baris[j])
                j += 1
            yield ("kode", (t[3:].strip(), "\n".join(isi)))
            i = j + 1
            continue

        if re.fullmatch(r"-{3,}", t):
            yield ("garis", None)
            i += 1
            continue

        if t.startswith("#"):
            level = len(t) - len(t.lstrip("#"))
            yield ("tajuk", (level, t.lstrip("#").strip()))
            i += 1
            continue

        m = re.fullmatch(r"!\[(.*?)\]\((.+?)\)", t)
        if m:
            yield ("gambar", m.group(2))
            i += 1
            continue

        if t.startswith("|") and i + 1 < n and re.match(r"^\|[\s:|-]+\|$",
                                                        baris[i + 1].strip()):
            rows = []
            j = i
            while j < n and baris[j].strip().startswith("|"):
                rows.append(baris[j].strip())
                j += 1
            pisah = [[c.strip() for c in r.strip("|").split("|")] for r in rows]
            yield ("tabel", [pisah[0]] + pisah[2:])
            i = j
            continue

        if t.startswith(">"):
            isi = []
            while i < n and baris[i].strip().startswith(">"):
                isi.append(baris[i].strip().lstrip(">").strip())
                i += 1
            yield ("kutipan", " ".join(x for x in isi if x))
            continue

        m = re.match(r"^(\s*)([-*]|\d+\.)\s+(.*)", s)
        if m:
            butir = []
            while i < n:
                mm = re.match(r"^(\s*)([-*]|\d+\.)\s+(.*)", baris[i])
                if not mm:
                    if baris[i].strip() and baris[i].startswith("  "):
                        butir[-1] = (butir[-1][0], butir[-1][1] + " " +
                                     baris[i].strip())
                        i += 1
                        continue
                    break
                bernomor = bool(re.match(r"\d+\.", mm.group(2)))
                butir.append((bernomor, mm.group(3).strip()))
                i += 1
            yield ("daftar", butir)
            continue

        # paragraf: kumpulkan sampai baris kosong / blok lain
        isi = []
        while i < n and baris[i].strip() and not re.match(
                r"^\s*(#|\||>|```|!\[|[-*]\s|\d+\.\s|-{3,}$)", baris[i]):
            isi.append(baris[i].strip())
            i += 1
        if isi:
            yield ("paragraf", " ".join(isi))
        else:
            i += 1


# ------------------------------------------------------------------ penyusun
def siapkan_dokumen():
    doc = Document()
    s = doc.sections[0]
    s.page_width, s.page_height = Inches(8.5), Inches(11)
    s.top_margin, s.bottom_margin = Inches(1.0), Inches(1.0)
    s.left_margin = s.right_margin = Inches(1.5)

    normal = doc.styles["Normal"]
    normal.font.name = FONT
    normal.font.size = Pt(PT_BADAN)
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    pf = normal.paragraph_format
    pf.space_before, pf.space_after = Pt(0), Pt(SPASI_PARAGRAF)
    pf.line_spacing = 1.0
    pf.widow_control = True
    return doc


def blok_judul(doc, judul, penulis, afiliasi, surel):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(10)
    r = p.add_run(judul)
    r.font.name, r.font.size, r.bold = FONT, Pt(15), True

    for teks, ukuran, tebal, sesudah in (
            (penulis, 11, True, 2), (afiliasi, 10, False, 1),
            (surel, 10, False, 12)):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(sesudah)
        tulis(p, teks, ukuran=ukuran, tebal=tebal)


def blok_abstrak(doc, teks):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(3)
    r = p.add_run("Abstract")
    r.font.name, r.font.size, r.bold = FONT, Pt(12), True

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pf = p.paragraph_format
    pf.left_indent = pf.right_indent = Inches(0.4)
    pf.space_after = Pt(9)
    tulis(p, teks, ukuran=9.5)


def tambah_tabel(doc, data):
    kolom = max(len(r) for r in data)
    data = [r + [""] * (kolom - len(r)) for r in data]
    tabel = doc.add_table(rows=len(data), cols=kolom)
    tabel.alignment = WD_TABLE_ALIGNMENT.CENTER
    tabel.autofit = False
    rapatkan_sel(tabel)
    kepala_berulang(tabel)

    # Lebar kolom sebanding panjang isi, tetapi tiap kolom dijamin cukup untuk
    # kata terpanjangnya. Tanpa jaminan itu kolom pendek seperti "~ (mendatang)"
    # dipepet sampai satu kata pecah ke tiga baris dan barisnya jadi tinggi.
    bobot, lantai = [], []
    for c in range(kolom):
        isi_kolom = [re.sub(r"[*`\\]", "", data[r][c]) for r in range(len(data))]
        bobot.append(max(len(t) for t in isi_kolom) ** 0.7)
        kata = max((len(w) for t in isi_kolom for w in t.split()), default=4)
        lantai.append(min(1.5, max(0.40, kata * 0.055)))

    total = sum(bobot)
    lebar = [LEBAR_TEKS * b / total for b in bobot]
    # Naikkan yang di bawah lantai, lalu susutkan sisanya agar totalnya tetap.
    kurang = sum(max(0.0, f - w) for w, f in zip(lebar, lantai))
    if kurang > 0:
        longgar = [max(0.0, w - f) for w, f in zip(lebar, lantai)]
        jumlah_longgar = sum(longgar)
        for i in range(kolom):
            if lebar[i] < lantai[i]:
                lebar[i] = lantai[i]
            elif jumlah_longgar > 0:
                lebar[i] -= kurang * longgar[i] / jumlah_longgar
    skala = LEBAR_TEKS / sum(lebar)
    lebar = [w * skala for w in lebar]

    for r, baris in enumerate(data):
        for c, isi in enumerate(baris):
            sel = tabel.cell(r, c)
            sel.width = Inches(lebar[c])
            p = sel.paragraphs[0]
            p.paragraph_format.space_before = Pt(0.8)
            p.paragraph_format.space_after = Pt(0.8)
            p.paragraph_format.line_spacing = 0.94
            tulis(p, isi, ukuran=PT_TABEL, tebal=(r == 0))
            if r == 0:
                garis_sel(sel, "top", 10)
                garis_sel(sel, "bottom", 5)
            if r == len(data) - 1:
                garis_sel(sel, "bottom", 10)
    doc.add_paragraph().paragraph_format.space_after = Pt(SPASI_TABEL)
    return tabel


def tambah_gambar(doc, jalur, lebar=None):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(2)
    p.add_run().add_picture(jalur, width=Inches(lebar or LEBAR_GAMBAR2))


def bangun_docx(md):
    baris = md.split("\n")
    doc = siapkan_dokumen()

    # Blok judul dibaca dari baris mentah, bukan lewat pemecah blok: afiliasi
    # dan surel ditulis pada dua baris berturutan tanpa baris kosong, dan
    # pemecah blok akan menggabungkannya jadi satu paragraf.
    batas = next(i for i, b in enumerate(baris) if re.fullmatch(r"-{3,}", b.strip()))
    kepala = [b.strip() for b in baris[:batas] if b.strip()]
    judul = kepala[0].lstrip("#").strip()
    blok_judul(doc, judul, *(kepala[1:4] + [""] * 3)[:3])

    sisa = list(blok_markdown(baris[batas + 1:]))

    dalam_abstrak = False
    lewati_sampai_tajuk = None
    for idx, (jenis, muatan) in enumerate(sisa):
        # Pembuangan bagian berlaku sampai tajuk berikutnya yang setara atau
        # lebih tinggi, supaya subbagian di dalamnya ikut terbuang.
        if lewati_sampai_tajuk is not None:
            if jenis == "tajuk" and muatan[0] <= lewati_sampai_tajuk:
                lewati_sampai_tajuk = None
            else:
                continue

        if jenis == "garis":
            continue

        if jenis == "tajuk":
            level, teks = muatan
            if teks in POTONG_BAGIAN:
                lewati_sampai_tajuk = level
                continue
            if teks.lower() == "abstract":
                dalam_abstrak = True
                continue
            dalam_abstrak = False
            p = doc.add_paragraph()
            pf = p.paragraph_format
            pf.space_before = Pt(SPASI_TAJUK[0] if level <= 2 else SPASI_TAJUK[1])
            pf.space_after = Pt(SPASI_SESUDAH_TAJUK)
            r = p.add_run(teks)
            r.font.name = FONT
            r.font.size = Pt(11.5 if level <= 2 else 10)
            r.bold = True
            jaga_bersama(p)
            continue

        if dalam_abstrak and jenis == "paragraf":
            blok_abstrak(doc, muatan)
            dalam_abstrak = False
            continue

        if jenis == "kode":
            bahasa, isi = muatan
            if bahasa == "mermaid" and os.path.exists(GAMBAR1):
                tambah_gambar(doc, GAMBAR1, lebar=LEBAR_GAMBAR1)
            else:
                p = doc.add_paragraph()
                r = p.add_run(isi)
                r.font.name, r.font.size = "Consolas", Pt(8)
            continue

        if jenis == "gambar":
            jalur = os.path.normpath(os.path.join(AKAR, "paper", muatan))
            if os.path.exists(jalur):
                tambah_gambar(doc, jalur, lebar=4.05)
            continue

        if jenis == "tabel":
            tambah_tabel(doc, muatan)
            continue

        if jenis == "kutipan":
            p = doc.add_paragraph()
            pf = p.paragraph_format
            pf.left_indent = pf.right_indent = Inches(0.3)
            pf.space_before = pf.space_after = Pt(4)
            tulis(p, muatan, ukuran=9.5)
            continue

        if jenis == "daftar":
            for bernomor, isi in muatan:
                p = doc.add_paragraph(
                    style="List Number" if bernomor else "List Bullet")
                pf = p.paragraph_format
                pf.left_indent, pf.first_line_indent = Inches(0.25), Inches(-0.15)
                pf.space_before, pf.space_after = Pt(0), Pt(1.5)
                pf.line_spacing = 1.0
                tulis(p, isi, ukuran=9.5)
            continue

        if jenis == "paragraf":
            teks = muatan
            kapsi = re.match(r"^\*\*(Gambar|Tabel)\s", teks)
            rujukan = re.match(r"^\[\d+\]\s", teks)
            # Blok ⟨ISI: ...⟩ adalah perancah untuk tim, bukan isi makalah.
            # Dibiarkan tampil supaya tidak terlupa, tetapi dikecilkan dan
            # diwarnai agar jelas bahwa ia harus hilang sebelum dikumpulkan.
            perancah = "⟨ISI" in teks
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            pf = p.paragraph_format
            if perancah:
                pf.left_indent = pf.right_indent = Inches(0.2)
                pf.space_before, pf.space_after = Pt(2), Pt(2)
                tulis(p, teks, ukuran=7.5, warna=RGBColor(0xB9, 0x1C, 0x1C))
            elif kapsi:
                pf.space_before, pf.space_after = Pt(1), Pt(4)
                pf.left_indent = pf.right_indent = Inches(0.15)
                tulis(p, teks, ukuran=PT_KAPSI)
                jaga_bersama(p)
            elif rujukan:
                pf.left_indent, pf.first_line_indent = Inches(0.22), Inches(-0.22)
                pf.space_after = Pt(0.8)
                tulis(p, teks, ukuran=PT_RUJUKAN)
            else:
                tulis(p, teks)
            continue

    doc.save(DOCX)
    return DOCX


# ------------------------------------------------------------------ ke PDF
def ke_pdf(docx):
    import win32com.client
    word = win32com.client.DispatchEx("Word.Application")
    word.Visible = False
    try:
        d = word.Documents.Open(os.path.abspath(docx), ReadOnly=0)
        d.SaveAs(os.path.abspath(PDF), FileFormat=17)
        halaman = d.ComputeStatistics(2)   # wdStatisticPages
        d.Close(False)
        return PDF, halaman
    finally:
        word.Quit()


def main():
    if not os.path.exists(GAMBAR1):
        print("! hasil/gambar1_arsitektur.png belum ada — jalankan dulu "
              "skrip/gambar1_arsitektur.py; diagram akan dilewati.")

    md = open(SUMBER, encoding="utf-8").read()
    docx = bangun_docx(md)
    print("docx:", docx)

    if "--docx" in sys.argv:
        return

    pdf, halaman = ke_pdf(docx)
    print("pdf :", pdf)
    print(f"\nJUMLAH HALAMAN: {halaman}  (batas panitia: 12)")
    if halaman > 12:
        print(f"  ! LEBIH {halaman - 12} HALAMAN. Kandidat pemangkasan ada di "
              f"catatan kerja makalah.")
    else:
        print(f"  OK — sisa ruang {12 - halaman} halaman.")


if __name__ == "__main__":
    main()
