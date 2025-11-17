"""
Halaman Utama Aplikasi Absensi Wajah (Halaman Absensi).
File ini yang dijalankan dengan `streamlit run app.py`.
Streamlit akan otomatis mendeteksi folder `pages/` untuk navigasi sidebar.
"""
import streamlit as st
from streamlit_webrtc import webrtc_streamer, WebRtcMode
import time 
from datetime import datetime
# Impor modul-modul lain yang sudah kita buat
import database as db
import face_utils
import ui

# =====================================================================
# --- Konfigurasi Halaman & Inisialisasi Awal ---
# =====================================================================

# Atur konfigurasi halaman (harus dipanggil pertama)
st.set_page_config(
    page_title=ui.APP_TITLE, # Ambil judul dari ui.py
    layout="wide",
    initial_sidebar_state="expanded" # Sidebar langsung terbuka
)

# Terapkan CSS kustom dari ui.py
ui.apply_custom_styling()

# --- Inisialisasi Session State ---
# Pastikan semua state yang dibutuhkan ada
default_states = {
    'liveness_status_message': "Silahkan Klik 'Start' dan Kedipkan Mata untuk Verifikasi",
    'registration_success_message': None, 'registration_info_message': None, 'registration_image': None,
    'loading_status': {"db_load": "Memuat...", "dlib_load": "Memuat..."}, # Default loading message
    'last_logged_in_user': None
    # 'page' tidak diperlukan lagi karena Streamlit menangani navigasi
}
for key, default_value in default_states.items():
    if key not in st.session_state:
        st.session_state[key] = default_value

# --- Setup Awal (Database & Model AI) ---
# Fungsi ini dipanggil hanya sekali saat startup atau saat cache expire
# Inisialisasi/cek tabel database
db.create_tables()

# Muat model AI Dlib (akan diambil dari cache)
# Fungsi ini juga mengupdate st.session_state.loading_status["dlib_load"]
face_utils.get_dlib_models()

# Muat data wajah dari database (akan diambil dari cache)
# Fungsi ini juga mengupdate st.session_state.loading_status["db_load"]
# Kita tetap perlu variabelnya untuk cek apakah DB kosong di halaman ini
KNOWN_ENCODINGS_MAIN, _, _ = db.load_known_faces()

# =====================================================================
# --- Tampilan UI Halaman Utama (Absensi) ---
# =====================================================================

# Tampilkan Navbar Kustom
ui.display_navbar()
st.divider()

# Tampilkan Expander Status Loading
with st.expander("Lihat Status Sistem", expanded=False):
    db_status = st.session_state.loading_status.get("db_load", "Memuat...")
    dlib_status = st.session_state.loading_status.get("dlib_load", "Memuat...")
    if db_status: # Cek jika tidak None
        if "Error" in db_status: st.error(f"DB: {db_status}")
        else: st.success(f"DB: {db_status}")
    if dlib_status: # Cek jika tidak None
        if "Error" in dlib_status: st.error(f"AI: {dlib_status}")
        else: st.info(f"AI: {dlib_status}") # Ganti ke info

# --- Konten Utama Halaman Absensi (dalam .content-area) ---
st.markdown('<div class="content-area">', unsafe_allow_html=True)

st.header("Halaman Absensi") # Tambahkan ikon di header halaman
st.write("Nyalakan kamera, posisikan wajah Anda di tengah, dan ikuti instruksi untuk verifikasi.")

# Cek apakah ada data wajah terdaftar sebelum menampilkan kamera
if not KNOWN_ENCODINGS_MAIN:
    st.error("⚠️ Database wajah masih kosong. Silakan daftarkan pengguna di halaman 'Pendaftaran' terlebih dahulu.")
else:
    # Kontainer untuk tombol radio mode absen
    with st.container(border=True):
        log_mode = st.radio(
            "Pilih Mode Absensi Saat Ini:",
            ("Absen Masuk", "Absen Pulang"),
            horizontal=True,
            key="radio_log_mode"
        )
        # Tentukan tipe log berdasarkan pilihan ('masuk' atau 'pulang')
        selected_log_type = "masuk" if "Masuk" in log_mode else "pulang"

    # Pembagian kolom untuk kamera dan panel status
    col1, col2 = st.columns([2, 1]) # Kolom kamera lebih besar

    with col1:
        # Kontainer untuk komponen kamera WebRTC
        with st.container(border=True):
            st.subheader("Kamera")
            # Jalankan Streamlit WebRTC Streamer
            webrtc_ctx = webrtc_streamer(
                key="attendance_stream", # Key unik untuk komponen ini
                mode=WebRtcMode.SENDRECV, # Mode kirim-terima video
                # Kirim log_type ke constructor Processor via lambda
                video_processor_factory=lambda: face_utils.AttendanceProcessor(log_type=selected_log_type),
                media_stream_constraints={"video": True, "audio": False}, # Hanya minta akses video
                async_processing=True # Proses frame di thread terpisah (lebih lancar)
            )
            # Tampilkan pesan jika kamera belum aktif
            if webrtc_ctx.state.playing:
                 st.caption("Kamera Aktif. Proses verifikasi berjalan...")
            else:
                 st.info("Klik tombol 'Start' di atas komponen kamera untuk memulai absensi.")

    with col2:
        # Kontainer untuk panel status absensi
        with st.container(border=True):
            st.subheader("Status Absensi")
            st.write("Proses verifikasi wajah Anda:")
            st.write("**Verifikasi Liveness (Kedipan)**")

            # Baca pesan status liveness dari session state (diupdate oleh Processor)
            liveness_msg = st.session_state.get('liveness_status_message', "Menunggu...")

            # Tentukan tipe alert (success, warning, info) berdasarkan isi pesan
            if "OK" in liveness_msg or "Verified" in liveness_msg or "Berhasil" in liveness_msg:
                st.success(liveness_msg)
            elif "Tidak ada wajah" in liveness_msg or "Gagal" in liveness_msg or "Sudah Absen" in liveness_msg or "ditolak" in liveness_msg or "Tidak Dikenal" in liveness_msg:
                st.warning(liveness_msg)
            else: # Pesan info/instruksi (Menunggu, Silakan Kedip)
                st.info(liveness_msg)

            st.caption("*Pastikan pencahayaan cukup dan wajah tidak blur.*")

# Tutup div .content-area
st.markdown('</div>', unsafe_allow_html=True)

# --- Footer (Opsional) ---
st.divider()
st.caption(f"© {datetime.now().year} {ui.APP_GROUP_NAME}")