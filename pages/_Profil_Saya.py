"""
Halaman Profil Saya.
Menampilkan detail pengguna dan riwayat absensi terakhirnya.
"""
import streamlit as st
import os

# Impor modul lain
import database as db
import ui
from config import DATASET_DIR

# =====================================================================
# --- Konfigurasi Halaman & UI ---
# =====================================================================
st.set_page_config(page_title="Profil Saya", layout="wide")
ui.apply_custom_styling()
ui.display_navbar()
st.divider()

# =====================================================================
# --- Muat Data Awal (Daftar Nama) ---
# =====================================================================
try:
    # Ambil mapping ID ke Nama untuk dropdown
    _, _, USER_ID_TO_NAME_MAP = db.load_known_faces()
    all_names = list(USER_ID_TO_NAME_MAP.values()) if USER_ID_TO_NAME_MAP else []
except Exception as e:
    st.error(f"Gagal memuat daftar nama pengguna: {e}")
    all_names = []

# =====================================================================
# --- Konten Halaman Profil ---
# =====================================================================
st.markdown('<div class="content-area">', unsafe_allow_html=True)
st.header("Profil Saya")
st.write("Lihat riwayat absensi terakhir dan foto profil Anda.")

# Cek apakah ada pengguna terdaftar
if not all_names:
    st.warning("Belum ada pengguna terdaftar di sistem.")
else:
    # Dropdown untuk memilih nama
    with st.container(border=True):
        selected_name_profile = st.selectbox(
            "Pilih Nama Anda:",
            options=["-- Pilih Nama --"] + sorted(all_names),
            key="pilih_nama_profil"
        )

    # Jika nama sudah dipilih
    if selected_name_profile != "-- Pilih Nama --":
        # Ambil detail user (ID dan NPM) dari database
        user_id_profile, npm_profile = db.get_user_details_by_name(selected_name_profile)

        if user_id_profile and npm_profile:
            # Tampilkan Detail Profil
            with st.container(border=True):
                col_pic, col_info = st.columns([1, 2]) # Kolom untuk foto dan info

                with col_pic:
                    # Cari foto profil (contoh: 1.jpg)
                    profile_pic_path = os.path.join(DATASET_DIR, str(npm_profile), "1.jpg")
                    if os.path.exists(profile_pic_path):
                        st.image(profile_pic_path, caption="Foto Profil Utama", width=150)
                    else:
                        st.caption("Foto profil (1.jpg) tidak ditemukan.")

                with col_info:
                    st.subheader(f"Profil: {selected_name_profile}")
                    st.write(f"**NPM:** {npm_profile}")
                    st.write(f"**User ID Internal:** {user_id_profile}")

            # Tampilkan Riwayat Absensi Terakhir
            with st.container(border=True):
                st.subheader("Riwayat Absensi Terakhir Anda")
                # Panggil fungsi get_report hanya untuk nama yang dipilih
                user_report_df = db.get_attendance_report(selected_names=[selected_name_profile])

                if not user_report_df.empty:
                    # Tampilkan 10 data teratas
                    st.dataframe(user_report_df.head(10), use_container_width=True)
                else:
                    st.info("Belum ada riwayat absensi tercatat untuk Anda.")
        else:
            st.error("Gagal mendapatkan detail pengguna dari database.")
    else:
        # Jika belum memilih nama
        st.info("Silakan pilih nama Anda dari daftar di atas untuk melihat detail profil.")

st.markdown('</div>', unsafe_allow_html=True) # Tutup .content-area