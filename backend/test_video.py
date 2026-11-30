import sys
import os

print("Python version:", sys.version)
try:
    import PIL
    print("PIL is available:", PIL.__version__)
except Exception as e:
    print("PIL not available:", e)

try:
    import cv2
    print("cv2 is available:", cv2.__version__)
except Exception as e:
    print("cv2 not available:", e)
