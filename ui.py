"""
Modul untuk fungsi-fungsi terkait User Interface (UI) Streamlit.
Termasuk CSS kustom dan rendering Navbar.
"""
import streamlit as st
from datetime import datetime
import pytz

# Impor dari file konfigurasi
from config import APP_TIMEZONE, APP_TITLE, APP_SUBTITLE, APP_GROUP_NAME

# =====================================================================
# --- Fungsi CSS Kustom ---
# =====================================================================
def apply_custom_styling():
    """Menerapkan CSS kustom ke aplikasi Streamlit."""
    st.markdown(
         """
         <style>
         /* Gradasi Background */
         body {
             background: linear-gradient(to bottom, #e6f7ff, #ffffff) !important;
         }
         /* Container Utama */
         .main .block-container {
             padding-top: 1rem; padding-bottom: 2rem; padding-left: 2rem; padding-right: 2rem;
             margin-top: 0; background-color: transparent;
             box-shadow: none; border-radius: 0;
         }
         /* Navbar Kustom (dalam st.container) */
         .st-emotion-cache-13ln4jf { /* Target container navbar */
             background-color: #ffffff; padding: 0.8rem 2rem; border-radius: 8px;
             box-shadow: 0 2px 4px rgba(0,0,0,0.04); margin-bottom: 1.5rem;
             border: none; /* Hilangkan border default container */
         }
         .navbar-brand h1 { margin: 0; font-size: 1.5rem; color: #333; line-height: 1.2; } /* Atur line-height */
         .navbar-brand p { margin: 0; font-size: 0.8rem; color: #666; } /* Style caption */
         .navbar-profile { color: #666; font-size: 0.9rem; text-align: right; line-height: 1.4; } /* Atur line-height */

         /* Area Konten Utama */
         .content-area {
             background-color: #ffffff; padding: 2rem;
             border-radius: 8px;
             box-shadow: 0 4px 12px rgba(0, 0, 0, 0.05);
         }
         /* Sidebar */
         [data-testid="stSidebar"] {
             background-color: #ffffff; padding: 1rem;
             box-shadow: 2px 0 5px rgba(0,0,0,0.05);
         }
         /* Tombol Navigasi di Sidebar (Gaya baru) */
         /* Target link di dalam list sidebar */
        .st-emotion-cache-163zt31 {
             padding: 0; /* Hapus padding default list item */
        }
        .st-emotion-cache-163zt31 a {
             display: block; /* Buat link mengisi seluruh area */
             padding: 0.75rem 1rem; /* Atur padding link */
             border-radius: 6px;
             margin-bottom: 0.5rem;
             text-decoration: none;
             font-weight: 500;
             color: #333; /* Warna teks default */
             transition: background-color 0.2s, color 0.2s;
         }
         .st-emotion-cache-163zt31 a:hover {
             background-color: #f0f2f6; /* Warna hover */
             color: #007bff; /* Warna teks hover */
         }
         /* Target link yang sedang aktif (halaman saat ini) */
         .st-emotion-cache-163zt31 .st-emotion-cache- L2 { /* Selector ini mungkin perlu disesuaikan jika Streamlit update */
             background-color: #e6f2ff !important; /* Warna aktif */
             color: #0056b3 !important; /* Warna teks aktif */
             font-weight: bold;
         }

         /* Expander Status */
         [data-testid="stExpander"] details summary {
            font-weight: 500;
            color: #555;
         }
         </style>
         """, unsafe_allow_html=True
     )

# =====================================================================
# --- Fungsi Render Navbar ---
# =====================================================================
def display_navbar():
    """Menampilkan Navbar kustom dengan jam dan sapaan."""
    # Gunakan container agar bisa di-style sebagai navbar
    with st.container(): # class="st-emotion-cache-13ln4jf" akan ditarget CSS
        col_nav1, col_nav2 = st.columns([3, 1])

        with col_nav1:
            # Gunakan markdown untuk fleksibilitas styling
            st.markdown(f'<div class="navbar-brand"><h1>{APP_TITLE}</h1><p>{APP_SUBTITLE}<br>by {APP_GROUP_NAME}</p></div>', unsafe_allow_html=True)

        with col_nav2:
            # Ambil nama user dari session state
            user_name = st.session_state.get('last_logged_in_user', None)
            greeting = f"👋 Halo, {user_name}!" if user_name else "Selamat Datang!"

            # Dapatkan waktu lokal (WIB)
            try:
                current_time_jakarta = datetime.now(APP_TIMEZONE)
                time_str = current_time_jakarta.strftime("%H:%M:%S WIB")
            except Exception as e:
                print(f"Error mendapatkan waktu timezone: {e}")
                time_str = datetime.now().strftime("%H:%M:%S Lokal?") # Fallback

            st.markdown(f'<div class="navbar-profile">{greeting}<br>🕒 {time_str}</div>', unsafe_allow_html=True)
