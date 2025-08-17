import cv2
import numpy as np
from tensorflow.keras.models import load_model

EYE_LABELS = ['close_look','forward_look','left_look','right_look']

def load_eye_model(path):
    return load_model(path, compile=False)

def preprocess_frame_bgr(img_bgr, target=(224,224)):
    img = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB)
    img = cv2.resize(img, target)
    img = img.astype(np.float32) / 255.0
    return np.expand_dims(img, axis=0)  # (1,H,W,3)

def predict_eye_label(model, img_bgr):
    x = preprocess_frame_bgr(img_bgr)
    probs = model.predict(x, verbose=0)[0]
    idx = int(np.argmax(probs))
    return EYE_LABELS[idx], float(probs[idx])
