import numpy as np
import webrtcvad

class SimpleVAD:
    def __init__(self, sample_rate=16000, aggressiveness=2):
        self.vad = webrtcvad.Vad(aggressiveness)
        self.sample_rate = sample_rate

    def is_speech(self, pcm16_bytes):
        return self.vad.is_speech(pcm16_bytes, self.sample_rate)

def float32_to_pcm16(wave):
    wave = np.clip(wave, -1.0, 1.0)
    return (wave * 32767.0).astype(np.int16).tobytes()
