import os
import firebase_admin
from firebase_admin import credentials, firestore

_cred_path = os.getenv("FIREBASE_CREDENTIALS")
if not firebase_admin._apps:
    cred = credentials.Certificate(_cred_path)
    firebase_admin.initialize_app(cred)

db = firestore.client()

def create_session(session_id, payload):
    db.collection("sessions").document(session_id).set(payload, merge=True)

def update_session(session_id, payload):
    db.collection("sessions").document(session_id).set(payload, merge=True)

def create_question(session_id, q_idx, payload):
    db.collection("sessions").document(session_id).collection("questions").document(str(q_idx)).set(payload, merge=True)

def append_question_metrics(session_id, q_idx, payload):
    db.collection("sessions").document(session_id).collection("questions").document(str(q_idx)).set(payload, merge=True)

def finalize_question(session_id, q_idx, payload):
    db.collection("sessions").document(session_id).collection("questions").document(str(q_idx)).set(payload, merge=True)

def save_live_metrics(session_id, payload):
    db.collection("sessions").document(session_id).collection("live").document("latest").set(payload, merge=True)
