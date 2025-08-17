import numpy as np
import librosa
from tensorflow.keras.models import model_from_json, load_model

EMO_LABELS = ['neutral','happy','sad','angry','fear','disgust','surprise']

def load_voice_model(model_dir):
    try:
        # Prefer full model if you have it
        model = load_model(f"{model_dir}/model.h5", compile=False)
        return model
    except Exception:
        # Fallback to architecture + weights
        with open(f"{model_dir}/model.json","r") as f:
            arch = f.read()
        model = model_from_json(arch)
        model.load_weights(f"{model_dir}/Confident_model.weights.h5")
        return model

def preprocess_audio(wave, sr=16000, target_len=3.0):
    target_samples = int(sr * target_len)
    if len(wave) < target_samples:
        pad = target_samples - len(wave)
        wave = np.pad(wave, (0,pad))
    else:
        wave = wave[:target_samples]

    mel = librosa.feature.melspectrogram(y=wave, sr=sr, n_mels=64, n_fft=1024, hop_length=256)
    mel_db = librosa.power_to_db(mel, ref=np.max)
    mel_db = mel_db.T[..., np.newaxis].astype(np.float32)   # (T, 64, 1)
    mel_db = np.expand_dims(mel_db, axis=0)                  # (1, T, 64, 1)
    return mel_db

def predict_emotions(model, wave_16k):
    x = preprocess_audio(wave_16k, sr=16000)
    probs = model.predict(x, verbose=0)[0]
    probs = probs / (np.sum(probs) + 1e-9)
    return {EMO_LABELS[i]: float(probs[i]) for i in range(len(EMO_LABELS))}
