import base64
import cv2
import numpy as np

def data_url_to_bgr(data_url: str):
    base64_str = data_url.split(',')[1]
    img_bytes = base64.b64decode(base64_str)
    img_array = np.frombuffer(img_bytes, dtype=np.uint8)
    img = cv2.imdecode(img_array, cv2.IMREAD_COLOR)
    return img
