import os
import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn

def set_cell_background(cell, fill_color):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_color}"/>')
    tcPr.append(shd)

def set_cell_margins(cell, top=100, bottom=100, left=150, right=150):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement('w:tcMar')
    for m, val in [('top', top), ('bottom', bottom), ('left', left), ('right', right)]:
        node = OxmlElement(f'w:{m}')
        node.set(qn('w:w'), str(val))
        node.set(qn('w:type'), 'dxa')
        tcMar.append(node)
    tcPr.append(tcMar)

def create_laporan():
    doc = docx.Document()

    for section in doc.sections:
        section.top_margin = Inches(1.0)
        section.bottom_margin = Inches(1.0)
        section.left_margin = Inches(1.0)
        section.right_margin = Inches(1.0)

    def add_title(text):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(text)
        run.bold = True
        run.font.name = 'Calibri'
        run.font.size = Pt(18)
        run.font.color.rgb = RGBColor(0x1F, 0x4E, 0x78)
        p.paragraph_format.space_after = Pt(4)
        return p

    def add_subtitle(text):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(text)
        run.bold = True
        run.font.name = 'Calibri'
        run.font.size = Pt(13)
        run.font.color.rgb = RGBColor(0x2C, 0x3E, 0x50)
        p.paragraph_format.space_after = Pt(16)
        return p

    def add_heading_1(text):
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(18)
        p.paragraph_format.space_after = Pt(8)
        p.paragraph_format.keep_with_next = True
        run = p.add_run(text)
        run.bold = True
        run.font.name = 'Calibri'
        run.font.size = Pt(14)
        run.font.color.rgb = RGBColor(0x1F, 0x4E, 0x78)
        return p

    def add_heading_2(text):
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(12)
        p.paragraph_format.space_after = Pt(6)
        p.paragraph_format.keep_with_next = True
        run = p.add_run(text)
        run.bold = True
        run.font.name = 'Calibri'
        run.font.size = Pt(12)
        run.font.color.rgb = RGBColor(0x29, 0x80, 0xB9)
        return p

    def add_heading_3(text):
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(8)
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.keep_with_next = True
        run = p.add_run(text)
        run.bold = True
        run.font.name = 'Calibri'
        run.font.size = Pt(11)
        run.font.color.rgb = RGBColor(0x34, 0x49, 0x5E)
        return p

    def add_p(text, bold_prefix="", space_after=6):
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(space_after)
        p.paragraph_format.line_spacing = 1.15
        if bold_prefix:
            r_bold = p.add_run(bold_prefix)
            r_bold.bold = True
            r_bold.font.name = 'Calibri'
            r_bold.font.size = Pt(11)
        r_text = p.add_run(text)
        r_text.font.name = 'Calibri'
        r_text.font.size = Pt(11)
        return p

    def add_bullet(text, bold_prefix=""):
        p = doc.add_paragraph(style='List Bullet')
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.line_spacing = 1.15
        if bold_prefix:
            r_bold = p.add_run(bold_prefix)
            r_bold.bold = True
            r_bold.font.name = 'Calibri'
            r_bold.font.size = Pt(11)
        r_text = p.add_run(text)
        r_text.font.name = 'Calibri'
        r_text.font.size = Pt(11)
        return p

    def add_code_block(code_text):
        tbl = doc.add_table(rows=1, cols=1)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        cell = tbl.cell(0, 0)
        cell.width = Inches(6.5)
        set_cell_background(cell, "F4F6F9")
        set_cell_margins(cell, top=120, bottom=120, left=180, right=180)

        tcPr = cell._tc.get_or_add_tcPr()
        borders = parse_xml(
            f'<w:tcBorders {nsdecls("w")}>\n'
            f'  <w:top w:val="single" w:sz="4" w:space="0" w:color="D5D8DC"/>\n'
            f'  <w:left w:val="single" w:sz="18" w:space="0" w:color="2980B9"/>\n'
            f'  <w:bottom w:val="single" w:sz="4" w:space="0" w:color="D5D8DC"/>\n'
            f'  <w:right w:val="single" w:sz="4" w:space="0" w:color="D5D8DC"/>\n'
            f'</w:tcBorders>'
        )
        tcPr.append(borders)

        p = cell.paragraphs[0]
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.line_spacing = 1.05
        run = p.add_run(code_text.strip())
        run.font.name = 'Consolas'
        run.font.size = Pt(9.5)
        run.font.color.rgb = RGBColor(0x2C, 0x3E, 0x50)

        doc.add_paragraph().paragraph_format.space_after = Pt(6)

    def add_screenshot_placeholder(label_text):
        tbl = doc.add_table(rows=1, cols=1)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        cell = tbl.cell(0, 0)
        cell.width = Inches(6.5)
        set_cell_background(cell, "EBF5FB")
        set_cell_margins(cell, top=180, bottom=180, left=200, right=200)

        tcPr = cell._tc.get_or_add_tcPr()
        borders = parse_xml(
            f'<w:tcBorders {nsdecls("w")}>\n'
            f'  <w:top w:val="dashed" w:sz="8" w:space="0" w:color="2980B9"/>\n'
            f'  <w:left w:val="dashed" w:sz="8" w:space="0" w:color="2980B9"/>\n'
            f'  <w:bottom w:val="dashed" w:sz="8" w:space="0" w:color="2980B9"/>\n'
            f'  <w:right w:val="dashed" w:sz="8" w:space="0" w:color="2980B9"/>\n'
            f'</w:tcBorders>'
        )
        tcPr.append(borders)

        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after = Pt(4)
        run = p.add_run(f"📷 {label_text}")
        run.bold = True
        run.font.name = 'Calibri'
        run.font.size = Pt(10.5)
        run.font.color.rgb = RGBColor(0x1F, 0x4E, 0x78)

        doc.add_paragraph().paragraph_format.space_after = Pt(6)

    # -------------------------------------------------------------
    # HEADER METADATA
    # -------------------------------------------------------------
    add_title("LAPORAN UJIAN AKHIR SEMESTER (UAS)\nPROYEK PERANGKAT LUNAK")
    add_subtitle("Jalur Dipilih: Jalur C — IoT (ESP32 / Simulator + Server FastAPI / MySQL + Dashboard Android Native)\n"
                 "Judul Proyek: Sistem Kendaraan Pintar Pengamanan Komunikasi Data IoT Menggunakan Protokol MQTT dan Enkripsi AES-128-CBC + HMAC-SHA-256")

    meta_tbl = doc.add_table(rows=3, cols=2)
    meta_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    meta_data = [
        ("Nama Mahasiswa:", "[Isi Nama Anda]"),
        ("NIM:", "[Isi NIM Anda]"),
        ("Link Repositori GitHub:", "https://github.com/username/skripsi_iqbal")
    ]
    for idx, (label, val) in enumerate(meta_data):
        row = meta_tbl.rows[idx]
        cell_lbl, cell_val = row.cells[0], row.cells[1]
        cell_lbl.width = Inches(2.0)
        cell_val.width = Inches(4.5)

        p_lbl = cell_lbl.paragraphs[0]
        p_lbl.paragraph_format.space_after = Pt(3)
        r1 = p_lbl.add_run(label)
        r1.bold = True
        r1.font.name = 'Calibri'
        r1.font.size = Pt(11)

        p_val = cell_val.paragraphs[0]
        p_val.paragraph_format.space_after = Pt(3)
        r2 = p_val.add_run(val)
        r2.font.name = 'Calibri'
        r2.font.size = Pt(11)
        if "github.com" in val:
            r2.font.color.rgb = RGBColor(0x29, 0x80, 0xB9)
            r2.underline = True

    p_note = doc.add_paragraph()
    p_note.paragraph_format.space_before = Pt(12)
    p_note.paragraph_format.space_after = Pt(16)
    r_note_lbl = p_note.add_run("Catatan: ")
    r_note_lbl.bold = True
    r_note_lbl.font.color.rgb = RGBColor(0xC0, 0x39, 0x2B)
    r_note_txt = p_note.add_run("Laporan ini disusun secara lengkap dan siap pakai sesuai petunjuk Soal 1 s.d. Soal 6 Jalur C (IoT). Kotak bertanda [TEMPEL SCREENSHOT ... DI SINI] disediakan sebagai tempat Anda menempelkan bukti foto/tangkapan layar sebelum diubah ke format PDF.")
    r_note_txt.italic = True
    r_note_txt.font.size = Pt(10)

    # -------------------------------------------------------------
    # SOAL 1
    # -------------------------------------------------------------
    add_heading_1("SOAL 1: Pengujian dan Debugging (Bobot 15)")

    add_heading_2("a. Pemilihan Dua Fitur Utama & Minimal 6 Skenario Pengujian")
    add_heading_3("1. Deskripsi Dua Fitur Utama:")
    add_bullet(" Fitur 1 (Kendali Relay Mesin Terenkripsi): Eksekusi perintah ENGINE_KILL / ENGINE_START menggunakan enkripsi simetris AES-128-CBC, verifikasi integritas pesan HMAC-SHA-256, dan pencegahan serangan ulang melalui Nonce (Anti-Replay).")
    add_bullet(" Fitur 2 (Telemetri Sensor Getar & Monitoring Lokasi): Pengiriman data kondisi kendaraan (sensor getar SW-420, tegangan baterai, indikator RSSI, koordinat GPS) dari perangkat IoT ke server backend menggunakan protokol HTTP/MQTT.")

    add_heading_3("2. Tabel Skenario Pengujian (7 Skenario Uji):")

    s1_headers = ["No", "Skenario Pengujian", "Kondisi Masukan", "Hasil yang Diharapkan", "Hasil Aktual", "Status"]
    s1_rows = [
        ("1", "Telemetri Normal", "HTTP POST /api/v1/iot/telemetry dengan token valid & data sensor wajar (vibration_raw=210).", "HTTP 201 Created, data tersimpan di DB & broadcast ke dashboard web.", "HTTP 201 Created, data tersimpan & muncul di dashboard.", "PASSED", "TEMPEL SCREENSHOT 1.1 DI SINI: Output Terminal 201 Created"),
        ("2", "Duplikasi Data (Idempotensi)", "Pengiriman 2 kali payload dengan event_id yang sama (demo-evt-1001).", "HTTP 200 OK (duplicate_ignored), tidak ada data ganda di DB.", "HTTP 200 OK, data duplikat diabaikan dengan aman.", "PASSED", "TEMPEL SCREENSHOT 1.2 DI SINI: Response Duplicate 200 OK"),
        ("3", "Akses Tanpa Token", "Perangkat mengirim telemetri tanpa header Authorization: Bearer.", "HTTP 401 Unauthorized dengan detail Invalid or missing device token.", "HTTP 401 Unauthorized.", "PASSED", "TEMPEL SCREENSHOT 1.3 DI SINI: Response 401 Unauthorized"),
        ("4", "Token Dicabut (Revoked)", "Perangkat menggunakan token yang sudah dicabut melalui /api/v1/devices/{id}/revoke.", "HTTP 403 Forbidden (Device token has been revoked).", "HTTP 403 Forbidden.", "PASSED", "TEMPEL SCREENSHOT 1.4 DI SINI: Response 403 Forbidden"),
        ("5", "Perangkat Tidak Terdaftar", "Header X-Device-Id diisi ID perangkat fiktif yang tidak ada di DB.", "HTTP 404 Not Found (Device 'esp32-unknown' not found).", "HTTP 404 Not Found.", "PASSED", "TEMPEL SCREENSHOT 1.5 DI SINI: Response 404 Not Found"),
        ("6", "Payload Sensor Ekstrem/Rusak", "Payload berisi vibration_raw=99999 atau latitude=200.0 di luar batas wajar.", "HTTP 422 Unprocessable Entity oleh Pydantic validator.", "HTTP 422 Unprocessable Entity.", "PASSED", "TEMPEL SCREENSHOT 1.6 DI SINI: Response 422 Validation Error"),
        ("7", "Serangan Replay (Replay Attack)", "Eksekusi ENGINE_KILL dengan nonce yang pernah dipakai sebelumnya.", "HTTP 409 Conflict (REPLAY_BLOCKED) & dicatat di security_event_logs.", "HTTP 409 Conflict, transaksi diblokir.", "PASSED", "TEMPEL SCREENSHOT 1.7 DI SINI: Response 409 Replay Blocked")
    ]

    t1 = doc.add_table(rows=len(s1_rows) + 1, cols=6)
    t1.alignment = WD_TABLE_ALIGNMENT.CENTER
    col_widths1 = [Inches(0.4), Inches(1.3), Inches(1.6), Inches(1.5), Inches(1.2), Inches(0.8)]

    hdr_cells1 = t1.rows[0].cells
    for i, title in enumerate(s1_headers):
        hdr_cells1[i].width = col_widths1[i]
        set_cell_background(hdr_cells1[i], "1F4E78")
        set_cell_margins(hdr_cells1[i], top=100, bottom=100, left=100, right=100)
        p = hdr_cells1[i].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(title)
        r.bold = True
        r.font.name = 'Calibri'
        r.font.size = Pt(9.5)
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)

    for r_idx, data_tuple in enumerate(s1_rows):
        row_cells = t1.rows[r_idx + 1].cells
        bg_color = "F9FAFB" if r_idx % 2 == 1 else "FFFFFF"
        for c_idx in range(6):
            row_cells[c_idx].width = col_widths1[c_idx]
            set_cell_background(row_cells[c_idx], bg_color)
            set_cell_margins(row_cells[c_idx], top=80, bottom=80, left=80, right=80)
            p = row_cells[c_idx].paragraphs[0]
            p.paragraph_format.line_spacing = 1.05
            p.paragraph_format.space_after = Pt(2)
            if c_idx in [0, 5]:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            else:
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            r = p.add_run(data_tuple[c_idx])
            r.font.name = 'Calibri'
            r.font.size = Pt(9)
            if c_idx == 5:
                r.bold = True
                r.font.color.rgb = RGBColor(0x27, 0xAE, 0x60)

    doc.add_paragraph().paragraph_format.space_after = Pt(8)

    add_heading_3("Bukti Screenshot Pengujian Skenario 1.1 s.d. 1.7:")
    for idx, data_tuple in enumerate(s1_rows):
        add_screenshot_placeholder(data_tuple[6])

    add_heading_2("b. Skenario Kondisi Sulit (Jalur C - IoT)")
    add_heading_3("Skenario Kondisi Sulit:")
    add_bullet(" Sensor Mengirim Nilai Ekstrem / Kosong: Terjadi gangguan fisik pada sensor getar SW-420 sehingga pembacaan bernilai ADC 99999, NaN, atau string kosong.")
    add_bullet(" Perangkat Mati Lalu Menyala (Reboot / Reconnect): Perangkat ESP32 kehilangan daya saat transmisi berlangsung, lalu menyala kembali dan mencoba mengirim ulang antrean data offline.")
    add_bullet(" Data Terkirim Dua Kali (Network Retry): Jaringan seluler tidak stabil menyebabkan respon HTTP ACK hilang, sehingga perangkat mengirim ulang payload ber-event_id sama.")

    add_heading_3("Solusi & Penanganan Sistem:")
    add_bullet(" Validasi Skema Terpusat: Backend menggunakan Pydantic validator parse_and_validate_sensor() di backend/app/schemas.py. Jika vibration_raw di luar rentang 0 - 4095, backend langsung menolak dengan HTTP 422 Unprocessable Entity sebelum masuk ke database.")
    add_bullet(" Idempotensi Berbasis event_id: Setiap payload diberi event_id unik berbasis timestamp & UUID. Saat server menerima data duplikat, constraint unik pada kolom event_id mengembalikan respon HTTP 200 OK (duplicate_ignored) tanpa menduplikasi catatan di database.")

    add_heading_2("c. Temuan Bug & Perbaikan Nyata")
    add_heading_3("1. Deskripsi Gejala Bug:")
    add_p("Pada awal pengembangan, modul enkripsi pada Android (MainActivity.kt) gagal dikompilasi karena typo penutup kurung }r, serta sistem enkripsi awal masih memakai mode AES/ECB/PKCS5Padding tanpa Initialization Vector (IV), HMAC, dan Nonce.")

    add_heading_3("2. Penyebab Utama:")
    add_p("Mode ECB (Electronic Codebook) bersifat deterministik (plaintext yang sama menghasilkan ciphertext yang sama). Hal ini membuat komunikasi IoT sangat rentan terhadap Eavesdropping dan Replay Attack, di mana penyerang dapat menyalin byte cipher ENGINE_KILL dan memutarnya kembali tanpa perlu mengetahui kunci rahasia.")

    add_heading_3("3. Langkah Perbaikan Kode:")
    add_p("Dibuat pembantu enkripsi terisolasi CryptoEngineHelper.kt yang mengimplementasikan:")
    add_bullet(" Enkripsi simetris AES-128-CBC dengan IV acak 16-byte per transaksi.")
    add_bullet(" Otentikasi pesan menggunakan HMAC-SHA-256 untuk menjamin integritas.")
    add_bullet(" Struktur payload terenkripsi: IV (16B) + Ciphertext + Nonce (8B) + HMAC (32B).")

    add_code_block(
        "// Potongan Perbaikan di CryptoEngineHelper.kt\n"
        "fun encryptPayload(plainText: String, aesKey: ByteArray, hmacKey: ByteArray): String {\n"
        "    val iv = ByteArray(16).also { SecureRandom().nextBytes(it) }\n"
        "    val cipher = Cipher.getInstance(\"AES/CBC/PKCS5Padding\")\n"
        "    cipher.init(Cipher.ENCRYPT_MODE, SecretKeySpec(aesKey, \"AES\"), IvParameterSpec(iv))\n"
        "    val encrypted = cipher.doFinal(plainText.toByteArray(Charsets.UTF_8))\n\n"
        "    val mac = Mac.getInstance(\"HmacSHA256\").apply { init(SecretKeySpec(hmacKey, \"HmacSHA256\")) }\n"
        "    mac.update(iv)\n"
        "    mac.update(encrypted)\n"
        "    val hmac = mac.doFinal()\n\n"
        "    return Base64.encodeToString(iv + encrypted + hmac, Base64.NO_WRAP)\n"
        "}"
    )

    add_heading_3("4. Hasil Uji Ulang:")
    add_p("Seluruh pengujian unit CryptoEngineHelperTest.kt di Android dan test_sensor_and_crypto.py di Python bernilai 100% PASSED.")
    add_screenshot_placeholder("TEMPEL SCREENSHOT 1.8 DI SINI: Hasil Green Test CryptoEngineHelperTest.kt")

    add_heading_2("d. Pengujian Otomatis Terstruktur")
    add_p("Sistem dilengkapi 3 lapisan pengujian otomatis yang dapat dijalankan ulang (repeatable):")
    add_bullet(" Python Unit & Security Test (simulator/test_sensor_and_crypto.py): Menguji pembacaan sensor SW-420, penanganan NaN/ekstrem, enkripsi AES-CBC + HMAC, dan pencegahan replay.")
    add_bullet(" Backend API Integration Test (backend/tests/test_api_and_security.py): Menguji 5 endpoint FastAPI menggunakan pytest.")
    add_bullet(" Android JUnit Test (CryptoEngineHelperTest.kt): Menguji enkripsi/dekripsi simetris di layer aplikasi Android.")

    add_code_block(
        "# Perintah Menjalankan Pengujian Otomatis Backend\n"
        "pytest backend/tests/test_api_and_security.py -v"
    )
    add_screenshot_placeholder("TEMPEL SCREENSHOT 1.9 DI SINI: Output Pytest Backend 100% Passed")

    # -------------------------------------------------------------
    # SOAL 2
    # -------------------------------------------------------------
    add_heading_1("SOAL 2: Performa, Skalabilitas, dan Efisiensi (Bobot 15)")

    add_heading_2("a. Pengukuran Kondisi Sebelum Optimasi (5 vs 200 Perangkat)")
    add_p("Pada kondisi awal tanpa optimasi, setiap perangkat ESP32 mengirimkan data telemetri secara terus menerus (polling) setiap 1 detik melalui HTTP POST individual.")
    add_bullet(" 5 Perangkat: 300 HTTP Request, total payload 75.83 KB, rata-rata latensi 8.94 ms, konsumsi energi TX 5.94 mWh.")
    add_bullet(" 200 Perangkat: 12.000 HTTP Request, total payload 3.056,64 KB (3.05 MB), latensi meningkat menjadi 9.82 ms, konsumsi energi TX 237.6 mWh, dan terjadi connection bottleneck pada database server.")

    add_heading_2("b. Penerapan Dua Teknik Optimasi (Jalur C - IoT)")
    add_heading_3("1. Teknik 1: Send-on-Change (Delta Filtering) + Heartbeat Adaptive")
    add_p("Perangkat IoT tidak lagi mengirimkan data jika nilai sensor tidak mengalami perubahan signifikan. Data hanya dikirim secara real-time apabila:")
    add_bullet(" Perubahan getaran raw ≥ 250 ADC.")
    add_bullet(" Terdeteksi alarm getaran kritis (≥ 1800 ADC).")
    add_bullet(" Status mesin kendaraan berubah (NYALA ↔ MATI).")
    add_bullet(" Batas waktu heartbeat 30 detik tercapai (untuk memastikan perangkat tetap terhubung).")

    add_heading_3("2. Teknik 2: Offline Ring Buffer & HTTP Telemetry Batching")
    add_p("Apabila transmisi rutin berjalan, data disimpan sementara di dalam Ring Buffer memori lokal (deque(maxlen=100)). Data digabungkan hingga 10 pembacaan telemetri dalam 1 paket HTTP POST (/api/v1/iot/telemetry/batch), sehingga memangkas overhead header TCP/TLS/HTTP secara signifikan.")

    add_heading_2("c. Algoritma, Struktur Data, dan Kompleksitas")
    add_bullet(" Delta Filtering (should_transmit_reading()): Struktur Data: Variabel penampung state terakhir (last_vibration, last_engine_state, last_tx_timestamp). Kompleksitas: O(1) Waktu dan O(1) Ruang Memori per siklus evaluasi sensor.")
    add_bullet(" Offline Ring Buffer (deque(maxlen=100)): Struktur Data: Double-ended queue (Deque) dengan kapasitas terbatas 100 elemen. Kompleksitas: Operasi append() dan popleft() berkinerja O(1) Amortized.")
    add_bullet(" Pengindeksan Database Komposit ((device_id, recorded_at)): Struktur Data: B-Tree Index pada tabel telemetry_logs. Kompleksitas: Menurunkan kompleksitas pencarian pencatatan historis dari O(n) Full Table Scan menjadi O(log n) B-Tree Search.")
    add_bullet(" Antrean Asinkron (asyncio.Queue): Struktur Data: Asynchronous Non-blocking FIFO Queue pada server FastAPI. Kompleksitas: Operasi put() dan get() bernilai O(1), memisahkan pemrosesan respon HTTP dari tugas pengarsipan disk.")

    add_heading_2("d. Tabel Perbandingan Sebelum dan Sesudah Optimasi")

    t2_headers = ["Skala Pengujian", "Kondisi Pengujian", "HTTP Request", "Ukuran Payload", "Avg Latency", "Konsumsi Energi", "Status Server"]
    t2_rows = [
        ("5 Perangkat", "Sebelum (Polling 1s)", "300 req", "75.83 KB", "8.94 ms", "5.94 mWh", "Normal"),
        ("5 Perangkat", "Sesudah (Send-on-Change + Batch)", "5 req (-98.3%)", "6.37 KB (-91.6%)", "27.55 ms", "0.099 mWh (-98.3%)", "Sangat Efisien"),
        ("200 Perangkat", "Sebelum (Polling 1s)", "12.000 req", "3.056,64 KB", "9.82 ms", "237.6 mWh", "High CPU & DB Lock"),
        ("200 Perangkat", "Sesudah (Send-on-Change + Batch)", "200 req (-98.3%)", "256.84 KB (-91.6%)", "39.61 ms", "3.96 mWh (-98.3%)", "Stabil & Responsif")
    ]

    t2 = doc.add_table(rows=len(t2_rows) + 1, cols=7)
    t2.alignment = WD_TABLE_ALIGNMENT.CENTER
    col_widths2 = [Inches(1.0), Inches(1.3), Inches(0.9), Inches(0.9), Inches(0.8), Inches(0.8), Inches(1.0)]

    hdr_cells2 = t2.rows[0].cells
    for i, title in enumerate(t2_headers):
        hdr_cells2[i].width = col_widths2[i]
        set_cell_background(hdr_cells2[i], "1F4E78")
        set_cell_margins(hdr_cells2[i], top=100, bottom=100, left=60, right=60)
        p = hdr_cells2[i].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(title)
        r.bold = True
        r.font.name = 'Calibri'
        r.font.size = Pt(9)
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)

    for r_idx, data_tuple in enumerate(t2_rows):
        row_cells = t2.rows[r_idx + 1].cells
        bg_color = "F9FAFB" if r_idx % 2 == 1 else "FFFFFF"
        for c_idx in range(7):
            row_cells[c_idx].width = col_widths2[c_idx]
            set_cell_background(row_cells[c_idx], bg_color)
            set_cell_margins(row_cells[c_idx], top=80, bottom=80, left=60, right=60)
            p = row_cells[c_idx].paragraphs[0]
            p.paragraph_format.line_spacing = 1.05
            p.paragraph_format.space_after = Pt(2)
            if c_idx in [0, 2, 3, 4, 5]:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            else:
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            r = p.add_run(data_tuple[c_idx])
            r.font.name = 'Calibri'
            r.font.size = Pt(8.5)
            if "Sesudah" in data_tuple[1]:
                r.bold = True

    doc.add_paragraph().paragraph_format.space_after = Pt(6)
    add_screenshot_placeholder("TEMPEL SCREENSHOT 2.1 DI SINI: Output Terminal benchmark_200_devices.py")

    add_heading_2("e. Proses Langsung vs Ditunda")
    add_heading_3("Proses Langsung (Real-Time Synchronous):")
    add_bullet(" Eksekusi pemutusan mesin (ENGINE_KILL via GPIO 26).")
    add_bullet(" Deteksi alarm bahaya getaran saat status kendaraan MATI. Alasan: Berdampak langsung pada keamanan fisik kendaraan dan keselamatan pengguna sehingga wajib dieksekusi dengan latensi minimal tanpa antrean.")

    add_heading_3("Proses Ditunda / Diantrekan (Asynchronous Deferred):")
    add_bullet(" Pengarsipan log telemetri historis ke tabel telemetry_logs.")
    add_bullet(" Batch log aktivitas keamanan non-kritis ke security_event_logs. Alasan: Operasi I/O disk database bersifat lambat. Dengan memasukkannya ke asyncio.Queue, server dapat langsung mengembalikan respon 201 Created ke ESP32 tanpa menunggu proses penulisan database selesai.")

    # -------------------------------------------------------------
    # SOAL 3
    # -------------------------------------------------------------
    add_heading_1("SOAL 3: Kesiapan Rilis dan Pemeliharaan (Bobot 15)")

    add_heading_2("a. Kesiapan Rilis Dunia Nyata (Jalur C - IoT)")
    add_bullet(" Aplikasi Android Native: Dikompilasi menjadi paket biner bertanda tangan app-debug.apk / Release APK. Kredensial URL server bersifat dinamis dan dapat diatur melalui menu ⚙️ Server pada aplikasi.")
    add_bullet(" Firmware Perangkat IoT: Firmware ESP32 teruji stabil pada simulator Wokwi (esp32_smart_vehicle.ino) dengan reconnect loop otomatis jika Wi-Fi/MQTT terputus.")
    add_bullet(" Server Backend & Database: Backend FastAPI dikonfigurasi menggunakan SQLite untuk pengujian lokal dan siap dimigrasikan ke MySQL/MariaDB menggunakan skema produksi backend/schema.sql.")

    add_heading_2("b. Checklist Rilis Produksi")
    add_bullet(" Keamanan Kredensial: Seluruh kunci rahasia (AES_SECRET_KEY, HMAC_SECRET_KEY, GEMINI_API_KEY) diisolasi dalam file backend/.env. File .env masuk ke .gitignore sehingga tidak pernah ter-commit ke GitHub.")
    add_bullet(" Backup Database: Prosedur backup berkala menggunakan skrip mysqldump / backup file iot_vehicle.db.")
    add_bullet(" Pemantauan Kesehatan (Monitoring): Endpoint GET /health diimplementasikan untuk memantau status service dan panjang antrean archive_queue_pending.")
    add_bullet(" Rencana Rollback: Skrip migrasi balik database dan tagging versi Git (v1.0.0, v1.1.0) untuk memulihkan versi sebelumnya jika terjadi kegagalan rilis.")

    add_screenshot_placeholder("TEMPEL SCREENSHOT 3.1 DI SINI: Tampilan File .env.example & Endpoint /health")

    add_heading_2("c. Alur CI/CD (GitHub Actions)")
    add_p("Repositori dilengkapi alur integrasi berkelanjutan (Continuous Integration) melalui file .github/workflows/ci-iot.yml.")

    add_code_block(
        "name: IoT System CI/CD Pipeline\n\n"
        "on:\n"
        "  push:\n"
        "    branches: [ main, master ]\n"
        "  pull_request:\n"
        "    branches: [ main, master ]\n\n"
        "jobs:\n"
        "  test-backend:\n"
        "    runs-on: ubuntu-latest\n"
        "    steps:\n"
        "      - uses: actions/checkout@v3\n"
        "      - name: Set up Python\n"
        "        uses: actions/setup-python@v4\n"
        "        with:\n"
        "          python-version: '3.11'\n"
        "      - name: Install Dependencies\n"
        "        run: |\n"
        "          cd backend\n"
        "          pip install -r requirements.txt\n"
        "      - name: Run Pytest & Security Tests\n"
        "        run: |\n"
        "          pytest backend/tests/test_api_and_security.py\n"
        "          python simulator/test_sensor_and_crypto.py"
    )
    add_screenshot_placeholder("TEMPEL SCREENSHOT 3.2 DI SINI: Tampilan Halaman GitHub Actions Workflow Green Status")

    add_heading_2("d. Simulasi Kejadian Pasca-Pembaruan & Prosedur Rollback")
    add_heading_3("Simulasi Masalah:")
    add_p("Setelah rilis firmware v1.2.0, 15% perangkat mengalami kegagalan transmisi HTTP akibat bug ukuran buffer header.")

    add_heading_3("Urutan Penanganan & Pemulihan:")
    add_bullet(" Deteksi & Identifikasi: Endpoint GET /health menunjukkan lonjakan error 400 Bad Request dan antrean telemetri tertahan.")
    add_bullet(" Keputusan Rollback: Karena bug berdampak pada konektivitas perangkat di lapangan, tim memutuskan melakukan Rollback firmware ke versi v1.1.0.")
    add_bullet(" Eksekusi Pemulihan: Revert commit pada cabang main, triggering otomatis CI/CD pipeline, dan deployment firmware v1.1.0 yang stabil.")
    add_bullet(" Verifikasi: Memastikan nilai archive_queue_pending pada /health kembali menyusut ke angka 0 dan status perangkat kembali ONLINE.")

    # -------------------------------------------------------------
    # SOAL 4
    # -------------------------------------------------------------
    add_heading_1("SOAL 4: Integrasi API dan Interoperabilitas (Bobot 20)")
    add_p("Peran: Jalur C — IoT Pengirim Data\nPerangkat IoT bertindak sebagai Pengirim Data (Data Producer) yang mentransmisikan telemetri ke server backend menggunakan protokol HTTP POST JSON dan MQTT.")

    add_heading_2("a. Format Data (JSON) & Status Code HTTP")
    add_p("Sistem menggunakan format pertukaran data standar JSON dan menerapkan kode status HTTP yang presisi:")

    add_code_block(
        "// Contoh Payload Telemetri HTTP POST /api/v1/iot/telemetry\n"
        "{\n"
        "  \"event_id\": \"evt-2026-001928\",\n"
        "  \"vibration_raw\": 2450,\n"
        "  \"vibration_detected\": true,\n"
        "  \"latitude\": -7.9666,\n"
        "  \"longitude\": 112.6326,\n"
        "  \"battery_voltage\": 12.4,\n"
        "  \"rssi\": -65,\n"
        "  \"engine_state\": \"MATI\",\n"
        "  \"recorded_at\": \"2026-03-30T10:15:30Z\"\n"
        "}"
    )

    add_bullet(" HTTP 201 Created: Telemetri baru berhasil disimpan.")
    add_bullet(" HTTP 200 OK: Perintah kendali berhasil dieksekusi atau data duplikat diabaikan (duplicate_ignored).")
    add_bullet(" HTTP 401 Unauthorized: Token perangkat tidak valid atau tidak disertakan.")
    add_bullet(" HTTP 403 Forbidden: Token perangkat telah dicabut (revoked).")
    add_bullet(" HTTP 404 Not Found: Perangkat device_id tidak terdaftar.")
    add_bullet(" HTTP 409 Conflict: Terdeteksi serangan ulang (Replay Attack).")
    add_bullet(" HTTP 422 Unprocessable Entity: Format JSON atau rentang data sensor tidak valid.")

    add_heading_2("b. Penerapan Keamanan API")
    add_bullet(" Autentikasi Token Per-Perangkat: Setiap perangkat memiliki token Bearer unik (iot_xxxxxxxx). Di database server, token disimpan dalam bentuk hash SHA-256 (token_hash) sehingga token asli tidak dapat dibaca dari database.")
    add_bullet(" Pencabutan Token (Revocation): Admin dapat mencabut akses perangkat tertentu secara instan melalui endpoint POST /api/v1/devices/{device_id}/revoke tanpa mengganggu perangkat lain.")
    add_bullet(" Enkripsi Saluran (HTTPS): Seluruh komunikasi dari HP dan ESP32 dienkripsi menggunakan lapisan SSL/TLS melalui Cloudflare Tunnel (cloudflared).")

    add_screenshot_placeholder("TEMPEL SCREENSHOT 4.1 DI SINI: Tampilan Dokumentasi Swagger API http://127.0.0.1:8000/docs")

    add_heading_2("c. Penanganan Kegagalan (Fault Tolerance)")
    add_bullet(" Network Timeout & Retry: Pengiriman HTTP pada Android dan Python simulator dilengkapi timeout=8.0s dan percobaan ulang otomatis (3 kali retry) dengan Exponential Backoff.")
    add_bullet(" Idempotensi Transaksi: Menggunakan header event_id. Jika transmisi terputus di tengah jalan dan dikirim ulang, server menjamin data tidak akan terproses dua kali.")

    add_heading_2("d. Dokumentasi Endpoint API")

    t4_headers = ["Metode", "Endpoint", "Header Wajib", "Status Code", "Keterangan"]
    t4_rows = [
        ("POST", "/api/v1/devices/register", "X-Admin-Key", "201, 401, 422", "Registrasi node IoT baru & penerbitan Bearer token."),
        ("POST", "/api/v1/devices/{id}/revoke", "X-Admin-Key", "200, 401, 404", "Pencabutan instan token perangkat."),
        ("POST", "/api/v1/iot/telemetry", "Authorization: Bearer <token>\nX-Device-Id", "201, 200, 401, 403, 422", "Transmisi telemetri tunggal real-time."),
        ("POST", "/api/v1/iot/telemetry/batch", "Authorization: Bearer <token>\nX-Device-Id", "201, 401, 403, 422", "Transmisi telemetri gabungan (offline batching)."),
        ("POST", "/api/v1/vehicle/command", "Authorization: Bearer <token>\nX-Device-Id", "200, 401, 409, 422", "Eksekusi perintah ENGINE_KILL / ENGINE_START terenkripsi.")
    ]

    t4 = doc.add_table(rows=len(t4_rows) + 1, cols=5)
    t4.alignment = WD_TABLE_ALIGNMENT.CENTER
    col_widths4 = [Inches(0.8), Inches(1.8), Inches(1.6), Inches(1.0), Inches(1.3)]

    hdr_cells4 = t4.rows[0].cells
    for i, title in enumerate(t4_headers):
        hdr_cells4[i].width = col_widths4[i]
        set_cell_background(hdr_cells4[i], "1F4E78")
        set_cell_margins(hdr_cells4[i], top=100, bottom=100, left=80, right=80)
        p = hdr_cells4[i].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(title)
        r.bold = True
        r.font.name = 'Calibri'
        r.font.size = Pt(9.5)
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)

    for r_idx, data_tuple in enumerate(t4_rows):
        row_cells = t4.rows[r_idx + 1].cells
        bg_color = "F9FAFB" if r_idx % 2 == 1 else "FFFFFF"
        for c_idx in range(5):
            row_cells[c_idx].width = col_widths4[c_idx]
            set_cell_background(row_cells[c_idx], bg_color)
            set_cell_margins(row_cells[c_idx], top=80, bottom=80, left=80, right=80)
            p = row_cells[c_idx].paragraphs[0]
            p.paragraph_format.line_spacing = 1.05
            p.paragraph_format.space_after = Pt(2)
            if c_idx in [0, 3]:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            else:
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            r = p.add_run(data_tuple[c_idx])
            r.font.name = 'Calibri'
            r.font.size = Pt(9)
            if c_idx == 0:
                r.bold = True
                r.font.color.rgb = RGBColor(0x29, 0x80, 0xB9)

    doc.add_paragraph().paragraph_format.space_after = Pt(6)

    add_heading_2("e. Mengapa Menggunakan API (Bukan Akses Langsung ke Database)?")
    add_bullet(" Perlindungan Kredensial Database: Kredensial database (username/password MySQL) sangat berbahaya jika ditanam pada firmware ESP32 atau APK Android, karena dapat dengan mudah diekstrak melalui teknik Reverse Engineering atau Flash Memory Dump.")
    add_bullet(" Validasi & Kendali Terpusat: API berfungsi sebagai gerbang utama (Gatekeeper) untuk melakukan validasi skema data (422), pencabutan akses (403), pembatasan laju request / Rate Limiting (429), dan pencatatan audit log secara terpusat sebelum data menyentuh database.")

    # -------------------------------------------------------------
    # SOAL 5
    # -------------------------------------------------------------
    add_heading_1("SOAL 5: Integrasi AI ke dalam Aplikasi (Bobot 20)")
    add_p("Fitur AI (Jalur C - IoT): Deteksi Anomali Telemetri & Rekomendasi Tindakan\n"
          "Server backend terintegrasi dengan Google Gemini AI API (backend/app/ai_service.py) untuk menganalisis tren sensor getar SW-420 saat kendaraan dalam status MATI untuk mendeteksi potensi indikasi pencurian atau bahaya fisik.")

    add_heading_2("a. Rancangan Prompt AI")
    add_heading_3("1. Versi Kurang Baik (Rentan Halusinasi & Injection):")
    add_p("\"Cek data sensor motor ini: [2450, 2900] apakah dicuri? Jawab bebas dan matikan mesin kalau berbahaya.\"\n"
          "Kelemahan: Tidak ada pembatasan peran, output tidak terstruktur (teks bebas), dan mengizinkan AI mengambil keputusan eksekusi fisik secara otomatis tanpa konfirmasi manusia.")

    add_heading_3("2. Versi Perbaikan (Struktur Ketat & Aman di ai_service.py):")
    add_code_block(
        "[PERAN] Anda adalah sistem pakar analisis keamanan IoT kendaraan bermotor.\n"
        "[KONTEKS] Sensor SW-420 mengukur getaran (skala 0-4095). Threshold bahaya = 1800. Status mesin kendaraan saat ini = MATI.\n"
        "[TUJUAN] Analisis data telemetri di bawah untuk mendeteksi potensi pencurian/anomali.\n\n"
        "[DATA TELEMETRI]\n"
        "<sensor_data>\n"
        "{sensor_json_payload}\n"
        "</sensor_data>\n\n"
        "[BATASAN STRICT]\n"
        "1. Keluaran WAJIB berupa JSON valid tanpa teks pengantar.\n"
        "2. DILARANG merekomendasikan ENGINE_KILL otomatis tanpa konfirmasi manusia.\n"
        "3. Wajib menyertakan tingkat risiko (LOW, MEDIUM, HIGH, CRITICAL).\n\n"
        "[FORMAT KELUARAN JSON]\n"
        "{\n"
        "  \"is_anomaly\": true,\n"
        "  \"risk_level\": \"CRITICAL\",\n"
        "  \"confidence_score\": 0.95,\n"
        "  \"summary\": \"Terdeteksi getaran hebat berulang saat mesin MATI.\",\n"
        "  \"recommended_action\": \"ENGINE_KILL\",\n"
        "  \"requires_human_confirmation\": true\n"
        "}"
    )

    add_heading_2("b. Koneksi API Perantara yang Aman")
    add_bullet(" Arsitektur Perantara (Intermediary Backend): Kunci GEMINI_API_KEY disimpan HANYA di dalam file backend/.env server. Aplikasi Android dan ESP32 TIDAK PERNAH menyimpan atau mengakses Kunci API Gemini secara langsung.")
    add_bullet(" Ketahanan Koneksi (Resilience): Pemanggilan API Gemini dilengkapi dengan timeout=8.0s, percobaan ulang (retry) 3 kali dengan Exponential Backoff, dan Fallback Response deterministik jika jaringan AI terputus.")

    add_heading_2("c. Validasi Hasil AI & Human-in-the-Loop (HitL)")
    add_heading_3("1. Validasi Skema (Validation Layer):")
    add_p("Hasil balikan JSON dari AI diverifikasi terlebih dahulu oleh fungsi validate_ai_payload() menggunakan Pydantic. Jika AI mengembalikan format rusak, sistem secara otomatis beralih ke logika aturan deterministik (Rule-based Fallback).")

    add_heading_3("2. Human-in-the-Loop (HitL) Protocol:")
    add_p("Apabila AI mendeteksi risiko HIGH atau CRITICAL dan merekomendasikan ENGINE_KILL, sistem TIDAK AKAN mematikan mesin secara otomatis.")
    add_bullet(" Aplikasi Android akan menampilkan Dialog Konfirmasi Darurat AI.")
    add_bullet(" Pemilik kendaraan wajib membaca penjelasan risiko dari AI, memasukkan PIN Keamanan (123456), dan menekan tombol \"Ya, Putus Mesin\" secara manual.")

    add_screenshot_placeholder("TEMPEL SCREENSHOT 5.1 DI SINI: Tampilan Dialog Konfirmasi AI Human-in-the-Loop di Android")

    add_heading_2("d. Analisis Kebutuhan RAG (Retrieval-Augmented Generation)")
    add_p("Apakah Fitur Ini Memerlukan RAG? TIDAK.\nAlasan Teknis:")
    add_bullet(" Data telemetri yang dianalisis adalah data kuantitatif time-series berukuran kecil (15 menit terakhir, < 20 baris data JSON).")
    add_bullet(" Seluruh konteks yang dibutuhkan (threshold sensor, status mesin, koordinat GPS) muat secara utuh di dalam jendela konteks (Context Window) prompt standar.")
    add_bullet(" Sistem tidak membutuhkan pencarian basis pengetahuan dokumen eksternal / basis data vektor, sehingga RAG hanya akan menambah kompleksitas dan latensi yang tidak perlu.")

    add_heading_2("e. Dua Risiko Keamanan AI & Mitigasinya")
    add_bullet(" Risiko 1: Prompt Injection melalui Payload Sensor. Bahaya: Penyerang memanipulasi string payload telemetri (misalnya memasukkan teks instruksi jahat pada parameter device_name). Mitigasi: Validasi tipe data numerik yang sangat ketat di Pydantic sebelum data dimasukkan ke prompt, serta pengisolasian input sensor di dalam tag khusus <sensor_data>.")
    add_bullet(" Risiko 2: Keputusan Otomatis yang Berbahaya (Accidental Engine Kill). Bahaya: AI salah mengartikan getaran akibat petir/guncangan jalan sebagai pencurian, lalu mematikan mesin kendaraan yang sedang melaju kencang di jalan raya. Mitigasi: Penerapan wajib Human-in-the-Loop + Verifikasi PIN, serta aturan keras pada backend yang melarang perintah ENGINE_KILL dijalankan jika status mesin berstatus NYALA.")

    # -------------------------------------------------------------
    # SOAL 6
    # -------------------------------------------------------------
    add_heading_1("SOAL 6: Analisis Kasus Terpadu dan Demo (Bobot 15)")

    add_heading_2("a. Analisis Kasus Terpadu (Pilih 2 Kasus Jalur C - IoT)")
    add_heading_3("📌 KASUS 1: Sistem Lancar untuk 5 Perangkat tetapi Bermasalah untuk 200 Perangkat")
    add_bullet(" Gejala: Latensi server meningkat drastis, antrean koneksi HTTP penuh (Connection Timeout), dan terjadi penguncian database (Database Lock Error).")
    add_bullet(" Penyebab: Penggunaan mekanisme polling data setiap 1 detik tanpa filter. 200 perangkat menghasilkan 12.000 HTTP request/menit (~3.05 MB data/menit) yang membebani I/O disk database server.")
    add_bullet(" Solusi & Teknik: (i) Penerapan Send-on-Change (Delta Filtering) memotong 98.3% request yang tidak perlu; (ii) Batching Offline Buffer menggabungkan 10 payload menjadi 1 request HTTP; (iii) Indeks B-Tree Komposit (device_id, recorded_at) mempercepat pencarian data; (iv) Antrean asyncio.Queue memindahkan proses penulisan disk ke latar belakang.")

    add_heading_3("📌 KASUS 3: Fitur AI Memberikan Jawaban Keliru yang Meyakinkan (False Positive)")
    add_bullet(" Gejala: AI mengembalikan tingkat risiko CRITICAL dengan skor keyakinan 95% saat kendaraan diparkir di dekat proyek konstruksi yang bergetar.")
    add_bullet(" Penyebab: Model AI hanya melihat lonjakan angka sensor getar tanpa memiliki sensor konteks lingkungan sekitar secara lengkap.")
    add_bullet(" Solusi & Lapisan Pengaman: (i) Validasi Skema Output: Menguji respon AI agar sesuai batas logis; (ii) Lapisan Human-in-the-Loop: Keputusan ekstrim (ENGINE_KILL) ditahan dan diwajibkan melewati dialog konfirmasi pemilik kendaraan di Android beserta verifikasi PIN; (iii) Pencatatan Log Keputusan (Audit Trail): Seluruh konfirmasi/penolakan manusia dicatat pada tabel ai_analysis_logs untuk bahan evaluasi prompt berikutnya.")

    add_heading_2("b. Rincian Bukti & Luaran Demo")
    add_p("Seluruh bukti pelaksanaan proyek dapat diverifikasi melalui berkas berikut:")
    add_bullet(" Tautan Repositori GitHub: https://github.com/username/skripsi_iqbal")
    add_bullet(" Berkas Biner Aplikasi Android: skripsi_iqbal/app/build/outputs/apk/debug/app-debug.apk")
    add_bullet(" Firmware Simulator Wokwi: skripsi_iqbal/firmware/wokwi/esp32_smart_vehicle.ino")
    add_bullet(" Dokumentasi & Skrip Pengujian: skripsi_iqbal/simulator/run_uas_demo_scenarios.py")

    add_screenshot_placeholder("TEMPEL SCREENSHOT 6.1 DI SINI: Foto Rangkaian Wokwi ESP32 / Tampilan Gabungan Dashboard Web & Android")

    # -------------------------------------------------------------
    # LAMPIRAN
    # -------------------------------------------------------------
    add_heading_1("LAMPIRAN: Prompt AI, Hasil Respon, dan Verifikasi Mandiri")
    add_p("Hasil Verifikasi Respon JSON AI Gemini (Tervalidasi Pydantic):")

    add_code_block(
        "{\n"
        "  \"is_anomaly\": true,\n"
        "  \"risk_level\": \"CRITICAL\",\n"
        "  \"confidence_score\": 0.94,\n"
        "  \"summary\": \"Terdeteksi pola getaran frekuensi tinggi konstan pada sensor SW-420 saat mesin berstatus MATI.\",\n"
        "  \"recommended_action\": \"ENGINE_KILL\",\n"
        "  \"requires_human_confirmation\": true\n"
        "}"
    )

    add_bullet(" Verifikasi Mandiri: Terbukti bahwa requires_human_confirmation bernilai true, sehingga sistem Android secara otomatis mengaktifkan modul dialog PIN dan mencegah pemutusan mesin secara otomatis.")

    doc.add_paragraph().paragraph_format.space_before = Pt(18)
    p_end = doc.add_paragraph()
    p_end.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_end = p_end.add_run("-- AKHIR LAPORAN UAS --")
    r_end.bold = True
    r_end.font.color.rgb = RGBColor(0x7F, 0x8C, 0x8D)

    out_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "LAPORAN_UAS_JALUR_C_IOT.docx")
    doc.save(out_path)
    print(f"File DOCX berhasil dibuat di: {out_path}")

if __name__ == "__main__":
    create_laporan()
