# Dance Scorer (real-time)

[Bahasa Indonesia](README.id.md) | **English**

Dance along with a reference video and get scored live from your webcam. The dancer's pose is extracted from an MP4, your pose is detected from the webcam, and the two are compared body part by body part (arms, legs, torso).

- Pose detection: MediaPipe Pose Landmarker (33 body points, no model training needed)
- Scoring: compares the **direction** of 9 body segments, so your height and distance from the camera don't matter
- Tolerates being late: up to 0.6 s behind and 0.2 s ahead of the video
- Colored skeleton (green / yellow / red) shows which body part is off, plus a final score per body part

## Files

| File | Purpose |
|---|---|
| `tari.py` | The main program |
| `cek_library.py` | One-time check: libraries, pose model download, webcam |
| `requirements.txt` | Library list |
| `models/` | Pose model (`.task`), created by `cek_library.py` |
| `*.pose.npz` | Cached dancer pose, created automatically per video |

## Installation

Tested on Windows 11 with PowerShell. Needs Python 3.9 to 3.14, 64-bit.

1. **Install Python** (skip if `python --version` already works):
   ```powershell
   winget install Python.Python.3.12
   ```
   If you see "Python was not found; run without arguments to install from the Microsoft Store", turn off the Store shortcut: Settings, Apps, Advanced app settings, App execution aliases, then switch off `python.exe` and `python3.exe`. Open a new terminal afterwards.

2. **Create and activate a virtual environment** in the project folder:
   ```powershell
   cd D:\tari-tracker
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   ```
   `(.venv)` should appear at the start of the prompt. Activate it again every time you open a new terminal.
   If PowerShell says scripts are disabled, run once: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

3. **Install the libraries.** Always use `python -m pip`, not plain `pip`:
   ```powershell
   python -m pip install --upgrade pip
   python -m pip install -r requirements.txt
   ```
   This installs `mediapipe` (OpenCV comes with it), `numpy` and `pygame-ce` (music). Do not install `opencv-python` separately, and use `pygame-ce` instead of `pygame` (plain `pygame` has no Python 3.14 build for Windows).

4. **Check everything and download the pose model:**
   ```powershell
   python cek_library.py
   ```
   Answer `y` when asked to download the model (about 6 MB). Aim for `0 gagal` ("0 failed") in the summary.

### Troubleshooting

- **`An Application Control policy has blocked this file` (WinError 4551)**: Windows Smart App Control is blocking a file (for example `pip.exe` or `libmediapipe.dll`).
  - For `pip.exe`: use `python -m pip ...`.
  - For `libmediapipe.dll`: first try an older MediaPipe, `python -m pip install "mediapipe==0.10.35"`, then run `python cek_library.py` again. If it is still blocked, turn Smart App Control off in Windows Security, App & browser control, Smart App Control. It can be turned back on from the same menu on current Windows 11 updates. Microsoft Defender stays active either way.
- **`module 'mediapipe' has no attribute 'solutions'`**: you are following an old tutorial. `mp.solutions` was removed; this project uses the newer Tasks API.
- **Failed to build `pygame`**: use `pygame-ce` (already in `requirements.txt`).
- **Webcam won't open**: close Zoom, Meet, OBS and similar apps, and allow camera access in Windows Settings, Privacy & security, Camera. For an external camera use `python tari.py --kamera 1`.
- **Model download fails**: download it in a browser from
  `https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/latest/pose_landmarker_lite.task`
  and save it as `models\pose_landmarker_lite.task`.

## Usage

```powershell
cd D:\tari-tracker
.venv\Scripts\Activate.ps1
python tari.py
```

1. Put your dance video (`.mp4`) in the project folder or in a `videos` subfolder. If there are several, you will be asked to pick one by number. You can also name it directly: `python tari.py my_dance.mp4`
2. **First run with a new video:** the dancer's pose is extracted frame by frame (progress is shown in the terminal) and saved to `my_dance.pose.npz`. This happens once per video; later runs start right away.
3. **Countdown (3 s):** step back until your whole body is visible, head to feet.
4. **Dance.** The video is on the left, you on the right (mirrored like a mirror). Follow the dancer as if looking in a mirror.
   - Skeleton colors: green = good, yellow = close, red = off
   - Top bar: live score, rating (SEMPURNA / BAGUS / LUMAYAN / AYO), running average
5. **Keys:** `SPACE` pause / resume, `Q` or `ESC` stop and show the result.
6. **Result screen:** total score, score per body part and the part that needs the most practice. Left/right are from the screen's point of view. Press any key to close.

### Options

```powershell
python tari.py my_dance.mp4 --musik song.mp3     # play a specific music file
python tari.py my_dance.mp4 --kamera 1           # use another webcam
python tari.py my_dance.mp4 --tanpa-cermin       # do not mirror the webcam image
python tari.py my_dance.mp4 --model path\to\model.task
```

Music is optional. If a file with the same name as the video exists (`my_dance.mp3`, `.ogg` or `.wav`), it plays automatically.

### Tips for good scores

- Pick a video where **one dancer** is fully visible, head to feet, with a steady camera.
- Use a bright room, with light not coming from behind you.
- Stand 2 to 3 meters from the laptop and wear clothes that contrast with the background.
- If you see "Mundur sedikit: kaki belum terlihat" ("Step back: feet not visible"), you are too close.
- Moves toward or away from the camera (for example a leg pointing straight at the camera) are hard to judge from a flat 2D image, so they can be scored less accurately.

### Settings you can change

At the top of `tari.py`: `JENDELA_TELAT` and `JENDELA_CEPAT` (timing tolerance in seconds), `SUDUT_SEMPURNA` and `SUDUT_NOL` (how strict the angle scoring is), `HITUNG_MUNDUR` (countdown length) and `TINGGI_TAMPILAN` (window height).
