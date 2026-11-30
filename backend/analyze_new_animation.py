import os
import shutil
import cv2
import numpy as np

new_video_src = os.path.abspath("frontend/src/LearnOS_logo_animation_reveal_1080p_20261027052158.mp4")
target_mp4 = os.path.abspath("frontend/public/intro/intro.mp4")
target_learnos_intro = os.path.abspath("frontend/public/learnos_intro.mp4")
poster_path = os.path.abspath("frontend/public/intro/intro-poster.webp")
poster_png = os.path.abspath("frontend/public/intro/intro-poster.png")

if not os.path.exists(new_video_src):
    print("Error: new video source not found!")
    exit(1)

# Copy new video to target paths
shutil.copy(new_video_src, target_mp4)
shutil.copy(new_video_src, target_learnos_intro)
print("Copied newly uploaded animation video to public/intro/intro.mp4 and public/learnos_intro.mp4")

cap = cv2.VideoCapture(target_mp4)
fps = cap.get(cv2.CAP_PROP_FPS)
total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
duration = total_frames / fps if fps > 0 else 0

print(f"\n=== New Animated Video Specs ===")
print(f"File: {new_video_src}")
print(f"Resolution: {width}x{height}")
print(f"FPS: {fps:.2f}")
print(f"Total Frames: {total_frames}")
print(f"Duration: {duration:.2f} seconds")

# Sample corner and edge pixels across 10 sample frames throughout video
corner_samples = []
edge_samples = []
frames_to_sample = [int(i * (total_frames - 1) / 9) for i in range(10)]
target_poster_frame_idx = int(0.5 * fps) if fps > 0 else 10

poster_frame = None

for frame_idx in range(total_frames):
    ret, frame = cap.read()
    if not ret:
        break
    
    # Save a clear poster frame where the logo is revealed (e.g. at 2-3 seconds or mid-video)
    if frame_idx == int(min(total_frames - 1, 2.5 * fps)):
        poster_frame = frame.copy()
    
    if frame_idx in frames_to_sample:
        corners = [
            frame[0, 0],
            frame[0, width - 1],
            frame[height - 1, 0],
            frame[height - 1, width - 1]
        ]
        edges = [
            frame[0, width // 2],
            frame[height - 1, width // 2],
            frame[height // 2, 0],
            frame[height // 2, width - 1]
        ]
        corner_samples.extend(corners)
        edge_samples.extend(edges)

cap.release()

if poster_frame is None and frame is not None:
    poster_frame = frame

if poster_frame is not None:
    cv2.imwrite(poster_path, poster_frame, [cv2.IMWRITE_WEBP_QUALITY, 90])
    cv2.imwrite(poster_png, poster_frame)
    print(f"Saved new poster frame to {poster_path}")

corner_samples = np.array(corner_samples)
edge_samples = np.array(edge_samples)

corner_rgb = corner_samples[:, [2, 1, 0]]
edge_rgb = edge_samples[:, [2, 1, 0]]

print("\n=== Black Match Pixel Sampling (RGB) ===")
corner_mean = corner_rgb.mean(axis=0)
corner_max = corner_rgb.max(axis=0)
edge_mean = edge_rgb.mean(axis=0)
edge_max = edge_rgb.max(axis=0)

print(f"Corner Pixels Mean: R={corner_mean[0]:.2f}, G={corner_mean[1]:.2f}, B={corner_mean[2]:.2f}")
print(f"Corner Pixels Max:  R={corner_max[0]}, G={corner_max[1]}, B={corner_max[2]}")
print(f"Edge Pixels Mean:   R={edge_mean[0]:.2f}, G={edge_mean[1]:.2f}, B={edge_mean[2]:.2f}")
print(f"Edge Pixels Max:    R={edge_max[0]}, G={edge_max[1]}, B={edge_max[2]}")

diff_per_channel = max(corner_max.max(), edge_max.max())
print(f"Max difference from pure black: {diff_per_channel}/255 per channel")
if diff_per_channel <= 2:
    print("PASS: True pure black background (difference <= 2/255). Blends seamlessly with #000000!")
else:
    print(f"NOTE: Video background maximum value is {diff_per_channel}/255.")
