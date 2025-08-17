import numpy as np
from collections import deque

# Your mapping logic
CONFIDENT_CLASSES = {'happy', 'neutral'}
NONCONFIDENT_CLASSES = {'angry', 'disgust', 'fear', 'sad'}
NEUTRAL_CLASSES = {'surprise'}

def voice_confidence_from_probs(probs_dict: dict) -> float:
    """
    probs_dict: {'happy':0.2, 'neutral':0.5, 'sad':0.1, ...}
    Returns a percentage [0..100], higher = more confident.
    """
    p_conf = sum(probs_dict.get(k,0) for k in CONFIDENT_CLASSES)
    p_non  = sum(probs_dict.get(k,0) for k in NONCONFIDENT_CLASSES)
    p_neu  = sum(probs_dict.get(k,0) for k in NEUTRAL_CLASSES)

    base = p_conf + 0.5 * p_neu
    penalty = 0.2 * max(0.0, p_non - p_conf)
    score = np.clip(base - penalty, 0, 1)
    return float(score * 100.0)

def eye_confidence_from_counts(counts: dict) -> float:
    """
    counts over a window: close_look, forward_look, left_look, right_look
    forward_look = confident; others non-confident; extra penalty for close_look
    """
    total = sum(counts.values()) or 1
    p_forward = counts.get('forward_look', 0) / total
    closed_rate = counts.get('close_look', 0) / total
    score = p_forward - 0.4 * closed_rate
    return float(np.clip(score, 0, 1) * 100.0)

def combine_scores(voice_percent, eye_percent, voice_weight=0.8, eye_weight=0.2):
    denom = voice_weight + eye_weight
    if denom <= 0: denom = 1.0
    v = voice_weight / denom
    e = eye_weight / denom
    return float(v * voice_percent + e * eye_percent)

class RollingWindow:
    def __init__(self, maxlen=50):
        self.voice = deque(maxlen=maxlen)
        self.eye = deque(maxlen=maxlen)

    def push(self, voice_percent=None, eye_label=None):
        if voice_percent is not None:
            self.voice.append(voice_percent)
        if eye_label is not None:
            self.eye.append(eye_label)

    def eye_counts(self):
        counts = {'forward_look':0, 'left_look':0, 'right_look':0, 'close_look':0}
        for e in self.eye:
            counts[e] = counts.get(e, 0) + 1
        return counts

    def snapshot(self):
        voice_avg = float(np.mean(self.voice)) if len(self.voice)>0 else 0.0
        eye_counts = self.eye_counts()
        eye_score = eye_confidence_from_counts(eye_counts) if len(self.eye)>0 else 0.0
        return voice_avg, eye_score, eye_counts
