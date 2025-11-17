"""
Halaman Pendaftaran Pengguna Baru.
"""
import streamlit as st
import cv2
import numpy as np
import face_recognition
import os

# Impor modul lain
import database as db
import ui
from config import DATASET_DIR

# =====================================================================
# --- Konfigurasi Halaman & UI ---
# =====================================================================
st.set_page_config(page_title="Pendaftaran", layout="wide")
ui.apply_custom_styling()
ui.display_navbar() # Tampilkan navbar di setiap halaman
st.divider()

# =====================================================================
# --- Konten Halaman Pendaftaran ---
# =====================================================================
st.markdown('<div class="content-area">', unsafe_allow_html=True)
st.header("Pendaftaran Pengguna Baru")
st.write("Isi data diri dan ambil foto wajah. Disarankan mengambil 3-5 foto dengan variasi (misal: pakai/tanpa kacamata, sedikit miring) untuk akurasi terbaik.")

# Tampilkan pesan sukses dari registrasi sebelumnya (jika ada)
if st.session_state.get('registration_success_message'):
    st.success(st.session_state.registration_success_message)
    if st.session_state.get('registration_info_message'):
        st.info(st.session_state.registration_info_message)
    if st.session_state.get('registration_image'):
        st.image(st.session_state.registration_image, caption="Foto berhasil diproses")

    # Reset pesan setelah ditampilkan agar tidak muncul lagi
    st.session_state.registration_success_message = None
    st.session_state.registration_info_message = None
    st.session_state.registration_image = None

# Form Pendaftaran
with st.container(border=True):
    with st.form(key="pendaftaran_form", clear_on_submit=True): # clear_on_submit agar input kosong setelah sukses
        npm = st.text_input("NPM (Nomor Pokok Mahasiswa)", key="npm_input")
        nama = st.text_input("Nama Lengkap", key="nama_input")
        img_file_buffer = st.camera_input("Ambil Foto Wajah", key="foto_input")
        submit_button = st.form_submit_button(label="Daftarkan Foto Ini")

    # Logika setelah tombol form ditekan
    if submit_button:
        if npm and nama and img_file_buffer is not None:
            # Tampilkan pesan loading
            with st.spinner("Memproses gambar dan mendeteksi wajah..."):
                bytes_data = img_file_buffer.getvalue()
                cv_image = cv2.imdecode(np.frombuffer(bytes_data, np.uint8), cv2.IMREAD_COLOR)

                if cv_image is None:
                    st.error("Gagal membaca gambar dari kamera.")
                else:
                    rgb_image = cv2.cvtColor(cv_image, cv2.COLOR_BGR2RGB)
                    face_locations = face_recognition.face_locations(rgb_image)

                    if len(face_locations) == 1:
                        # Wajah terdeteksi, buat encoding
                        current_encoding = face_recognition.face_encodings(rgb_image, face_locations)[0]

                        # Tambahkan/Ambil user ID
                        user_id = db.add_user_to_db(npm, nama)

                        if user_id:
                            user_dir = os.path.join(DATASET_DIR, str(npm))
                            os.makedirs(user_dir, exist_ok=True)

                            # Hitung nomor file berikutnya dengan aman
                            try:
                                existing_files_nums = [int(f.split('.')[0]) for f in os.listdir(user_dir) if f.endswith('.jpg') and f.split('.')[0].isdigit()]
                                img_count = max(existing_files_nums) + 1 if existing_files_nums else 1
                            except Exception as e:
                                print(f"Warning: Gagal hitung img_count, default 1. {e}")
                                img_count = 1

                            filename_only = f"{img_count}.jpg"
                            img_path = os.path.join(user_dir, filename_only)

                            # Simpan encoding ke DB dan file gambar
                            if db.add_encoding_to_db(user_id, current_encoding, filename_only):
                                success_write = cv2.imwrite(img_path, cv_image)
                                if not success_write:
                                    st.error("Gagal menyimpan file gambar ke disk.")

                                # Simpan pesan ke session state & rerun
                                st.session_state.registration_success_message = f"Pengguna '{nama}' (NPM: {npm}) berhasil didaftarkan/diupdate."
                                st.session_state.registration_info_message = f"Encoding dari file '{filename_only}' telah disimpan."
                                st.session_state.registration_image = img_file_buffer
                                st.rerun() # Refresh halaman untuk menampilkan pesan
                            else:
                                st.error("Gagal menyimpan data encoding ke database.")
                        else:
                            st.error("Gagal menambahkan/mengambil data pengguna dari database.")

                    elif len(face_locations) == 0:
                        st.error("Wajah tidak terdeteksi. Pastikan wajah terlihat jelas dan pencahayaan cukup.")
                    else:
                        st.error("Terdeteksi lebih dari satu wajah. Harap hanya ada satu wajah di depan kamera.")
        else:
            st.error("Harap isi semua data (NPM, Nama) dan ambil foto.")

st.markdown('</div>', unsafe_allow_html=True) # Tutup .content-area