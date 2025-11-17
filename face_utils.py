"""
Modul untuk fungsi terkait AI (Dlib, face_recognition)
dan kelas AttendanceProcessor untuk memproses video real-time.
"""
import dlib
import face_recognition
import cv2
import av
import numpy as np
import streamlit as st
from streamlit_webrtc import VideoProcessorBase
from scipy.spatial import distance as dist

# Impor dari file lain
from config import (
    DLIB_PREDICTOR_PATH, EAR_THRESH, EAR_CONSEC_FRAMES,
    LIVENESS_GOAL, FACE_RECOGNITION_TOLERANCE,
    LEFT_EYE_START_IDX, LEFT_EYE_END_IDX,
    RIGHT_EYE_START_IDX, RIGHT_EYE_END_IDX
)
# Impor fungsi DB yang diperlukan
from database import load_known_faces, log_attendance

# =====================================================================
# --- Fungsi Caching Model Dlib ---
# =====================================================================

@st.cache_resource # Gunakan cache_resource untuk objek seperti model
def get_dlib_models():
    """Memuat model dlib (detector & predictor) sekali saja."""
    print("Memuat model Dlib...")
    try:
        detector = dlib.get_frontal_face_detector()
        predictor = dlib.shape_predictor(DLIB_PREDICTOR_PATH)
        # Set status loading sukses
        if 'loading_status' in st.session_state:
            st.session_state.loading_status["dlib_load"] = "Model Liveness (Dlib) OK. ✅"
        return detector, predictor
    except Exception as e:
        print(f"Error memuat model Dlib: {e}")
        # Set status loading error
        if 'loading_status' in st.session_state:
            st.session_state.loading_status["dlib_load"] = f"Error Dlib: {e}."
        st.error(f"FATAL: Gagal memuat model Dlib dari: {DLIB_PREDICTOR_PATH}. Pastikan file ada!")
        # Hentikan eksekusi aplikasi jika model gagal dimuat
        st.stop()
        return None, None #

# =====================================================================
# --- Fungsi Helper AI (EAR) ---
# =====================================================================

def eye_aspect_ratio(eye):
    """Menghitung Eye Aspect Ratio (EAR) untuk deteksi kedipan."""
    # Jarak vertikal (antar kelopak)
    A = dist.euclidean(eye[1], eye[5])
    B = dist.euclidean(eye[2], eye[4])
    # Jarak horizontal (antar sudut mata)
    C = dist.euclidean(eye[0], eye[3])

    # Hindari pembagian dengan nol jika mata sangat dekat/tertutup rapat
    if C < 1e-3:
        return EAR_THRESH + 0.1 # Return nilai di atas threshold jika C=0

    ear_val = (A + B) / (2.0 * C)
    return ear_val

# =====================================================================
# --- Kelas Processor Video (Inti Absensi Real-time) ---
# =====================================================================

class AttendanceProcessor(VideoProcessorBase):
    """
    Kelas yang memproses setiap frame video dari webrtc_streamer.
    Melakukan deteksi wajah, liveness check (kedipan), pengenalan,
    memanggil fungsi log absensi, dan mengupdate UI via st.session_state.
    """
    def __init__(self, log_type: str):
        # Inisialisasi status internal processor
        self.log_type = log_type
        self.blink_counter = 0
        self.frame_counter = 0 # Counter frame mata tertutup
        self.liveness_proved = False
        self.current_user_id = None
        self.current_name = "Tidak Dikenal"
        self.log_recorded = False # Flag apakah log sudah dicatat di sesi ini

        # Muat data wajah dan model AI (menggunakan cache)
        # Ini penting agar setiap instance processor punya akses ke data/model terbaru
        print(f"Processor instance created for log_type: {self.log_type}")
        self.known_encodings, self.known_user_ids, self.user_id_to_name_map = load_known_faces()
        self.detector, self.predictor = get_dlib_models()

    def _reset_state_on_no_face(self):
        """Mereset status jika tidak ada wajah terdeteksi."""
        # Hanya reset jika ada perubahan state, untuk efisiensi update UI
        if self.liveness_proved or self.blink_counter > 0 or self.current_user_id is not None:
            self.blink_counter = 0
            self.frame_counter = 0
            self.liveness_proved = False
            self.current_user_id = None
            self.current_name = "Tidak Dikenal"
            self.log_recorded = False
            # Update UI state
            st.session_state.liveness_status_message = "Tidak ada wajah terdeteksi."
            # Reset progress bar jika ada (opsional)
            # if 'blink_progress' in st.session_state: st.session_state.blink_progress = 0

    def recv(self, frame: av.VideoFrame) -> av.VideoFrame:
        """Fungsi utama yang dipanggil untuk memproses setiap frame video."""
        frm = frame.to_ndarray(format="bgr24") # Konversi ke format OpenCV
        gray = cv2.cvtColor(frm, cv2.COLOR_BGR2GRAY) # Konversi ke grayscale untuk Dlib
        rects = self.detector(gray, 0) # Deteksi wajah

        # Ambil status UI terakhir untuk pembanding
        last_status_message = st.session_state.get('liveness_status_message', "")
        status_message = last_status_message # Defaultnya sama

        if len(rects) == 0:
            self._reset_state_on_no_face() # Panggil fungsi reset
        else:
            # Asumsi hanya proses wajah pertama yang terdeteksi
            rect = rects[0]
            (x, y, w, h) = (rect.left(), rect.top(), rect.width(), rect.height())
            box_color = (0, 0, 255) # Default: Merah (belum verified)

            # --- 1. Liveness Detection ---
            shape = self.predictor(gray, rect)
            shape_np = np.array([(shape.part(i).x, shape.part(i).y) for i in range(68)])

            leftEye = shape_np[LEFT_EYE_START_IDX:LEFT_EYE_END_IDX]
            rightEye = shape_np[RIGHT_EYE_START_IDX:RIGHT_EYE_END_IDX]
            ear = (eye_aspect_ratio(leftEye) + eye_aspect_ratio(rightEye)) / 2.0

            if ear < EAR_THRESH:
                self.frame_counter += 1
            else:
                # Cek jika baru saja membuka mata setelah tertutup cukup lama
                if self.frame_counter >= EAR_CONSEC_FRAMES:
                    # Hanya increment jika liveness belum terbukti
                    if not self.liveness_proved:
                        self.blink_counter += 2
                        print(f"!!! KEDIPAN TERDETEKSI !!! Counter = {self.blink_counter}") # DEBUG
                self.frame_counter = 0 # Reset frame counter

            # Update status liveness hanya jika belum terbukti
            if not self.liveness_proved:
                status_message = f"Silakan Kedip ({self.blink_counter}/{LIVENESS_GOAL})"
                if self.blink_counter >= LIVENESS_GOAL:
                    self.liveness_proved = True
                    status_message = "Wajah Terverifikasi! ✅ Mencocokkan..." # Update pesan

            # --- 2. Recognition & Logging (Jika Liveness OK) ---
            if self.liveness_proved:
                box_color = (0, 255, 0) # Ganti kotak jadi Hijau

                # Lakukan pengenalan hanya jika nama belum diketahui
                if self.current_user_id is None:
                    rgb_frame = cv2.cvtColor(frm, cv2.COLOR_BGR2RGB) # face_recognition butuh RGB
                    face_location = [(y, x + w, y + h, x)] # Konversi format Dlib ke face_recognition
                    face_encodings = face_recognition.face_encodings(rgb_frame, face_location)

                    if face_encodings:
                        current_encoding = face_encodings[0]
                        if self.known_encodings: # Pastikan ada data pembanding
                            matches = face_recognition.compare_faces(
                                self.known_encodings, current_encoding, tolerance=FACE_RECOGNITION_TOLERANCE
                            )
                            face_distances = face_recognition.face_distance(self.known_encodings, current_encoding)
                            best_match_index = np.argmin(face_distances)

                            if matches[best_match_index]:
                                self.current_user_id = self.known_user_ids[best_match_index]
                                self.current_name = self.user_id_to_name_map.get(self.current_user_id, "Nama Error?")
                            else:
                                self.current_name = "Wajah Tidak Dikenal"
                        else:
                            self.current_name = "DB Encoding Kosong"
                    else:
                        self.current_name = "Gagal Encoding Wajah"

                # Jika user sudah dikenali, coba log absensi
                if self.current_user_id is not None:
                    nama_asli = self.user_id_to_name_map.get(self.current_user_id, 'Nama Error?')
                    # Coba log hanya jika belum tercatat di sesi ini
                    if not self.log_recorded:
                        log_success = log_attendance(self.current_user_id, self.log_type)
                        if log_success:
                            self.log_recorded = True
                            self.current_name = f"{nama_asli} (Absen {self.log_type} OK!)"
                            status_message = "Absen Berhasil Dicatat!"
                            st.session_state.last_logged_in_user = nama_asli # Update sapaan
                        else:
                            # Log ditolak (duplikat/spam)
                            self.current_name = f"{nama_asli} (Sudah Absen {self.log_type}!)"
                            status_message = "Log ditolak (duplikat/spam)."
                            self.log_recorded = True # Anggap sudah "tercatat" (gagalnya)
                            st.session_state.last_logged_in_user = nama_asli # Update sapaan juga

            # --- Update UI State (Hanya jika pesan berubah) ---
            if status_message != last_status_message:
                st.session_state.liveness_status_message = status_message

            # --- Gambar di Frame ---
            cv2.rectangle(frm, (x, y), (x + w, y + h), box_color, 2)
            cv2.rectangle(frm, (x, y - 35), (x + w, y), box_color, cv2.FILLED)
            cv2.putText(frm, self.current_name, (x + 6, y - 6), cv2.FONT_HERSHEY_DUPLEX, 0.8, (255, 255, 255), 1)

        return av.VideoFrame.from_ndarray(frm, format="bgr24")