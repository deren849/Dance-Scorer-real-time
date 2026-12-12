# Penilaian Tari (real-time)

**Bahasa Indonesia** | [English](README.md)

Menari mengikuti video referensi dan dinilai langsung lewat webcam. Pose penari diambil dari file MP4, pose kamu dideteksi dari webcam, lalu keduanya dibandingkan bagian demi bagian (lengan, kaki, badan).

- Deteksi pose: MediaPipe Pose Landmarker (33 titik tubuh, tidak perlu melatih model sendiri)
- Penilaian: membandingkan **arah** 9 bagian tubuh, jadi tinggi badan dan jarak dari kamera tidak berpengaruh
- Toleran kalau telat: sampai 0,6 detik di belakang dan 0,2 detik di depan video
- Skeleton berwarna (hijau / kuning / merah) menunjukkan bagian yang salah, plus skor akhir per bagian tubuh

## Isi folder

| File | Fungsi |
|---|---|
| `tari.py` | Program utama |
| `cek_library.py` | Pengecekan sekali pakai: library, unduh model pose, webcam |
| `requirements.txt` | Daftar library |
| `models/` | Model pose (`.task`), dibuat oleh `cek_library.py` |
| `*.pose.npz` | Simpanan pose penari, dibuat otomatis untuk tiap video |

## Cara pasang

Diuji di Windows 11 dengan PowerShell. Butuh Python 3.9 sampai 3.14 versi 64-bit.

1. **Instal Python** (lewati kalau `python --version` sudah jalan):
   ```powershell
   winget install Python.Python.3.12
   ```
   Kalau muncul "Python was not found; run without arguments to install from the Microsoft Store", matikan jalan pintas Store: Settings, Apps, Advanced app settings, App execution aliases, lalu matikan `python.exe` dan `python3.exe`. Setelah itu buka terminal baru.

2. **Buat dan aktifkan virtual environment** di folder proyek:
   ```powershell
   cd D:\tari-tracker
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   ```
   Harus muncul `(.venv)` di depan baris terminal. Aktifkan lagi setiap kali membuka terminal baru.
   Kalau PowerShell bilang script dinonaktifkan, jalankan sekali: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

3. **Instal library.** Selalu pakai `python -m pip`, bukan `pip` langsung:
   ```powershell
   python -m pip install --upgrade pip
   python -m pip install -r requirements.txt
   ```
   Ini memasang `mediapipe` (OpenCV ikut terpasang), `numpy`, dan `pygame-ce` (musik). Jangan instal `opencv-python` terpisah, dan pakai `pygame-ce`, bukan `pygame` (`pygame` biasa belum punya versi siap-pakai untuk Python 3.14 di Windows).

4. **Cek semuanya dan unduh model pose:**
   ```powershell
   python cek_library.py
   ```
   Ketik `y` saat ditanya soal unduh model (sekitar 6 MB). Targetnya `0 gagal` di bagian ringkasan.

### Masalah yang sering muncul

- **`An Application Control policy has blocked this file` (WinError 4551)**: Smart App Control Windows memblokir sebuah file (misalnya `pip.exe` atau `libmediapipe.dll`).
  - Untuk `pip.exe`: pakai `python -m pip ...`.
  - Untuk `libmediapipe.dll`: coba dulu mediapipe versi lama, `python -m pip install "mediapipe==0.10.35"`, lalu jalankan `python cek_library.py` lagi. Kalau masih diblokir, matikan Smart App Control di Windows Security, App & browser control, Smart App Control. Di update Windows 11 terbaru fitur ini bisa dinyalakan lagi dari menu yang sama. Microsoft Defender tetap aktif.
- **`module 'mediapipe' has no attribute 'solutions'`**: kamu mengikuti tutorial lama. `mp.solutions` sudah dihapus; proyek ini memakai Tasks API yang baru.
- **Gagal build `pygame`**: pakai `pygame-ce` (sudah ada di `requirements.txt`).
- **Webcam tidak bisa dibuka**: tutup Zoom, Meet, OBS, dan sejenisnya, lalu izinkan akses kamera di Settings, Privacy & security, Camera. Untuk kamera eksternal pakai `python tari.py --kamera 1`.
- **Gagal unduh model**: unduh lewat browser dari
  `https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/latest/pose_landmarker_lite.task`
  lalu simpan sebagai `models\pose_landmarker_lite.task`.

## Cara pakai

```powershell
cd D:\tari-tracker
.venv\Scripts\Activate.ps1
python tari.py
```

1. Taruh video tari (`.mp4`) di folder proyek atau di subfolder `videos`. Kalau ada beberapa, kamu diminta memilih nomornya. Bisa juga langsung menyebut nama file: `python tari.py tari_saya.mp4`
2. **Pertama kali dengan video baru:** pose penari diambil frame demi frame (progresnya tampil di terminal) dan disimpan ke `tari_saya.pose.npz`. Ini hanya sekali per video; berikutnya langsung mulai.
3. **Hitung mundur (3 detik):** mundur sampai seluruh badanmu terlihat, dari kepala sampai kaki.
4. **Menari.** Video di kiri, kamu di kanan (dibalik seperti cermin). Ikuti penari seolah-olah bercermin.
   - Warna skeleton: hijau = pas, kuning = hampir, merah = salah
   - Bar atas: skor live, predikat (SEMPURNA / BAGUS / LUMAYAN / AYO), dan rata-rata berjalan
5. **Tombol:** `SPASI` jeda / lanjut, `Q` atau `ESC` berhenti dan tampilkan hasil.
6. **Layar hasil:** skor total, skor tiap bagian tubuh, dan bagian yang paling perlu dilatih. Kiri/kanan menurut sisi layar. Tekan tombol apa saja untuk menutup.

### Opsi

```powershell
python tari.py tari_saya.mp4 --musik lagu.mp3     # putar file musik tertentu
python tari.py tari_saya.mp4 --kamera 1           # pakai webcam lain
python tari.py tari_saya.mp4 --tanpa-cermin       # jangan balik gambar webcam
python tari.py tari_saya.mp4 --model path\ke\model.task
```

Musik bersifat opsional. Kalau ada file dengan nama sama dengan videonya (`tari_saya.mp3`, `.ogg`, atau `.wav`), musik diputar otomatis.

### Tips supaya skornya akurat

- Pilih video dengan **satu penari** yang terlihat penuh dari kepala sampai kaki, dengan kamera yang stabil.
- Pakai ruangan terang, dan cahaya sebaiknya tidak datang dari belakangmu.
- Berdirilah 2 sampai 3 meter dari laptop dan pakai baju yang kontras dengan latar belakang.
- Kalau muncul "Mundur sedikit: kaki belum terlihat", berarti kamu terlalu dekat.
- Gerakan yang menuju atau menjauhi kamera (misalnya kaki mengarah lurus ke kamera) sulit dinilai dari gambar 2D yang datar, jadi penilaiannya bisa kurang akurat.

### Pengaturan yang bisa diubah

Di bagian atas `tari.py`: `JENDELA_TELAT` dan `JENDELA_CEPAT` (toleransi waktu dalam detik), `SUDUT_SEMPURNA` dan `SUDUT_NOL` (seberapa ketat penilaian sudut), `HITUNG_MUNDUR` (lama hitung mundur), dan `TINGGI_TAMPILAN` (tinggi jendela).
