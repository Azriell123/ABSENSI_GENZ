"""
Modul untuk semua interaksi dengan database SQLite (absensi.db).
Mencakup pembuatan tabel, CRUD user/encoding/log, dan pengambilan laporan.
"""
import sqlite3
import pickle
import numpy as np
import pandas as pd
from datetime import datetime, timedelta, time
import streamlit as st # Diperlukan untuk caching dan error handling UI
from io import BytesIO # Untuk export Excel
import openpyxl # Diperlukan pandas untuk menulis .xlsx

# Impor dari file konfigurasi
from config import DB_FILE, db_lock, APP_TIMEZONE

# =====================================================================
# --- Fungsi Koneksi & Setup Tabel ---
# =====================================================================

def create_connection():
    """Membuat koneksi thread-safe ke database SQLite."""
    conn = None
    try:
        # check_same_thread=False WAJIB untuk Streamlit/WebRTC
        conn = sqlite3.connect(DB_FILE, check_same_thread=False)
        return conn
    except sqlite3.Error as e:
        print(f"Error koneksi DB: {e}")
        # Tampilkan error ke pengguna jika gagal konek DB
        st.error(f"FATAL: Gagal terhubung ke database ({DB_FILE}): {e}")
        return None

def create_tables():
    """Membuat tabel Users, Encodings, dan Attendance_Logs jika belum ada."""
    conn = create_connection()
    if conn is None:
        print("Koneksi DB tidak valid untuk create_tables.")
        return # Tidak bisa lanjut jika koneksi gagal

    with db_lock:
        cursor = conn.cursor()
        try:
            # Users: Menyimpan info dasar pengguna
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS Users (
                    user_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    npm TEXT NOT NULL UNIQUE,
                    nama TEXT NOT NULL
                );
            """)
            # Encodings: Menyimpan data wajah dan asal file
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS Encodings (
                    encoding_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    encoding_data BLOB NOT NULL,
                    source_image_filename TEXT,
                    FOREIGN KEY (user_id) REFERENCES Users (user_id) ON DELETE CASCADE
                );
            """)
            # Attendance_Logs: Menyimpan catatan absensi masuk/pulang
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS Attendance_Logs (
                    log_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                    log_type TEXT NOT NULL CHECK(log_type IN ('masuk', 'pulang')),
                    FOREIGN KEY (user_id) REFERENCES Users (user_id) ON DELETE CASCADE
                );
            """)
            # Indeks untuk mempercepat query (opsional tapi bagus)
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_user_id_encodings ON Encodings(user_id);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_user_id_logs ON Attendance_Logs(user_id);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_timestamp_logs ON Attendance_Logs(timestamp);")

            conn.commit()
            print("Tabel database berhasil dicek/dibuat.")
        except sqlite3.Error as e:
            print(f"Error saat membuat tabel: {e}")
            st.error(f"Gagal memverifikasi/membuat struktur database: {e}")
        finally:
            if conn:
                conn.close()

# =====================================================================
# --- Fungsi Cache untuk Data Wajah ---
# =====================================================================

@st.cache_data(ttl=600) # Cache data selama 10 menit
def load_known_faces():
    """Memuat semua encoding, user_id, dan mapping id-ke-nama dari DB."""
    conn = create_connection()
    if conn is None:
        # Set status loading error di session state
        if 'loading_status' in st.session_state:
            st.session_state.loading_status["db_load"] = "Error DB: Gagal koneksi."
        return [], [], {} # Kembalikan data kosong

    known_encodings = []
    known_user_ids = []
    user_id_to_name_map = {}

    with db_lock:
        cursor = conn.cursor()
        try:
            # Ambil Encodings
            cursor.execute("SELECT user_id, encoding_data FROM Encodings")
            enc_rows = cursor.fetchall()
            for row in enc_rows:
                try:
                    known_encodings.append(pickle.loads(row[1]))
                    known_user_ids.append(row[0])
                except pickle.UnpicklingError:
                    print(f"Warning: Gagal memuat encoding untuk user_id {row[0]}, data mungkin korup.")
                    st.warning(f"Gagal memuat encoding untuk user_id {row[0]}")


            # Ambil Users untuk mapping
            cursor.execute("SELECT user_id, nama FROM Users")
            user_rows = cursor.fetchall()
            for row in user_rows:
                user_id_to_name_map[row[0]] = row[1]

            # Set status loading sukses di session state
            if 'loading_status' in st.session_state:
                 st.session_state.loading_status["db_load"] = f"Muat {len(known_encodings)} data encoding sukses. ✅"
            return known_encodings, known_user_ids, user_id_to_name_map

        except sqlite3.Error as e:
            print(f"Error DB saat load data wajah: {e}")
            if 'loading_status' in st.session_state:
                st.session_state.loading_status["db_load"] = f"Error DB: {e}"
            return [], [], {}
        finally:
            if conn:
                conn.close()

# =====================================================================
# --- Fungsi CRUD User & Encoding ---
# =====================================================================

def add_user_to_db(npm: str, nama: str) -> int | None:
    """Menambah user baru jika NPM belum ada, mengembalikan user_id."""
    conn = create_connection()
    if conn is None: return None
    user_id_result = None
    with db_lock:
        cursor = conn.cursor()
        try:
            # Cek dulu apakah NPM sudah ada
            cursor.execute("SELECT user_id FROM Users WHERE npm = ?", (npm,))
            existing_user = cursor.fetchone()
            if existing_user:
                user_id_result = existing_user[0] # Jika sudah ada, kembalikan ID-nya
            else:
                # Jika belum ada, baru insert
                cursor.execute("INSERT INTO Users (npm, nama) VALUES (?, ?)", (npm, nama))
                conn.commit()
                user_id_result = cursor.lastrowid # Ambil ID user yang baru dibuat
        except sqlite3.Error as e:
            st.error(f"DB error (add_user): {e}")
            user_id_result = None
        finally:
            if conn: conn.close()
    return user_id_result

def add_encoding_to_db(user_id: int, encoding: np.ndarray, filename: str):
    """Menyimpan encoding wajah dan nama file sumbernya."""
    conn = create_connection()
    if conn is None: return False # Kembalikan status gagal
    success = False
    with db_lock:
        cursor = conn.cursor()
        try:
            encoding_blob = pickle.dumps(encoding)
            cursor.execute("INSERT INTO Encodings (user_id, encoding_data, source_image_filename) VALUES (?, ?, ?)",
                           (user_id, encoding_blob, filename))
            conn.commit()
            success = True
            # Hapus cache data wajah agar yang baru dimuat saat diperlukan
            load_known_faces.clear()
        except sqlite3.Error as e:
            st.error(f"DB error (add_encoding): {e}")
            success = False
        finally:
            if conn: conn.close()
    return success

def get_user_details_by_name(nama: str) -> tuple[int | None, str | None]:
    """Mengambil user_id dan npm berdasarkan nama."""
    conn = create_connection()
    if conn is None: return None, None
    user_id, npm = None, None
    with db_lock:
        cursor = conn.cursor()
        try:
            cursor.execute("SELECT user_id, npm FROM Users WHERE nama = ?", (nama,))
            result = cursor.fetchone()
            if result: user_id, npm = result
        except sqlite3.Error as e: st.error(f"DB error (get_user_details): {e}")
        finally:
             if conn: conn.close()
    return user_id, npm

def get_user_encodings(user_id: int) -> list:
    """Mengambil daftar dict {'id': encoding_id, 'filename': source_image_filename}."""
    conn = create_connection()
    if conn is None: return []
    encodings_list = []
    with db_lock:
        cursor = conn.cursor()
        try:
            cursor.execute("SELECT encoding_id, source_image_filename FROM Encodings WHERE user_id = ?", (user_id,))
            rows = cursor.fetchall()
            encodings_list = [{"id": row[0], "filename": row[1]} for row in rows]
        except sqlite3.Error as e: st.error(f"DB error (get_encodings): {e}")
        finally:
             if conn: conn.close()
    return encodings_list

def delete_encoding(encoding_id: int) -> bool:
    """Menghapus satu encoding berdasarkan encoding_id."""
    conn = create_connection()
    if conn is None: return False
    success = False
    with db_lock:
        cursor = conn.cursor()
        try:
            cursor.execute("DELETE FROM Encodings WHERE encoding_id = ?", (encoding_id,))
            conn.commit()
            if cursor.rowcount > 0:
                success = True
                print(f"Enc ID {encoding_id} dihapus.")
                load_known_faces.clear() # Hapus cache
            else: print(f"Enc ID {encoding_id} tidak ditemukan.")
        except sqlite3.Error as e: st.error(f"DB error (delete_encoding): {e}")
        finally:
             if conn: conn.close()
    return success

# =====================================================================
# --- Fungsi Absensi & Laporan ---
# =====================================================================

def log_attendance(user_id: int, log_type: str) -> bool:
    """Mencatat log absensi ('masuk'/'pulang') dengan logika anti-spam."""
    conn = create_connection()
    if conn is None: return False
    log_result = False
    with db_lock:
        cursor = conn.cursor()
        try:
            cursor.execute("SELECT timestamp, log_type FROM Attendance_Logs WHERE user_id = ? ORDER BY timestamp DESC LIMIT 1", (user_id,))
            last_log = cursor.fetchone()
            can_log = False
            now = datetime.now()

            if last_log is None: can_log = True
            else:
                try:
                    # Coba parsing dengan format yang mungkin disimpan SQLite
                    last_log_time_str = last_log[0]
                    last_log_time = datetime.strptime(last_log_time_str, '%Y-%m-%d %H:%M:%S.%f') # Jika ada mikrodetik
                except ValueError:
                    try:
                        last_log_time = datetime.strptime(last_log_time_str, '%Y-%m-%d %H:%M:%S') # Format tanpa mikrodetik
                    except ValueError:
                         # Fallback ke fromisoformat jika formatnya standar ISO
                         last_log_time = datetime.fromisoformat(last_log_time_str)

                last_log_type = last_log[1]
                time_since_last = now - last_log_time

                if time_since_last < timedelta(minutes=1): log_result = False; print(f"Log DITOLAK (SPAM): User {user_id}")
                elif last_log_type != log_type: can_log = True
                elif time_since_last > timedelta(hours=5): can_log = True
                else: log_result = False; print(f"Log DITOLAK (DUPLIKAT): User {user_id}")

            if can_log:
                # Simpan waktu saat ini (UTC) ke DB
                cursor.execute("INSERT INTO Attendance_Logs (user_id, log_type, timestamp) VALUES (?, ?, ?)",
                               (user_id, log_type, datetime.utcnow())) # Simpan UTC
                conn.commit()
                log_result = True
                print(f"Log OK: User {user_id}, Tipe: {log_type}")

        except sqlite3.Error as e: st.error(f"DB error saat log: {e}"); log_result = False
        except Exception as e_parse: st.error(f"Error parsing timestamp: {e_parse}"); log_result = False # Tangkap error parsing
        finally:
             if conn: conn.close()
    return log_result

def get_attendance_report(start_date=None, end_date=None, selected_names=None) -> pd.DataFrame:
    """Mengambil dan memproses data absensi menjadi laporan dengan durasi."""
    conn = create_connection()
    if conn is None: return pd.DataFrame()

    df_result = pd.DataFrame()
    with db_lock:
        try:
            # --- Query SQL ---
            query = """
                SELECT u.user_id, u.nama, u.npm, l.timestamp, l.log_type
                FROM Attendance_Logs l
                JOIN Users u ON l.user_id = u.user_id
            """
            filters = []
            params = []
            # Tambahkan filter
            if start_date and end_date:
                # Filter berdasarkan UTC di database
                start_dt_utc = datetime.combine(start_date, time.min)
                end_dt_utc = datetime.combine(end_date, time.max)
                filters.append("l.timestamp BETWEEN ? AND ?")
                params.extend([start_dt_utc.strftime('%Y-%m-%d %H:%M:%S'), end_dt_utc.strftime('%Y-%m-%d %H:%M:%S')])
            if selected_names:
                placeholders = ','.join('?' for _ in selected_names)
                filters.append(f"u.nama IN ({placeholders})")
                params.extend(selected_names)

            if filters: query += " WHERE " + " AND ".join(filters)
            # Urutkan untuk memudahkan proses grouping durasi
            query += " ORDER BY u.user_id, l.timestamp ASC"

            df_logs = pd.read_sql_query(query, conn, params=params, parse_dates=['timestamp']) # Langsung parse

            if df_logs.empty: return pd.DataFrame()

            # --- Hitung Durasi ---
            # 1. Konversi ke Waktu Lokal (WIB) SETELAH data diambil
            try:
                df_logs['timestamp'] = df_logs['timestamp'].dt.tz_localize('UTC').dt.tz_convert(APP_TIMEZONE)
            except TypeError: # Handle jika sudah ada timezone
                df_logs['timestamp'] = df_logs['timestamp'].dt.tz_convert(APP_TIMEZONE)

            # 2. Buat kolom tanggal lokal
            df_logs['tanggal'] = df_logs['timestamp'].dt.date

            def calculate_duration(group):
                """Fungsi internal untuk menghitung durasi per user per hari."""
                in_time = group[group['log_type'] == 'masuk']['timestamp'].min()
                out_time = group[group['log_type'] == 'pulang']['timestamp'].max()
                duration_text = '-'
                if pd.notna(in_time) and pd.notna(out_time) and out_time > in_time:
                    duration = out_time - in_time
                    total_seconds = duration.total_seconds()
                    hours, remainder = divmod(total_seconds, 3600)
                    minutes, _ = divmod(remainder, 60) # Ambil menit saja
                    duration_text = f"{int(hours):02d}:{int(minutes):02d}" # Format Jam:Menit

                first_in_ts = in_time.strftime('%H:%M:%S') if pd.notna(in_time) else '-'
                last_out_ts = out_time.strftime('%H:%M:%S') if pd.notna(out_time) else '-'

                user_info = group.iloc[0]
                return pd.Series({
                    'Nama': user_info['nama'],
                    'NPM': user_info['npm'],
                    'Tanggal': user_info['tanggal'],
                    'Jam Masuk': first_in_ts,
                    'Jam Pulang': last_out_ts,
                    'Durasi (Jam:Menit)': duration_text, # Update nama kolom
                })

            # Terapkan fungsi ke group
            # Handle error jika apply menghasilkan error (misal group kosong setelah filter)
            try:
                df_duration = df_logs.groupby(['user_id', 'tanggal'], group_keys=False).apply(calculate_duration)
            except Exception as apply_err:
                 print(f"Error saat apply calculate_duration: {apply_err}")
                 return pd.DataFrame() # Kembalikan df kosong jika apply gagal

            if df_duration.empty: return pd.DataFrame()

            # Urutkan dan format hasil
            df_result = df_duration.sort_values(by=['Tanggal', 'Nama'], ascending=[False, True]).reset_index(drop=True)
            df_result['Tanggal'] = pd.to_datetime(df_result['Tanggal']).dt.strftime('%Y-%m-%d')

        except Exception as e:
            st.error(f"Gagal memproses laporan: {e}")
            import traceback
            traceback.print_exc()
            df_result = pd.DataFrame()
        finally:
            if conn: conn.close()
    return df_result

def delete_all_logs() -> bool:
    """Menghapus SEMUA log dari tabel Attendance_Logs."""
    conn = create_connection()
    if conn is None: return False
    success = False
    with db_lock:
        try:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM Attendance_Logs")
            conn.commit()
            # Verifikasi
            cursor.execute("SELECT COUNT(*) FROM Attendance_Logs")
            count = cursor.fetchone()[0]
            success = (count == 0)
            print(f"Hasil hapus semua log: {'Berhasil' if success else 'Gagal'}")
        except sqlite3.Error as e: st.error(f"DB error (delete_logs): {e}")
        finally:
             if conn: conn.close()
    return success
