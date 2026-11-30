import sys
import os

print("Checking available video tools in Python...")
for mod in ["cv2", "PIL", "imageio", "av"]:
    try:
        m = __import__(mod)
        print(f"Module {mod} is available: {getattr(m, '__file__', 'builtin')}")
    except Exception as e:
        print(f"Module {mod} NOT available: {e}")
