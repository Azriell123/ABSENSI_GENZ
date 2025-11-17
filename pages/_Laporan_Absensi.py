"""
Halaman Laporan Absensi.
Menampilkan data log absensi dengan filter dan opsi download.
"""
import streamlit as st
import pandas as pd
from datetime import datetime
from io import BytesIO

# Impor modul lain
import database as db
import ui

# =====================================================================
# --- Konfigurasi Halaman & UI ---
# =====================================================================
st.set_page_config(page_title="Laporan Absensi", layout="wide")
ui.apply_custom_styling()
ui.display_navbar()
st.divider()

# =====================================================================
# --- Muat Data Awal (Daftar Nama) ---
# =====================================================================
try:
    # Ambil mapping ID ke Nama untuk filter dropdown
    _, _, USER_ID_TO_NAME_MAP = db.load_known_faces()
    all_names = list(USER_ID_TO_NAME_MAP.values()) if USER_ID_TO_NAME_MAP else []
except Exception as e:
    st.error(f"Gagal memuat daftar nama pengguna: {e}")
    all_names = []

# =====================================================================
# --- Fungsi Helper Download Excel ---
# =====================================================================
@st.cache_data # Cache hasil konversi
def convert_df_to_excel(df_to_convert):
    """Mengonversi DataFrame Pandas ke bytes file Excel (.xlsx)."""
    output = BytesIO()
    try:
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            # Salin DataFrame untuk menghindari modifikasi asli
            df_copy = df_to_convert.copy()
            # Pastikan kolom Tanggal adalah string sebelum export
            if 'Tanggal' in df_copy.columns:
                 df_copy['Tanggal'] = pd.to_datetime(df_copy['Tanggal']).dt.strftime('%Y-%m-%d')
            df_copy.to_excel(writer, index=False, sheet_name='Laporan Absensi')
        return output.getvalue()
    except Exception as e:
        st.error(f"Gagal mengonversi ke Excel: {e}")
        return None

# =====================================================================
# --- Konten Halaman Laporan ---
# =====================================================================
st.markdown('<div class="content-area">', unsafe_allow_html=True)
st.header("Laporan Absensi")
st.write("Lihat dan filter data absensi yang tercatat:")

# --- Hasil Laporan ---
with st.container(border=True):
    st.subheader("Hasil Laporan")

    
    report_df = db.get_attendance_report()

    if not report_df.empty:
        # Tampilkan tabel hasil
        st.dataframe(report_df, use_container_width=True)
        st.divider()

        # --- Tombol Download ---
        st.subheader("Download Laporan")
        excel_data = convert_df_to_excel(report_df)
        if excel_data:
            st.download_button(
                label="Download Laporan (.xlsx)",
                data=excel_data,
                file_name=f"laporan_absensi_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                key="download_excel"
            )
    else:
        st.warning("Tidak ada data absensi yang cocok dengan filter yang Anda pilih.")

# --- Tindakan Berbahaya ---
st.divider()
st.subheader("⚠️ Tindakan Berbahaya")
st.warning("Menghapus log absensi bersifat permanen dan tidak dapat dikembalikan.")
with st.form("delete_all_form", clear_on_submit=True):
    confirm_delete = st.checkbox("Saya mengerti risiko dan ingin menghapus SEMUA log absensi.")
    submitted = st.form_submit_button("Hapus Semua Log", type="primary")

    if submitted:
        if confirm_delete:
            if db.delete_all_logs():
                st.success("Semua log absensi berhasil dihapus!")
                st.rerun() # Refresh halaman untuk update tabel
            else:
                st.error("Gagal menghapus log dari database.")
        else:
            st.error("Anda harus mencentang kotak konfirmasi untuk melanjutkan penghapusan.")

st.markdown('</div>', unsafe_allow_html=True) # Tutup .content-area