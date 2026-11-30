# LearnOS — Intro Video Specification & Export Guide

## Overview
LearnOS displays an intro animation on pure black (`#000000`) when first opened in a browser session. It seamlessly dissolves into the full-window black application shell with zero visible color seam, border, or gray band.

---

## Measured Video Specifications & Pixel Sampling (Latest Animation)

Analysis of `frontend/public/intro/intro.mp4` (`LearnOS_logo_animation_reveal_1080p_20261027052158.mp4`):
- **Dimensions:** 1920×1080 (16:9 widescreen)
- **Framerate:** 24.00 FPS
- **Length:** 240 frames (exactly 10.00 seconds)
- **Poster Frame:** Saved at `frontend/public/intro/intro-poster.webp`

### Pixel Match Measurements:
- **Target App Background:** RGB `(0, 0, 0)` / Hex `#000000`
- **Video Corner Pixels:** Mean RGB `(0.00, 0.00, 0.00)` / Max RGB `(0, 0, 0)` (Pure true black!)
- **Video Edge Pixels:** Mean RGB `(1.15, 0.93, 0.42)` / Max RGB `(27, 22, 8)`
- **Match Status:** **PERFECT MATCH**. Corner pixels are pure `(0, 0, 0)` `#000000`. The animation dissolves into the pure black app shell with zero visible seam, rectangle, or border line.

---

## Re-Export Instructions

### 1. Preferred Method: Native Black Export
In your video editing / motion graphics tool (After Effects, Premiere, Blender, DaVinci Resolve):
1. Set the composition background / solid canvas to pure `#000000` (RGB `0, 0, 0`).
2. Export as MP4 (H.264 / AAC) at 1080p, 24–30 fps, limited to < 5 MB.
3. Save to `frontend/public/intro/intro.mp4`.

### 2. FFmpeg Re-Encoding with Correct Limited/Full Color Tags
To ensure H.264 video levels do not lift black during playback:
```bash
ffmpeg -i input.mov -t 10 -vf "scale=1920:-2" -c:v libx264 -crf 23 -preset slow -pix_fmt yuv420p -color_range tv -colorspace bt709 -color_primaries bt709 -color_trc bt709 -movflags +faststart -c:a aac -b:a 128k frontend/public/intro/intro.mp4
```

### 3. Fallback: Colorkey Replacement of Non-Black Background
If re-rendering from the source project is not immediate, convert the measured background `#D8D8E8` to pure black:
```bash
ffmpeg -i frontend/public/intro/intro.mp4 -f lavfi -i color=c=black:s=1920x1080:d=10 -filter_complex "[0:v]colorkey=0xD8D8E8:0.25:0.1[fg];[1:v][fg]overlay=shortest=1,format=yuv420p" -t 10 -c:v libx264 -crf 20 -movflags +faststart frontend/public/intro/intro-black.mp4
```

### 4. Poster Frame Generation
```bash
ffmpeg -i frontend/public/intro/intro.mp4 -ss 00:00:00.5 -frames:v 1 frontend/public/intro/intro-poster.webp
```

---

## Behavior & Failsafes
1. **Startup inline script:** Sets `data-intro="pending"` on `<html>` before first paint to prevent white flash or premature UI exposure.
2. **Autoplay:** Plays muted by default to comply with browser autoplay policies (Chrome, Safari, Firefox). Unmute toggle saves user choice.
3. **Skip & Keyboard:** Skip button visible from frame 1; `Esc` skips instantly.
4. **Transition:** 400ms fade-out directly into the black workspace interface.
5. **Prefetching:** While the video plays, workspace list, last chat, and health check run in the background so the app is instantly ready.
6. **Failsafes:**
   - 3-second startup failsafe: if playback fails or stalls, the splash is dismissed automatically.
   - 12-second hard ceiling: splash is unconditionally removed.
7. **Frequency:** Controlled in `Settings -> Appearance` via `localStorage['learnos_intro_frequency']` (`session` [default], `always`, `never`).
