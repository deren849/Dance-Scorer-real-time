"""
cek_library.py - Cek apakah komputer kamu siap untuk proyek Penilaian Tari.

Cara pakai (di dalam folder proyek, venv sudah aktif):
    python cek_library.py                 # cek semua, termasuk webcam
    python cek_library.py --tanpa-webcam  # lewati tes webcam
"""

import os
import sys
import platform

# Sembunyikan pesan bawaan yang bikin output berantakan
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
os.environ.setdefault("OPENCV_LOG_LEVEL", "OFF")
import urllib.request
from pathlib import Path
from importlib import metadata

# ---------------------------------------------------------------- pengaturan
FOLDER_MODEL = Path(__file__).parent / "models"
NAMA_MODEL = "pose_landmarker_lite.task"
URL_MODEL = (
    "https://storage.googleapis.com/mediapipe-models/pose_landmarker/"
    "pose_landmarker_lite/float16/latest/pose_landmarker_lite.task"
)
PYTHON_MIN = (3, 9)
PYTHON_MAKS = (3, 14)  # versi tertinggi yang didukung mediapipe saat ini

# (nama import, nama paket di pip, versi minimal, wajib?)
LIBRARY = [
    ("mediapipe", "mediapipe", "0.10.30", True),
    ("cv2", None, "4.8", True),  # nama paket opencv bisa macam-macam, dicek terpisah
    ("numpy", "numpy", "1.24", True),
    ("pygame", "pygame-ce", "2.5", False),
]
PAKET_OPENCV = [
    "opencv-python",
    "opencv-contrib-python",
    "opencv-python-headless",
    "opencv-contrib-python-headless",
]

hasil = {"ok": 0, "peringatan": 0, "gagal": 0}


def ok(pesan):
    hasil["ok"] += 1
    print(f"  [OK]         {pesan}")


def peringatan(pesan, saran=None):
    hasil["peringatan"] += 1
    print(f"  [PERINGATAN] {pesan}")
    if saran:
        print(f"               -> {saran}")


def gagal(pesan, saran=None):
    hasil["gagal"] += 1
    print(f"  [GAGAL]      {pesan}")
    if saran:
        print(f"               -> {saran}")


def judul(teks):
    print(f"\n== {teks} ==")


def ke_angka(versi):
    """'0.10.32' -> (0, 10, 32). Bagian yang bukan angka diabaikan."""
    angka = []
    for bagian in versi.split("."):
        digit = "".join(c for c in bagian if c.isdigit())
        if not digit:
            break
        angka.append(int(digit))
    return tuple(angka)


def versi_paket(nama):
    try:
        return metadata.version(nama)
    except metadata.PackageNotFoundError:
        return None


# ---------------------------------------------------------------- 1. Python
def cek_python():
    judul("1. Python")
    v = sys.version_info
    teks = f"Python {v.major}.{v.minor}.{v.micro} ({platform.architecture()[0]})"
    if (v.major, v.minor) < PYTHON_MIN:
        gagal(teks + " terlalu lama", "Instal Python 3.12 dari python.org")
    elif (v.major, v.minor) > PYTHON_MAKS:
        gagal(teks + " terlalu baru untuk mediapipe", "Pakai Python 3.12 untuk proyek ini")
    else:
        ok(teks)

    if platform.architecture()[0] != "64bit":
        gagal("Python kamu 32-bit, mediapipe butuh 64-bit", "Instal ulang Python versi 64-bit")

    if sys.prefix == sys.base_prefix:
        peringatan(
            "Kamu tidak sedang di dalam virtual environment (venv)",
            "Tidak wajib, tapi disarankan. Lihat PANDUAN_INSTAL.md langkah 2",
        )
    else:
        ok(f"venv aktif: {sys.prefix}")


# ---------------------------------------------------------------- 2-4. Library
def cek_library():
    judul("2. Library")
    for nama_import, nama_pip, minimal, wajib in LIBRARY:
        try:
            modul = __import__(nama_import)
        except Exception as e:  # ImportError atau error lain saat import
            pesan = f"{nama_import} belum terpasang ({type(e).__name__})"
            saran = f"python -m pip install {nama_pip or 'mediapipe'}"
            (gagal if wajib else peringatan)(
                pesan + ("" if wajib else " - opsional, dipakai nanti untuk musik"), saran
            )
            continue

        versi = getattr(modul, "__version__", None) or (nama_pip and versi_paket(nama_pip)) or "?"
        if versi != "?" and ke_angka(versi) < ke_angka(minimal):
            (gagal if wajib else peringatan)(
                f"{nama_import} {versi} terlalu lama (minimal {minimal})",
                f"python -m pip install --upgrade {nama_pip or 'mediapipe'}",
            )
        else:
            ok(f"{nama_import} {versi}")

    judul("3. Bentrok OpenCV")
    terpasang = [p for p in PAKET_OPENCV if versi_paket(p)]
    if not terpasang:
        gagal("Tidak ada paket OpenCV", "python -m pip install mediapipe (OpenCV ikut terpasang)")
    elif len(terpasang) == 1:
        ok(f"Hanya satu paket OpenCV: {terpasang[0]}")
    else:
        peringatan(
            "Ada beberapa paket OpenCV sekaligus: " + ", ".join(terpasang),
            "Ini bisa bikin cv2 error/aneh. Perbaiki dengan:\n"
            "                  python -m pip uninstall -y " + " ".join(terpasang) + "\n"
            "                  python -m pip install opencv-contrib-python",
        )
    if any("headless" in p for p in terpasang):
        peringatan(
            "Versi 'headless' OpenCV tidak bisa membuka jendela (cv2.imshow)",
            "Kita butuh jendela untuk tampilan webcam, jadi hapus versi headless (lihat di atas)",
        )


# ---------------------------------------------------------------- 5. Tasks API
def cek_tasks_api():
    judul("4. MediaPipe Tasks API")
    try:
        import mediapipe as mp
        from mediapipe.tasks.python import vision

        for nama in ("PoseLandmarker", "PoseLandmarkerOptions", "RunningMode"):
            if not hasattr(vision, nama):
                raise AttributeError(nama)
        ok("PoseLandmarker tersedia")
        if not hasattr(mp, "solutions"):
            print("               (Catatan: mp.solutions sudah dihapus di versi baru.")
            print("                Tutorial lama yang pakai mp.solutions.pose tidak akan jalan,")
            print("                proyek kita pakai Tasks API, jadi aman.)")
        return True
    except Exception as e:
        gagal(f"Tasks API tidak bisa dipakai: {e}", "python -m pip install --upgrade mediapipe")
        return False


# ---------------------------------------------------------------- 6-7. Model
def cek_model(api_ok):
    judul("5. Model pose")
    path = FOLDER_MODEL / NAMA_MODEL
    if not path.exists():
        jawab = input(f"  Model belum ada di {path}.\n  Unduh sekarang (~6 MB)? [y/n] ")
        if jawab.strip().lower() not in ("y", "ya", "yes"):
            print()
            gagal("Model belum diunduh", f"Unduh manual dari:\n               {URL_MODEL}\n"
                                          f"               lalu simpan ke {path}")
            return
        try:
            FOLDER_MODEL.mkdir(exist_ok=True)
            print("  Mengunduh...")
            urllib.request.urlretrieve(URL_MODEL, path)
        except Exception as e:
            path.unlink(missing_ok=True)
            gagal(f"Gagal mengunduh: {e}", "Cek koneksi internet, atau unduh manual (link di atas)")
            return

    ukuran = path.stat().st_size / 1_000_000
    ok(f"File model ada ({ukuran:.1f} MB)")

    if not api_ok:
        return
    try:
        import numpy as np
        import mediapipe as mp
        from mediapipe.tasks import python as mp_python
        from mediapipe.tasks.python import vision

        opsi = vision.PoseLandmarkerOptions(
            base_options=mp_python.BaseOptions(model_asset_path=str(path)),
            running_mode=vision.RunningMode.IMAGE,
        )
        with vision.PoseLandmarker.create_from_options(opsi) as detektor:
            gambar = mp.Image(image_format=mp.ImageFormat.SRGB,
                              data=np.zeros((256, 256, 3), dtype=np.uint8))
            detektor.detect(gambar)
        ok("Model berhasil dimuat dan dijalankan")
    except Exception as e:
        gagal(f"Model gagal dijalankan: {e}",
              "Hapus file model lalu jalankan skrip ini lagi untuk unduh ulang")


# ---------------------------------------------------------------- 8. Webcam
def cek_webcam():
    judul("6. Webcam")
    try:
        import cv2
    except Exception:
        gagal("OpenCV tidak bisa di-import, webcam tidak bisa dites")
        return

    # Di Windows, CAP_DSHOW biasanya lebih cepat membuka webcam
    backend = cv2.CAP_DSHOW if sys.platform.startswith("win") else cv2.CAP_ANY
    cam = cv2.VideoCapture(0, backend)
    if not cam.isOpened():
        gagal("Webcam (index 0) tidak bisa dibuka",
              "Tutup aplikasi lain yang memakai kamera (Zoom, Meet, dll),\n"
              "               dan cek izin kamera di pengaturan privasi OS")
        return

    berhasil, frame = cam.read()
    lebar = cam.get(cv2.CAP_PROP_FRAME_WIDTH)
    tinggi = cam.get(cv2.CAP_PROP_FRAME_HEIGHT)
    fps = cam.get(cv2.CAP_PROP_FPS)
    cam.release()

    if not berhasil or frame is None:
        gagal("Webcam terbuka tapi tidak memberi gambar", "Coba cabut-pasang kamera atau restart")
    else:
        ok(f"Webcam jalan: {int(lebar)}x{int(tinggi)}, ~{fps:.0f} fps")


# ---------------------------------------------------------------- utama
def main():
    print("Cek kesiapan proyek Penilaian Tari")
    print(f"Sistem: {platform.system()} {platform.release()}")

    cek_python()
    cek_library()
    api_ok = cek_tasks_api()
    cek_model(api_ok)
    if "--tanpa-webcam" not in sys.argv:
        cek_webcam()

    print("\n== Ringkasan ==")
    print(f"  {hasil['ok']} OK, {hasil['peringatan']} peringatan, {hasil['gagal']} gagal")
    if hasil["gagal"] == 0:
        print("  Siap! Kita bisa lanjut ke langkah 1 (skeleton dari webcam).")
    else:
        print("  Perbaiki yang [GAGAL] dulu, lalu jalankan skrip ini lagi.")
    sys.exit(1 if hasil["gagal"] else 0)


if __name__ == "__main__":
    main()