import { initializeApp } from "https://www.gstatic.com/firebasejs/10.12.2/firebase-app.js";
import { getFirestore, doc, onSnapshot } from "https://www.gstatic.com/firebasejs/10.12.2/firebase-firestore.js";

const BACKEND_WS = window.env.BACKEND_WS;
const socket = io(BACKEND_WS);

// OPTIONAL: paste your Firebase config if you want live mirroring here
const firebaseConfig = {/* your firebase web config */};
const fb = initializeApp(firebaseConfig);
const db = getFirestore(fb);

const sidEl = document.getElementById('sid');
const clink = document.getElementById('clink');
let sessionId = null;

document.getElementById('create').onclick = async () => {
  const body = {
    candidate: document.getElementById('candidate').value || "Unknown",
    zoomLink: document.getElementById('zoom').value || "",
    voiceWeight: parseFloat(document.getElementById('voiceW').value)/100.0,
    eyeWeight: parseFloat(document.getElementById('eyeW').value)/100.0,
  }
  const res = await fetch('http://localhost:5000/api/sessions', {
    method:'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify(body)
  });
  const json = await res.json();
  sessionId = json.sessionId;
  sidEl.textContent = sessionId;

  clink.textContent = json.candidateJoinUrl;
  clink.href = json.candidateJoinUrl;

  socket.emit('join', {sessionId, role:'admin'});

  // live firestore mirroring (optional)
  onSnapshot(doc(db, "sessions", sessionId, "live", "latest"), (snap) => {
    const d = snap.data();
    if(!d) return;
    updateLive(d.voiceAvg, d.eyeScore, d.overall);
  });
}

function updateLive(v,e,o){
  document.getElementById('v').textContent = (v||0).toFixed(1);
  document.getElementById('e').textContent = (e||0).toFixed(1);
  document.getElementById('o').textContent = (o||0).toFixed(1);
}

socket.on('live_update', ({voiceAvg, eyeScore, overall})=>{
  updateLive(voiceAvg, eyeScore, overall);
});

const tbody = document.querySelector('#tbl tbody');

socket.on('question_active', (payload)=>{
  if(payload.active === false && payload.final){
    const q = document.getElementById('qindex').value;
    const tr = document.createElement('tr');
    tr.innerHTML = `<td>${q}</td><td>${payload.final.voiceAvg.toFixed(1)}</td><td>${payload.final.eyeScore.toFixed(1)}</td><td>${payload.final.overall.toFixed(1)}</td>`;
    tbody.appendChild(tr);
  }
})

document.getElementById('start').onclick = () => {
  const qIndex = parseInt(document.getElementById('qindex').value);
  socket.emit('start_question', {sessionId, qIndex});
}

document.getElementById('stop').onclick = () => {
  const qIndex = parseInt(document.getElementById('qindex').value);
  socket.emit('stop_question', {sessionId, qIndex});
}

document.getElementById('finish').onclick = () => {
  socket.emit('finish_session', {sessionId});
}

socket.on('session_finished', ({finalScore})=>{
  document.getElementById('final').textContent = finalScore.toFixed(1);
});
