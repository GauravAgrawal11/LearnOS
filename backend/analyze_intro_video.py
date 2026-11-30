import os
import cv2
import numpy as np

video_path = os.path.abspath("frontend/public/intro/intro.mp4")
poster_path = os.path.abspath("frontend/public/intro/intro-poster.webp")
poster_png = os.path.abspath("frontend/public/intro/intro-poster.png")

if not os.path.exists(video_path):
    print(f"Error: Video not found at {video_path}")
    exit(1)

cap = cv2.VideoCapture(video_path)
if not cap.isOpened():
    print("Error: Could not open video file.")
    exit(1)

fps = cap.get(cv2.CAP_PROP_FPS)
total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
duration = total_frames / fps if fps > 0 else 0

print(f"=== Video Specifications ===")
print(f"File: {video_path}")
print(f"Dimensions: {width}x{height}")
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
    
    if frame_idx == target_poster_frame_idx:
        poster_frame = frame.copy()
    
    if frame_idx in frames_to_sample:
        # Note: OpenCV frames are BGR
        # Sample corners: (0,0), (0, width-1), (height-1, 0), (height-1, width-1)
        corners = [
            frame[0, 0],
            frame[0, width - 1],
            frame[height - 1, 0],
            frame[height - 1, width - 1]
        ]
        # Sample edges: midpoints of top, bottom, left, right edges
        edges = [
            frame[0, width // 2],
            frame[height - 1, width // 2],
            frame[height // 2, 0],
            frame[height // 2, width - 1]
        ]
        corner_samples.extend(corners)
        edge_samples.extend(edges)

cap.release()

corner_samples = np.array(corner_samples) # shape (N, 3) BGR
edge_samples = np.array(edge_samples)

# Convert BGR to RGB for reporting
corner_rgb = corner_samples[:, [2, 1, 0]]
edge_rgb = edge_samples[:, [2, 1, 0]]

print("\n=== Black Match Pixel Sampling (RGB) ===")
print(f"Splash/App target background: RGB(0, 0, 0) [#000000]")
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
    print("PASS: Black background matches app #000000 perfectly (difference <= 2/255). No visible seam!")
else:
    print(f"WARNING: Video background is slightly lifted: max diff {diff_per_channel}/255.")

# Save poster frame
if poster_frame is None and frame is not None:
    poster_frame = frame

if poster_frame is not None:
    # Save webp poster
    cv2.imwrite(poster_path, poster_frame, [cv2.IMWRITE_WEBP_QUALITY, 90])
    cv2.imwrite(poster_png, poster_frame)
    print(f"\nSaved poster frame to {poster_path}")

    # Extract dominant non-black colors to propose accent
    rgb_poster = poster_frame[:, :, [2, 1, 0]]
    pixels = rgb_poster.reshape(-1, 3)
    # Filter out near-black background pixels (intensity sum < 50)
    non_black = pixels[np.sum(pixels, axis=1) > 50]
    
    if len(non_black) > 0:
        quantized = (non_black // 16) * 16 + 8
        unique_colors, counts = np.unique(quantized, axis=0, return_counts=True)
        top_indices = np.argsort(-counts)[:5]
        
        print("\n=== Dominant Colors Extracted from Video Poster ===")
        for idx in top_indices:
            color = unique_colors[idx]
            hex_code = f"#{color[0]:02X}{color[1]:02X}{color[2]:02X}"
            pct = (counts[idx] / len(non_black)) * 100
            print(f"- RGB({color[0]}, {color[1]}, {color[2]}) | Hex: {hex_code} ({pct:.1f}% of subject)")
