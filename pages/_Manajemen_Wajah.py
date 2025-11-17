"""
Halaman Manajemen Data Wajah.
Memungkinkan admin (atau pengguna) melihat dan menghapus encoding wajah.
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
st.set_page_config(page_title="Manajemen Wajah", layout="wide")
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
# --- Konten Halaman Manajemen Wajah ---
# =====================================================================
st.markdown('<div class="content-area">', unsafe_allow_html=True)
st.header("Manajemen Data Wajah")
st.write("Lihat foto-foto yang menghasilkan encoding wajah tersimpan. Anda dapat menghapus encoding dari foto yang tidak diinginkan (misalnya: buram, salah orang).")

# Cek apakah ada pengguna terdaftar
if not all_names:
    st.warning("Belum ada pengguna terdaftar di sistem.")
else:
    # Dropdown untuk memilih pengguna
    with st.container(border=True):
        selected_name_manage = st.selectbox(
            "Pilih Pengguna untuk Dikelola:",
            options=["-- Pilih Nama --"] + sorted(all_names),
            key="select_manage_user"
        )

    # Jika pengguna sudah dipilih
    if selected_name_manage != "-- Pilih Nama --":
        st.divider()
        # Ambil detail user (ID dan NPM)
        user_id_manage, npm_manage = db.get_user_details_by_name(selected_name_manage)

        if user_id_manage and npm_manage:
            # Tampilkan detail user
            with st.container(border=True):
                st.subheader(f"Data Wajah untuk: {selected_name_manage} (NPM: {npm_manage})")

                # Ambil daftar encoding dari database untuk user ini
                user_encodings = db.get_user_encodings(user_id_manage)

                if not user_encodings:
                    st.info("Pengguna ini belum memiliki data encoding wajah yang tersimpan.")
                else:
                    st.write(f"Ditemukan {len(user_encodings)} data encoding wajah:")

                    # Tampilkan gambar dan tombol hapus dalam kolom
                    cols = st.columns(3) # Atur jumlah kolom (misal: 3 gambar per baris)
                    col_index = 0

                    for encoding_data in user_encodings:
                        encoding_id = encoding_data["id"]
                        filename = encoding_data["filename"]

                        # Tentukan kolom saat ini
                        current_col = cols[col_index % len(cols)]

                        with current_col:
                            if filename:
                                image_path = os.path.join(DATASET_DIR, str(npm_manage), filename)
                                if os.path.exists(image_path):
                                    st.image(image_path, caption=f"File: {filename}", width=150)
                                else:
                                    st.caption(f"File {filename} tidak ditemukan di disk.")
                            else:
                                # Jika karena alasan tertentu nama file tidak tersimpan
                                st.caption(f"Encoding ID: {encoding_id} (Tanpa nama file sumber)")

                            # Tombol hapus unik untuk setiap encoding
                            button_label = f"Hapus ({filename})" if filename else f"Hapus ID:{encoding_id}"
                            if st.button(button_label, key=f"del_{encoding_id}", type="secondary", use_container_width=True):
                                # Panggil fungsi hapus dari database.py
                                if db.delete_encoding(encoding_id):
                                    st.success(f"Encoding '{filename or encoding_id}' berhasil dihapus!")

                                    # Hapus file gambar fisiknya juga (opsional)
                                    if filename and os.path.exists(image_path):
                                        try:
                                            os.remove(image_path)
                                            print(f"File fisik {image_path} juga dihapus.")
                                        except OSError as e:
                                            st.warning(f"Gagal menghapus file {filename}: {e}")

                                    # Penting: Rerun halaman agar daftar encoding terupdate
                                    st.rerun()
                                else:
                                    st.error("Gagal menghapus encoding dari database.")
                        col_index += 1 # Pindah ke kolom berikutnya
        else:
            st.error("Gagal mendapatkan detail pengguna dari database.")
    else:
        # Jika belum memilih pengguna
        st.info("Silakan pilih pengguna dari daftar di atas untuk melihat data wajahnya.")

st.markdown('</div>', unsafe_allow_html=True) # Tutup .content-area