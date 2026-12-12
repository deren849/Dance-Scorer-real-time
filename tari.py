import os
import sys
import time
import argparse
from pathlib import Path

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
os.environ.setdefault("OPENCV_LOG_LEVEL", "ERROR")

import cv2
import numpy as np
import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision

FOLDER = Path(__file__).resolve().parent
MODEL_BAWAAN = FOLDER / "models" / "pose_landmarker_lite.task"
NAMA_JENDELA = "Penilaian Tari"

TINGGI_TAMPILAN = 540   # tinggi gambar video & webcam di layar (piksel)
JENDELA_TELAT = 0.6     # detik: toleransi kalau kamu telat mengikuti
JENDELA_CEPAT = 0.2     # detik: toleransi kalau kamu lebih cepat
SUDUT_SEMPURNA = 15     # beda arah <= 15 derajat  -> nilai penuh
SUDUT_NOL = 75          # beda arah >= 75 derajat  -> nilai nol
VIS_MIN = 0.5           # titik dengan visibility di bawah ini dianggap tidak terlihat
HITUNG_MUNDUR = 3       # detik bersiap sebelum mulai
VERSI_CACHE = 1         # naikkan kalau format file .pose.npz diubah

# Warna dalam format BGR (biru, hijau, merah) seperti yang dipakai OpenCV
HIJAU = (80, 220, 80)
KUNING = (0, 200, 255)
MERAH = (60, 60, 230)
PUTIH = (255, 255, 255)
ABU = (150, 150, 150)
HITAM = (0, 0, 0)

HIDUNG = 0
BAHU_KI, BAHU_KA = 11, 12
SIKU_KI, SIKU_KA = 13, 14
TANGAN_KI, TANGAN_KA = 15, 16
PINGGUL_KI, PINGGUL_KA = 23, 24
LUTUT_KI, LUTUT_KA = 25, 26
KAKI_KI, KAKI_KA = 27, 28
TENGAH_BAHU, TENGAH_PINGGUL = 33, 34
JUMLAH_TITIK = 35

SEGMEN = [
     (BAHU_KI, SIKU_KI, "tangan_ki"),
    (SIKU_KI, TANGAN_KI, "tangan_ki"),
    (BAHU_KA, SIKU_KA, "tangan_ka"),
    (SIKU_KA, TANGAN_KA, "tangan_ka"),
    (PINGGUL_KI, LUTUT_KI, "kaki_ki"),
    (LUTUT_KI, KAKI_KI, "kaki_ki"),
    (PINGGUL_KA, LUTUT_KA, "kaki_ka"),
    (LUTUT_KA, KAKI_KA, "kaki_ka"),
    (TENGAH_PINGGUL, TENGAH_BAHU, "badan"),
]
AWAL = np.array([s[0] for s in SEGMEN])
AKHIR = np.array([s[1] for s in SEGMEN])
KELOMPOK = ["tangan_ki", "tangan_ka", "kaki_ki", "kaki_ka", "badan"]

GARIS_HIASAN = [(BAHU_KI, BAHU_KA), (PINGGUL_KI, PINGGUL_KA),
                (BAHU_KI, PINGGUL_KI), (BAHU_KA, PINGGUL_KA)]

def buat_detektor(path_model):
    opsi = vision.PoseLandmarkerOptions(
        base_options=mp_python.BaseOptions(model_asset_path=str(path_model)),
        running_mode=vision.RunningMode.VIDEO,
        num_poses=1
    )
    return vision.PoseLandmarker.create_from_options(opsi)

def deteksi(detektor, frame_bgr, waktu_ms):
    rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
    gambar = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
    hasil = detektor.detect_for_video(gambar, waktu_ms)
    if not hasil.pose_landmarks:
        return None

    titik = np.zeros((JUMLAH_TITIK, 3), dtype=np.float32)
    for i, p in enumerate(hasil.pose_landmarks[0]):
        vis = p.visibility if p.visibility is not None else 1.0
        titik[i] = (p.x, p.y, vis)
    for tengah, a, b in ((TENGAH_BAHU, BAHU_KI, BAHU_KA),
                         (TENGAH_PINGGUL, PINGGUL_KI, PINGGUL_KA)):
        titik[tengah, :2] = (titik[a, :2] + titik[b, :2]) / 2
        titik[tengah, 2] = min(titik[a, 2], titik[b, 2])
    return titik

class Jam:
    def __init__(self):
        self.mulai = time.perf_counter()
        self.terakhir = -1

    def ms(self):
        t = int((time.perf_counter() - self.mulai) * 1000)
        if t <= self.terakhir:
            t = self.terakhir + 1
        self.terakhir = t
        return t

def proses_refrensi(path_video, path_model):
    path_cache = path_video.with_suffix(".pose.npz")

    if path_cache.exists() and path_cache.stat().st_mtime >= path_video.stat().st_mtime:
        data = np.load(path_cache)
        if int(data["versi"]) == VERSI_CACHE:
            print(f"Memakai pose tersimpan: {path_cache.name}")
            return {k: data[k] for k in ("titik", "ada", "fps", "aspek")}

    cap = cv2.VideoCapture(str(path_video))
    if not cap.isOpened():
        sys.exit(f"Video tidak bisa dibuka: {path_video}")

    fps = cap.get(cv2.CAP_PROP_FPS)
    if not fps or fps < 1 or fps > 240:
        fps = 30.0
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1
    lebar = cap.get(cv2.CAP_PROP_FRAME_WIDTH)
    tinggi = cap.get(cv2.CAP_PROP_FRAME_HEIGHT)

    print(f"Memproses video tari: {path_video.name} ({total} frame, {fps:.0f} fps)")
    print("Ini cuma sekali. Berikutnya langsung pakai hasil yang tersimpan.")


    semua_titik, ada = [], []
    with buat_detektor(path_model) as detektor:
        i = 0
        while True:
            berhasil, frame = cap.read()
            if not berhasil:
                break
            titik = deteksi(detektor, frame, int(i * 1000 / fps))
            ada.append(titik is not None)
            semua_titik.append(titik if titik is not None
                               else np.zeros((JUMLAH_TITIK, 3), dtype=np.float32))
            i += 1
            if i % 15 == 0 or i == total:
                persen = min(100, i * 100 // total)
                print(f"\r  {persen:3d}%  ({i}/{total} frame)", end="", flush=True)
    cap.release()
    print()

    if not semua_titik:
        sys.exit("video kosong atau ga bisa baca")

    data = {
        "titik": np.stack(semua_titik),
        "ada": np.array(ada),
        "fps": np.float32(fps),
        "aspek": np.float32(lebar / tinggi if tinggi else 1.0),
    }
    np.savez_compressed(path_cache, versi=VERSI_CACHE, **data)
    terdeteksi = int(data["ada"].sum())
    print(f"Selesai. Penari terdeteksi di {terdeteksi} dari {len(ada)} frame.")
    if terdeteksi < len(ada) * 0.5:
        print("PERINGATAN: penari sering tidak terdeteksi. Pilih video yang badannya"
              " terlihat penuh dan jelas.")
    return data

def arah_segmen(titik, aspek):
    a = titik[..., AWAL, :]
    b = titik[..., AKHIR, :]
    arah = b[..., :2] - a[..., :2]
    arah[..., 0] *= aspek  # x dan y punya skala berbeda kalau video tidak persegi
    panjang = np.linalg.norm(arah, axis=-1, keepdims=True)
    satuan = arah / np.maximum(panjang, 1e-6)
    vis = np.minimum(a[..., 2], b[..., 2])
    return satuan, vis

class Penilai:
    def __init__(self, ref):
        self.arah_ref, vis_ref = arah_segmen(ref["titik"], float(ref["aspek"]))
        # Segmen penari yang boleh dinilai: penarinya terdeteksi dan segmennya terlihat
        self.ref_ok = (vis_ref >= VIS_MIN) & ref["ada"][:, None]
        self.jumlah = len(ref["ada"])
        fps = float(ref["fps"])
        self.telat = int(JENDELA_TELAT * fps)
        self.cepat = int(JENDELA_CEPAT * fps)

    def nilai(self, idx, titik_user, aspek_user):
        """Bandingkan posemu dengan penari di sekitar frame idx.
        Hasil: (skor 0-1, skor per segmen) atau None kalau tidak ada yang bisa dinilai.
        Skor segmen berisi NaN untuk segmen yang tidak dinilai."""
        lo = max(0, idx - self.telat)
        hi = min(self.jumlah, idx + self.cepat + 1)
        ok = self.ref_ok[lo:hi]                        # (W, 9)
        if not ok.any():
            return None

        if titik_user is None:                         # kamu tidak terdeteksi sama sekali
            seg = np.where(ok.any(axis=0), 0.0, np.nan)
            return 0.0, seg

        arah_user, vis_user = arah_segmen(titik_user, aspek_user)
        cos = (self.arah_ref[lo:hi] * arah_user[None]).sum(axis=-1)
        sudut = np.degrees(np.arccos(np.clip(cos, -1.0, 1.0)))
        skor = np.clip((SUDUT_NOL - sudut) / (SUDUT_NOL - SUDUT_SEMPURNA), 0.0, 1.0)
        skor[:, vis_user < VIS_MIN] = 0.0              # bagian tubuhmu keluar layar

        jumlah_ok = ok.sum(axis=1)
        total = np.where(jumlah_ok > 0,
                         (skor * ok).sum(axis=1) / np.maximum(jumlah_ok, 1), -1.0)
        terbaik = int(np.argmax(total))
        seg = np.where(ok[terbaik], skor[terbaik], np.nan)
        return float(total[terbaik]), seg


def skor_per_kelompok(seg):
    """Rata-rata skor segmen per kelompok (tangan kiri, kaki kanan, dll)."""
    hasil = {}
    for k in KELOMPOK:
        nilai = [seg[i] for i, s in enumerate(SEGMEN) if s[2] == k and not np.isnan(seg[i])]
        if nilai:
            hasil[k] = float(np.mean(nilai))
    return hasil

def nama_kelompok(ref):
    ok = ref["ada"] & (ref["titik"][:, BAHU_KI, 2] >= VIS_MIN) & (ref["titik"][:, BAHU_KA, 2] >= VIS_MIN)
    menghadap_kamera = True
    if ok.any():
        menghadap_kamera = ref["titik"][ok, BAHU_KI, 0].mean() > ref["titik"][ok, BAHU_KA, 0].mean(0)
    sisi_ki, sisi_ka = ("kanan", "kiri") if menghadap_kamera else ("kiri", "kanan")
    return {
        "tangan_ki": f"Tangan sisi {sisi_ki}",
        "tangan_ka": f"Tangan sisi {sisi_ka}",
        "kaki_ki": f"Kaki sisi {sisi_ki}",
        "kaki_ka": f"Kaki sisi {sisi_ka}",
        "badan": "Badan",
    }

def predikat(skor):
    if skor >= 0.85:
        return "SEMPURNA!", HIJAU
    if skor >= 0.70:
        return "BAGUS", HIJAU
    if skor >= 0.50:
        return "LUMAYAN", KUNING
    return "AYO!", MERAH


def warna_skor(s):
    if s is None or np.isnan(s):
        return ABU
    if s >= 0.7:
        return HIJAU
    if s >= 0.4:
        return KUNING
    return MERAH

def tulis(img, teks, posisi, skala=0.8, warna=PUTIH, tebal=2, tepi=True):
    if tepi:
         cv2.putText(img, teks, posisi, cv2.FONT_HERSHEY_SIMPLEX, skala, HITAM, tebal + 3, cv2.LINE_AA)
    cv2.putText(img, teks, posisi, cv2.FONT_HERSHEY_SIMPLEX, skala, warna, tebal, cv2.LINE_AA)

def tulis_tengah(img, teks, y, skala=1.0, warna=PUTIH, tebal=2, tepi=True):
    (w, _), _ = cv2.getTextSize(teks, cv2.FONT_HERSHEY_SIMPLEX, skala, tebal)
    tulis(img, teks, ((img.shape[1] - w) // 2, y), skala, warna, tebal, tepi)

def gambar_skeleton(img, titik, skor_seg=None, warna_dasar=PUTIH):
    if titik is None:
        return
    h, w = img.shape[:2]

    def p(i):
        return int(titik[i, 0] * w), int(titik[i, 1] * h)

    def terlihat(i):
        return titik[i, 2] >= VIS_MIN

    for a, b in GARIS_HIASAN:
        if terlihat(a) and terlihat(b):
            cv2.line(img, p(a), p(b), ABU, 2, cv2.LINE_AA)
    for i, (a, b, _) in enumerate(SEGMEN):
        if terlihat(a) and terlihat(b):
            warna = warna_dasar if skor_seg is None else warna_skor(skor_seg[i])
            cv2.line(img, p(a), p(b), warna, 5, cv2.LINE_AA)
    for i in {s[0] for s in SEGMEN} | {s[1] for s in SEGMEN}:
        if terlihat(i):
            cv2.circle(img, p(i), 5, PUTIH, -1, cv2.LINE_AA)
    if terlihat(HIDUNG):
        cv2.circle(img, p(HIDUNG), 14, warna_dasar if skor_seg is None else PUTIH, 2, cv2.LINE_AA)

def ubah_tinggi(img, tinggi):
    h, w = img.shape[:2]
    return cv2.resize(img, (max(1, int(w * tinggi / h)), tinggi))

def susun_layar(gambar_ref, gambar_cam, judul, sub_judul, warna_judul, progres, info_kanan=""):
    kiri = ubah_tinggi(gambar_ref, TINGGI_TAMPILAN)
    kanan = ubah_tinggi(gambar_cam, TINGGI_TAMPILAN)
    lebar = kiri.shape[1] + kanan.shape[1]
    atas, bawah = 70, 14

    layar = np.zeros((atas + TINGGI_TAMPILAN + bawah, lebar, 3), dtype=np.uint8)
    layar[atas:atas + TINGGI_TAMPILAN, :kiri.shape[1]] = kiri
    layar[atas:atas + TINGGI_TAMPILAN, kiri.shape[1]:] = kanan

    tulis(layar, judul, (15, 48), 1.3, warna_judul, 3)
    if sub_judul:
        (w, _), _ = cv2.getTextSize(judul, cv2.FONT_HERSHEY_SIMPLEX, 1.3, 3)
        tulis(layar, sub_judul, (35 + w, 46), 0.8, PUTIH, 2)
    if info_kanan:
        (w, _), _ = cv2.getTextSize(info_kanan, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 1)
        tulis(layar, info_kanan, (lebar - w - 15, 44), 0.6, ABU, 1)

    y = atas + TINGGI_TAMPILAN
    cv2.rectangle(layar, (0, y + 3), (int(lebar * progres), y + bawah - 3), HIJAU, -1)
    return layar, kiri.shape[1]

def jendela_ditutup():
    try:
        return  cv2.getWindowProperty(NAMA_JENDELA, cv2.WND_PROP_VISIBLE) < 1
    except cv2.error:
        return True

def siapkan_musik(path_video, path_musik):
    if path_musik is None:
        for ext in (".mp3", ".ogg", ".wav"):
            calon = path_video.with_suffix(ext)
            if calon.exists():
                path_musik = calon
                break
    if path_musik is None:
        print("Musik: tidak ada (taruh file .mp3 bernama sama dengan videonya untuk musik).")
        return None
    try:
        import pygame
        pygame.mixer.init()
        pygame.mixer.music.load(str(path_musik))
        print(f"Musik: {Path(path_musik).name}")
        return pygame.mixer.music
    except Exception as e:
        print(f"Musik gagal dimuat ({e}). Lanjut tanpa musik.")
        return None

def pilih_video(argumen):
    if argumen:
        path = Path(argumen)
        if not path.exists():
            sys.exit(f"File tidak ditemukan: {path}")
        return path.resolve()
    
    calon = sorted(FOLDER.glob("*.mp4")) + sorted((FOLDER / "videos").glob("*.mp4"))
    if not calon:
        sys.exit("Belum ada video tari. Taruh file .mp4 di folder proyek atau folder 'videos',\n"
                "lalu jalankan lagi:  python tari.py")
    if len(calon) == 1:
        return calon[0]

    print("pilih video tari")
    for i, c in enumerate(calon, 1):
        print(f"  {i}. {c.relative_to(FOLDER)}")
    while True:
        jawab = input("Nomor: ").strip()
        if jawab.isdigit() and 1 <= int(jawab) <= len(calon):
            return calon[int(jawab) - 1]
        print("Nomor tidak valid, coba lagi.")

def buka_kamera(indeks):
    backend = cv2.CAP_DSHOW if sys.platform.startswith("win") else cv2.CAP_ANY
    cam = cv2.VideoCapture(indeks, backend)
    if not cam.isOpened():
        sys.exit(f"Webcam {indeks} tidak bisa dibuka. Tutup aplikasi lain yang memakai kamera,\n"
                 "atau coba kamera lain dengan:  python tari.py --kamera 1")
    cam.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cam.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    return cam

def main():
    parser = argparse.ArgumentParser(description="Penilaian tari real-time dengan webcam")
    parser.add_argument("video", nargs="?", help="file video tari (.mp4)")
    parser.add_argument("--musik", help="file musik (.mp3/.ogg/.wav)")
    parser.add_argument("--kamera", type=int, default=0, help="nomor webcam (bawaan 0)")
    parser.add_argument("--model", default=str(MODEL_BAWAAN), help="file model pose (.task)")
    parser.add_argument("--tanpa-cermin", action="store_true",
                        help="jangan balik gambar webcam seperti cermin")
    arg = parser.parse_args()

    path_model = Path(arg.model)
    if not path_model.exists():
         sys.exit(f"Model pose belum ada: {path_model}\n"
                 "Jalankan dulu:  python cek_library.py  (lalu jawab 'y' untuk unduh model)")

    path_video = pilih_video(arg.video)
    ref = proses_refrensi(path_video, path_model)
    penilai = Penilai(ref)
    nama = nama_kelompok(ref)
    fps_ref = float(ref["fps"])
    jumlah_frame = len(ref["ada"])

    musik = siapkan_musik(path_video, arg.musik)
    cam = buka_kamera(arg.kamera)
    cap_ref = cv2.VideoCapture(str(path_video))
    berhasil, frame_ref = cap_ref.read()
    if not berhasil:
        sys.exit("video ga  bisa kebaca")
    posisi_ref = 1

    jam = Jam()
    cv2.namedWindow(NAMA_JENDELA, cv2.WINDOW_NORMAL)

    def baca_kamera():
        ok, f = cam.read()
        if not ok:
            return None
        return f if arg.tanpa_cermin else cv2.flip(f, 1)

    semua_skor = []
    skor_bagian = {k: [] for k in KELOMPOK}
    berhenti_awal = False

    with buat_detektor(path_model) as detektor:

        mulai_bersiap = time.perf_counter()
        while True:
            sisa = HITUNG_MUNDUR - (time.perf_counter() - mulai_bersiap)
            if sisa <= 0:
                break
            frame_cam = baca_kamera()
            if frame_cam is None:
                sys.exit("Webcam berhenti memberi gambar.")
            aspek_cam = frame_cam.shape[1] / frame_cam.shape[0]
            titik_user = deteksi(detektor, frame_cam, jam.ms())

            gambar_ref = frame_ref.copy()
            gambar_skeleton(gambar_ref, ref["titik"][0] if ref["ada"][0] else None)
            gambar_cam = frame_cam.copy()
            gambar_skeleton(gambar_cam, titik_user)

            layar, lebar_kiri = susun_layar(gambar_ref, gambar_cam, "BERSIAP",
                                            "berdiri sampai seluruh badan terlihat",
                                            KUNING, 0.0)
            tulis_tengah(layar, str(int(sisa) + 1), 70 + TINGGI_TAMPILAN // 2, 4.0, KUNING, 8)
            cv2.imshow(NAMA_JENDELA, layar)
            tombol = cv2.waitKey(1) & 0xFF
            if tombol in (ord("q"), 27) or jendela_ditutup():
                berhenti_awal = True
                break

        if not berhenti_awal and musik:
            musik.play()
        mulai = time.perf_counter()
        total_jeda = 0.0
        mulai_jeda = None
        skor_halus = 0.0
        waktu_frame_lalu = time.perf_counter()
        fps_tampil = 0.0

        while not berhenti_awal:
            sekarang = time.perf_counter()
            if mulai_jeda is None:
                berjalan = sekarang - mulai - total_jeda
            else:
                berjalan = mulai_jeda - mulai - total_jeda
            idx = int(berjalan * fps_ref)
            if idx >= jumlah_frame:
                break

            while posisi_ref < idx:
                cap_ref.grab()
                posisi_ref += 1
            if posisi_ref == idx:
                ok, f = cap_ref.read()
                posisi_ref += 1
                if not ok:
                    break
                frame_ref = f

            frame_cam = baca_kamera()
            if frame_cam is None:
                print("web cam berhenti memberi gambar")
                break
            aspek_cam = frame_cam.shape[1] / frame_cam.shape[0]
            titik_user = deteksi(detektor, frame_cam, jam.ms())

            hasil = None
            if mulai_jeda is None:
                hasil = penilai.nilai(idx, titik_user, aspek_cam)
            skor_seg = None
            if hasil is not None:
                skor, skor_seg = hasil
                semua_skor.append(skor)
                for k, v in skor_per_kelompok(skor_seg).items():
                    skor_bagian[k].append(v)
                skor_halus = skor_halus * 0.85 + skor * 0.15

            gambar_ref = frame_ref.copy()
            gambar_skeleton(gambar_ref, ref["titik"][idx] if ref ["ada"][idx] else None)
            gambar_cam = frame_cam.copy()
            gambar_skeleton(gambar_cam, titik_user, skor_seg)

            dt = sekarang - waktu_frame_lalu
            waktu_frame_lalu = sekarang
            if dt > 0:
                fps_tampil = fps_tampil * 0.9 + (1 / dt) * 0.1

            if mulai_jeda is not None:
                judul, warna = "JEDA", KUNING
                sub = "tekan SPASI untuk lanjut"
            else:
                teks, warna = predikat(skor_halus)
                judul = f"{skor_halus * 100:3.0f}"
                rata = np.mean(semua_skor) * 100 if semua_skor else 0
                sub = f"{teks}   rata-rata {rata:.0f}"
            info = f"SPASI jeda | Q berhenti | {fps_tampil:.0f} fps"
            layar, lebar_kiri = susun_layar(gambar_ref, gambar_cam, judul, sub, warna,
                                            idx / jumlah_frame, info)

            y_petunjuk = 70 + TINGGI_TAMPILAN - 20
            if titik_user is None:
                tulis(layar, "Badan tidak terlihat kamera", (lebar_kiri + 15, y_petunjuk), 0.7, MERAH)
            elif (ref["ada"][idx]
                  and ref["titik"][idx, [KAKI_KI, KAKI_KA], 2].max() >= VIS_MIN
                  and titik_user[[KAKI_KI, KAKI_KA], 2].max() < VIS_MIN):
                tulis(layar, "Mundur sedikit: kaki belum terlihat", (lebar_kiri + 15, y_petunjuk),
                      0.7, KUNING)

            cv2.imshow(NAMA_JENDELA, layar)
            tombol = cv2.waitKey(1) & 0xFF
            if tombol in (ord("q"), 27) or jendela_ditutup():
                break
            if tombol == ord(' '):
                if mulai_jeda is None:
                    mulai_jeda = time.perf_counter()
                    if musik:
                        musik.pause()
                else:
                    total_jeda += time.perf_counter() - mulai_jeda
                    mulai_jeda = None
                    if musik:
                        musik.unpause()
    if musik:
        musik.stop()
    cam.release()
    cap_ref.release()

    tampilkan_hasil(semua_skor, skor_bagian, nama)
    cv2.destroyAllWindows()

def tampilkan_hasil(semua_skor, skor_bagian, nama):
    if not semua_skor:
        print("\nBelum ada gerakan yang dinilai.")
        return

    total = float(np.mean(semua_skor))
    teks, warna = predikat(total)
    rata_bagian = {k: float(np.mean(v)) for k, v in skor_bagian.items() if v}
    urutan = sorted(rata_bagian.items(), key=lambda kv: kv[1])

    # ---- di terminal ----
    print("\n================ HASIL ================")
    print(f"  Skor akhir : {total * 100:.0f} / 100  ({teks})")
    for k, v in sorted(rata_bagian.items(), key=lambda kv: -kv[1]):
        print(f"  {nama[k]:<18}: {v * 100:5.0f}")
    if urutan:
        print(f"  Paling perlu latihan: {nama[urutan[0][0]]}")
    print("  (kiri/kanan = sisi layar)")
    print("=======================================")

    # ---- di jendela ----
    tinggi_layar = 270 + 40 * len(rata_bagian) + 95
    layar = np.full((tinggi_layar, 760, 3), 25, dtype=np.uint8)
    tulis_tengah(layar, "SKOR AKHIR", 60, 1.0, PUTIH, 2, tepi=False)
    tulis_tengah(layar, f"{total * 100:.0f}", 165, 3.5, warna, 8, tepi=False)
    tulis_tengah(layar, teks, 215, 1.1, warna, 2, tepi=False)

    y = 270
    for k, v in sorted(rata_bagian.items(), key=lambda kv: -kv[1]):
        tulis(layar, nama[k], (60, y + 18), 0.7, PUTIH, 2, tepi=False)
        cv2.rectangle(layar, (300, y), (640, y + 24), (60, 60, 60), -1)
        cv2.rectangle(layar, (300, y), (300 + int(340 * v), y + 24), warna_skor(v), -1)
        tulis(layar, f"{v * 100:.0f}", (655, y + 20), 0.7, PUTIH, 2, tepi=False)
        y += 40
    if urutan:
        tulis_tengah(layar, f"Paling perlu latihan: {nama[urutan[0][0]]}", y + 30, 0.7, KUNING, 2, tepi=False)
    tulis_tengah(layar, "(kiri/kanan = sisi layar)   tekan tombol apa saja untuk keluar",
                 tinggi_layar - 15, 0.5, ABU, 1, tepi=False)

    if jendela_ditutup():
        cv2.namedWindow(NAMA_JENDELA, cv2.WINDOW_NORMAL)
    cv2.imshow(NAMA_JENDELA, layar)
    while True:
        if cv2.waitKey(100) != -1 or jendela_ditutup():
            break


if __name__ == "__main__":
    main()
