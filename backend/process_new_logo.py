import cv2
import numpy as np
import os

img_path = os.path.abspath("frontend/public/learnos_logo_banner.jpg")
if not os.path.exists(img_path):
    print("Error: Image not found")
    exit(1)

img = cv2.imread(img_path)
h, w, _ = img.shape
print(f"Original logo dimensions: {w}x{h}")

# Check corner background color (pure black?)
corners = [img[0, 0], img[0, w-1], img[h-1, 0], img[h-1, w-1]]
corners_rgb = np.array(corners)[:, [2, 1, 0]]
print("Corner pixels RGB:", corners_rgb)

# Mascot crop: Center top region (mascot with book and icons)
# Mascot center is approximately in x: [w*0.25 : w*0.75], y: [h*0.12 : h*0.62]
cx = w // 2
cy = int(h * 0.36)
crop_size = int(h * 0.52)
x1 = max(0, cx - crop_size // 2)
x2 = min(w, cx + crop_size // 2)
y1 = max(0, cy - crop_size // 2)
y2 = min(h, cy + crop_size // 2)

mascot_crop = img[y1:y2, x1:x2]

# Save cropped icon and mascot
cv2.imwrite("frontend/public/learnos_mascot_square.png", mascot_crop)
cv2.imwrite("frontend/public/learnos_mascot.png", mascot_crop)
cv2.imwrite("frontend/public/learnos_icon.png", cv2.resize(mascot_crop, (64, 64), interpolation=cv2.INTER_AREA))
cv2.imwrite("frontend/public/favicon.ico", cv2.resize(mascot_crop, (32, 32), interpolation=cv2.INTER_AREA))

print("Saved mascot square icon and favicon successfully!")
