(() => {
  const byId = id => document.getElementById(id);
  const root = byId('guide'), answer = byId('answer'), state = byId('audio-state');
  const voice = window.speechSynthesis, mic = byId('dictate'), field = byId('question');
  const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  const picker = byId('demo-case');
  if (picker) picker.onchange = () => {
    byId('open-demo').href = '/incidents/' + picker.value + '#guide';
  };
  let recognition, requestId = 0, playback = 0, current;
  const stop = () => {
    playback++;
    voice?.cancel();
    byId('silent').disabled = true;
    state.textContent = '';
  };
  const listen = () => {
    stop();
    recognition?.abort();
    if (!voice || !window.SpeechSynthesisUtterance) {
      state.textContent = 'Speech unavailable. Read the answer above.';
      return;
    }
    const run = playback;
    const parts = [...answer.querySelectorAll('p')].flatMap(p =>
      p.textContent.replaceAll('1930','one nine three zero').replaceAll('cybercrime.gov.in','cybercrime dot gov dot in').split(/(?<=[.?!])\s+/));
    function next() {
      if (run !== playback) return;
      if (!parts.length) { stop(); return; }
      current = new SpeechSynthesisUtterance(parts.shift());
      current.lang = 'en-IN';
      current.rate = Number(byId('speed').value);
      current.voice = voice.getVoices().find(v => v.localService && /^en-IN$/i.test(v.lang))
        || voice.getVoices().find(v => v.localService && /^en/i.test(v.lang)) || null;
      current.onend = next;
      current.onerror = () => {
        if (run === playback) {
          stop();
          state.textContent = 'Audio unavailable. Try Listen or read the answer above.';
        }
      };
      voice.speak(current);
    }
    state.textContent = 'Reading aloud…';
    byId('silent').disabled = false;
    next();
  };
  async function ask(data) {
    const seq = ++requestId;
    stop();
    recognition?.abort();
    if (root.dataset.record) data.incident_id = Number(root.dataset.record);
    else {
      data.category = byId("category").value;
      data.description = byId('description').value;
      data.has_amount = byId('amount').value !== '';
    }
    byId('silent').disabled = false;
    state.textContent = 'Preparing guidance…';
    try {
      const result = await window.Trustnet.api('/api/case-guide', {
        method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)
      });
      if (seq !== requestId) return;
      byId('silent').disabled = true;
      answer.replaceChildren(...result.paragraphs.map(text => {
        const p = document.createElement('p'); p.textContent = text; return p;
      }));
      root.querySelectorAll('[data-topic]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.topic === result.topic)));
      state.textContent = '';
      if (data.topic === 'walk' || byId('auto-read').checked) listen();
    } catch {
      if (seq === requestId) {
        byId('silent').disabled = true;
        state.textContent = 'Unable to update the answer. Check your connection and sign-in.';
        answer.textContent = '';
        const p = document.createElement('p');
        p.textContent = 'If you suspect a fraudulent payment, contact your bank immediately. In India call 1930.';
        answer.append(p);
      }
    }
  }
  root.querySelectorAll('[data-topic]').forEach(b => b.onclick = () => ask({topic:b.dataset.topic}));
  byId('ask-guide').onsubmit = e => {
    e.preventDefault();
    if (field.value.trim()) ask({question:field.value.trim()});
  };
  byId('listen').onclick = listen;
  byId('silent').onclick = () => { requestId++; stop(); };
  if (Recognition && window.isSecureContext) {
    mic.hidden = false;
    mic.onclick = () => {
      if (recognition) { recognition.abort(); return; }
      stop();
      const r = new Recognition();
      r.lang = 'en-IN';
      r.continuous = false;
      r.onresult = event => {
        field.value = event.results[0][0].transcript.slice(0,300);
        field.focus();
        state.textContent = 'Check your question, then press Ask.';
      };
      r.onerror = e => {
        if (e.error !== 'aborted') state.textContent = 'Microphone unavailable. Type your question instead.';
      };
      r.onend = () => {
        recognition = null;
        mic.textContent = 'Use mic';
        if (state.textContent === 'Listening…') state.textContent = '';
      };
      try {
        r.start();
        recognition = r;
        state.textContent = 'Listening…';
        mic.textContent = 'Cancel mic';
      } catch { state.textContent = 'Type your question instead.'; }
    };
  }
  window.addEventListener('pagehide', () => { requestId++; stop(); recognition?.abort(); });
})();
