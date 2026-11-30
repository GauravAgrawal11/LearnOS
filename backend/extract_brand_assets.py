import os
import shutil
import cv2
import numpy as np

src_path = "C:/Users/vs715/.gemini/antigravity-ide/brain/0ab37c42-15f3-4d3e-8e61-95fd758cbbe0/.user_uploaded/media_1793058637008.jpg"
if not os.path.exists(src_path):
    src_path = "frontend/public/learnos_logo.png"

shutil.copy(src_path, "frontend/public/learnos_logo.png")
shutil.copy(src_path, "frontend/public/learnos_logo_hires.png")
shutil.copy(src_path, "frontend/public/learnos_banner.png")

img = cv2.imread(src_path)
h, w, _ = img.shape
print(f"Loaded image: {w}x{h}")

# 1. Mascot square crop (robot reading glowing book + floating app icons)
# Mascot center is near x: [w*0.5], y: [h*0.36]
cx = w // 2
cy = int(h * 0.36)
size = int(h * 0.54)
y1 = max(0, cy - size // 2)
y2 = min(h, cy + size // 2)
x1 = max(0, cx - size // 2)
x2 = min(w, cx + size // 2)

mascot_crop = img[y1:y2, x1:x2]
cv2.imwrite("frontend/public/learnos_mascot.png", mascot_crop)
cv2.imwrite("frontend/public/learnos_icon.png", cv2.resize(mascot_crop, (128, 128), interpolation=cv2.INTER_AREA))
cv2.imwrite("frontend/public/favicon.ico", cv2.resize(mascot_crop, (32, 32), interpolation=cv2.INTER_AREA))

# 2. Wordmark crop: "LearnOS" with planet ring and slogan
# Text region is located in lower half: y: [h*0.58 : h*0.96], x: [w*0.18 : w*0.82]
wy1 = int(h * 0.58)
wy2 = int(h * 0.95)
wx1 = int(w * 0.20)
wx2 = int(w * 0.80)

wordmark_crop = img[wy1:wy2, wx1:wx2]
cv2.imwrite("frontend/public/learnos_wordmark.png", wordmark_crop)

# 3. Compact wordmark: just "LearnOS" with planet ring
cy1 = int(h * 0.60)
cy2 = int(h * 0.82)
cx1 = int(w * 0.22)
cx2 = int(w * 0.78)
logo_text_only = img[cy1:cy2, cx1:cx2]
cv2.imwrite("frontend/public/learnos_text_logo.png", logo_text_only)

print("Generated all brand assets:")
print("- learnos_logo.png (Full Banner)")
print("- learnos_mascot.png (Mascot square)")
print("- learnos_wordmark.png (Full wordmark with slogan)")
print("- learnos_text_logo.png (LearnOS planet ring wordmark)")
print("- learnos_icon.png (Icon 128x128)")
print("- favicon.ico (Favicon 32x32)")
