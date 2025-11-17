"""
File Konfigurasi Aplikasi Absensi Wajah.
Menyimpan semua konstanta dan path file.
"""
import threading
import os
import pytz

# --- Konfigurasi Database & File ---
DB_FILE = "absensi.db"
DATASET_DIR = "dataset"
DLIB_PREDICTOR_PATH = "shape_predictor_68_face_landmarks.dat"

# --- Konfigurasi Model AI & Liveness ---
EAR_THRESH = 0.23           # Eye Aspect Ratio threshold
EAR_CONSEC_FRAMES = 3       # Jumlah frame mata harus tertutup
LIVENESS_GOAL = 2           # Jumlah kedipan yang dibutuhkan
FACE_RECOGNITION_TOLERANCE = 0.6 # Toleransi kecocokan (0.6 standar)

# Indeks landmark mata Dlib (kiri: 42-47, kanan: 36-41 -> array 0-based)
RIGHT_EYE_START_IDX, RIGHT_EYE_END_IDX = (36, 42) # Mata kanan
LEFT_EYE_START_IDX, LEFT_EYE_END_IDX = (42, 48) # Mata kiri

# --- Konfigurasi Aplikasi ---
APP_TIMEZONE = pytz.timezone('Asia/Jakarta')
APP_TITLE = "FaceInNow"
APP_SUBTITLE = "Absensi Cerdas untuk Generasi Pintar."
APP_GROUP_NAME = "Kelompok Penerbang Roket 🚀"

# --- Kunci Global (Global Locks) ---
# Kunci ini penting untuk mencegah error database saat diakses banyak thread
db_lock = threading.Lock()

# --- Inisialisasi Direktori ---
# Pastikan folder dataset ada saat modul ini diimpor
if not os.path.exists(DATASET_DIR):
    try:
        os.makedirs(DATASET_DIR)
        print(f"Folder '{DATASET_DIR}' dibuat.")
    except OSError as e:
        print(f"Error membuat folder '{DATASET_DIR}': {e}")
