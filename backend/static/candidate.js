const qs = new URLSearchParams(location.search);
const sessionId = qs.get('sid');
const token = qs.get('t');
const zoom = qs.get('z') || '';

document.getElementById('sid').textContent = sessionId || '-';
document.getElementById('openZoom').onclick = ()=> { if (zoom) window.open(zoom, '_blank'); };

const sendEl = document.getElementById('send');
const lvlEl = document.getElementById('lvl');
const video = document.getElementById('cam');

const socket = io(location.origin);
let streaming = false;

socket.emit('join', { sessionId, role: 'candidate', token });

socket.on('joined', (p)=>{
  if(!p.ok){ alert('Join failed: '+(p.error||'')); }
});

(async function init(){
  const stream = await navigator.mediaDevices.getUserMedia({
    audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1 },
    video: { width: 640, height: 480 }
  });
  video.srcObject = stream;

  // AUDIO → 16kHz chunks ~0.5s
  const actx = new AudioContext({ sampleRate: 16000 });
  const src = actx.createMediaStreamSource(stream);
  const proc = actx.createScriptProcessor(4096, 1, 1);
  src.connect(proc); proc.connect(actx.destination);

  let buf = [];
  let last = 0;
  proc.onaudioprocess = (e)=>{
    const ch = e.inputBuffer.getChannelData(0);
    let s=0; for(let i=0;i<ch.length;i++) s+=ch[i]*ch[i];
    const rms=Math.sqrt(s/ch.length);
    lvlEl.textContent = rms.toFixed(3);

    buf.push(new Float32Array(ch));
    const now = performance.now();
    if (streaming && now - last > 500) {
      const total = buf.reduce((t,a)=>t+a.length,0);
      const merged = new Float32Array(total);
      let off=0; buf.forEach(a=>{ merged.set(a,off); off+=a.length; });
      buf = []; last = now;

      const u8 = new Uint8Array(merged.buffer);
      let str = ''; for (let i=0;i<u8.length;i++) str += String.fromCharCode(u8[i]);
      const b64 = btoa(str);

      socket.emit('audio_chunk', { sessionId, float32: b64, sampleRate: 16000 });
    }
  };

  // VIDEO → JPEG frames ~5 fps
  const canvas = document.createElement('canvas');
  const ctx2d = canvas.getContext('2d');
  function sendFrame(){
    if (!streaming) return;
    canvas.width = 320; canvas.height = 240;
    ctx2d.drawImage(video, 0, 0, canvas.width, canvas.height);
    const dataUrl = canvas.toDataURL('image/jpeg', 0.6);
    socket.emit('video_frame', { sessionId, frame: dataUrl });
    setTimeout(sendFrame, 200);
  }

  // Admin controls
  socket.on('question_active', ({active})=>{
    streaming = active;
    sendEl.textContent = active ? 'Yes' : 'No';
    if (active) sendFrame();
  });
})();
