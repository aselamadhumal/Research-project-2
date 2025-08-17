import os, time, uuid, base64
from dotenv import load_dotenv
from flask import Flask, request, jsonify
from flask_cors import CORS
from flask_socketio import SocketIO, emit, join_room
import numpy as np
import jwt, urllib.parse
from datetime import datetime, timedelta

from services.firebase import (create_session, update_session, create_question,
                               finalize_question, save_live_metrics)
from inference.voice_infer import load_voice_model, predict_emotions
from inference.eye_infer import load_eye_model, predict_eye_label
from inference.aggregator import (RollingWindow, voice_confidence_from_probs,
                                  combine_scores)
from utils.audio import float32_to_pcm16, SimpleVAD
from utils.video import data_url_to_bgr

load_dotenv()

SECRET = os.getenv("SECRET_KEY","secret")
PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL","http://localhost:5000")

def make_candidate_token(session_id: str, ttl_hours:int=3):
    payload = {"sid": session_id, "exp": datetime.utcnow() + timedelta(hours=ttl_hours)}
    return jwt.encode(payload, SECRET, algorithm="HS256")

def verify_candidate_token(token: str, session_id: str) -> bool:
    try:
        data = jwt.decode(token, SECRET, algorithms=["HS256"])
        return data.get("sid") == session_id
    except Exception:
        return False

app = Flask(__name__, static_folder="static", static_url_path="")
app.config['SECRET_KEY'] = SECRET
CORS(app, supports_credentials=True)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='eventlet')

VOICE_MODEL = load_voice_model("models/voice")
EYE_MODEL   = load_eye_model("models/eye/eyemodel.h5")

SESSIONS = {}  # session_id -> state dict
VAD = SimpleVAD()

@app.post("/api/sessions")
def create_session_api():
    body = request.json
    session_id = body.get("sessionId") or str(uuid.uuid4())[:8]
    payload = {
        "candidate": body.get("candidate"),
        "zoomLink": body.get("zoomLink"),
        "weights": {
            "voice": float(body.get("voiceWeight", 0.8)),
            "eye": float(body.get("eyeWeight", 0.2))
        },
        "createdAt": int(time.time()*1000),
        "status": "created",
        "aggregationMode": os.getenv("AGGREGATION_MODE","average")
    }
    create_session(session_id, payload)
    SESSIONS[session_id] = {
        "voice_weight": payload["weights"]["voice"],
        "eye_weight": payload["weights"]["eye"],
        "current_q": -1,
        "active": False,
        "rolling": RollingWindow(maxlen=60),
        "question_overalls": []
    }
    token = make_candidate_token(session_id)
    z = payload["zoomLink"] or ""
    url = f"{PUBLIC_BASE_URL}/candidate.html?sid={session_id}&t={token}&z={urllib.parse.quote(z)}"
    return jsonify({"sessionId": session_id, "candidateJoinUrl": url})

@app.get("/api/health")
def health():
    return {"ok": True}

@socketio.on('join')
def on_join(data):
    session_id = data['sessionId']
    role = data.get('role','candidate')
    if role == 'candidate':
        token = data.get('token')
        if not token or not verify_candidate_token(token, session_id):
            emit('joined', {"ok": False, "error": "invalid_token"})
            return
    join_room(session_id)
    emit('joined', {"ok": True, "role": role})

@socketio.on('start_question')
def start_question(data):
    session_id = data['sessionId']
    q_idx = int(data.get('qIndex'))
    st = SESSIONS.get(session_id)
    if not st: return
    st["current_q"] = q_idx
    st["active"] = True
    st["rolling"] = RollingWindow(maxlen=60)
    create_question(session_id, q_idx, {
        "startedAt": int(time.time()*1000),
        "voice": {}, "eye": {}, "live": {}
    })
    emit('question_active', {"qIndex": q_idx, "active": True}, room=session_id)

@socketio.on('stop_question')
def stop_question(data):
    session_id = data['sessionId']
    q_idx = int(data.get('qIndex'))
    st = SESSIONS.get(session_id)
    if not st or st["current_q"] != q_idx: return

    v_avg, e_score, e_counts = st["rolling"].snapshot()
    overall = combine_scores(v_avg, e_score, st["voice_weight"], st["eye_weight"])
    st["question_overalls"].append(overall)
    st["active"] = False
    finalize_question(session_id, q_idx, {
        "endedAt": int(time.time()*1000),
        "voiceAvg": v_avg,
        "eyeScore": e_score,
        "overall": overall,
        "eyeCounts": e_counts
    })
    emit('question_active', {"qIndex": q_idx, "active": False, "final": {
        "voiceAvg": v_avg, "eyeScore": e_score, "overall": overall
    }}, room=session_id)

def final_session_score(session_id):
    mode = os.getenv("AGGREGATION_MODE","average") # "sum" or "average"
    vals = SESSIONS[session_id]["question_overalls"]
    if not vals: return 0.0
    if mode == "sum":
        return float(np.sum(vals))
    return float(np.mean(vals))

@socketio.on('finish_session')
def finish_session(data):
    session_id = data['sessionId']
    z = final_session_score(session_id)
    update_session(session_id, {"finalScore": z, "status":"finished"})
    emit('session_finished', {"finalScore": z}, room=session_id)

@socketio.on('audio_chunk')
def handle_audio_chunk(data):
    session_id = data['sessionId']
    st = SESSIONS.get(session_id)
    if not st or not st["active"]: return

    f32 = np.frombuffer(base64.b64decode(data['float32']), dtype=np.float32)
    pcm16 = float32_to_pcm16(f32)
    if not VAD.is_speech(pcm16):
        return

    probs = predict_emotions(VOICE_MODEL, f32)
    voice_percent = voice_confidence_from_probs(probs)

    st["rolling"].push(voice_percent=voice_percent)

    v_avg, e_score, _ = st["rolling"].snapshot()
    overall = combine_scores(v_avg, e_score, st["voice_weight"], st["eye_weight"])
    save_live_metrics(session_id, {"voiceAvg": v_avg, "eyeScore": e_score, "overall": overall})
    emit('live_update', {"voiceAvg": v_avg, "eyeScore": e_score, "overall": overall}, room=session_id)

@socketio.on('video_frame')
def handle_video_frame(data):
    session_id = data['sessionId']
    st = SESSIONS.get(session_id)
    if not st or not st["active"]: return

    img = data_url_to_bgr(data['frame'])
    label, _ = predict_eye_label(EYE_MODEL, img)
    st["rolling"].push(eye_label=label)

    v_avg, e_score, _ = st["rolling"].snapshot()
    overall = combine_scores(v_avg, e_score, st["voice_weight"], st["eye_weight"])
    save_live_metrics(session_id, {"voiceAvg": v_avg, "eyeScore": e_score, "overall": overall})
    emit('live_update', {"voiceAvg": v_avg, "eyeScore": e_score, "overall": overall, "eyeLabel": label}, room=session_id)

if __name__ == "__main__":
    socketio.run(app, host="0.0.0.0", port=5000)
