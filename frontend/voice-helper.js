/**
 * Bilingual Telugu (te) + English (en) Voice Helper
 * - Audio playback via persistent DOM <audio> + /api/tts (Range-enabled MP3) with
 *   first-gesture unlock, automatic Web Speech watchdog fallback, and persistent Mute control.
 * - Live synchronous SpeechRecognition (continuous=true, maxAlternatives=5, native audio-level
 *   pulse events, 1.8s auto-finalize, te-IN -> en-IN fallback) + inline command fallback.
 */
(function () {
  const MUTE_KEY = "kalavastra_voice_muted";
  const TELUGU_NUMBER_WORDS = {
    "సున్నా": "0",
    "సొన్న": "0",
    "zero": "0",
    "ఒకటి": "1",
    "one": "1",
    "రెండు": "2",
    "two": "2",
    "మూడు": "3",
    "three": "3",
    "నాలుగు": "4",
    "four": "4",
    "ఐదు": "5",
    "five": "5",
    "ఆరు": "6",
    "six": "6",
    "ఏడు": "7",
    "seven": "7",
    "ఎనిమిది": "8",
    "eight": "8",
    "తొమ్మిది": "9",
    "nine": "9",
  };

  class TeluguVoiceHelper {
    constructor() {
      this.lang = "te";
      this.autoSpeak = true;
      this.handsFree = false;
      this.geminiConfigured = false;
      this.muted = localStorage.getItem(MUTE_KEY) === "1";
      this.voices = [];
      this.recognition = null;
      this.isListening = false;
      this.currentAudio = null;
      this.speakSeq = 0;
      this.speakWatchdog = null;
      this.listenTimeout = null;
      this.silenceTimer = null;
      this.meterTimer = null;
      this.resumeTimer = null;
      this._lastListenOpts = null;
      this._suppressAutoResume = false;
      this.audioCtx = null;
      this.unlocked = false;

      this._initVoices();
      this._bindAudioUnlock();
    }

    _initVoices() {
      if (!("speechSynthesis" in window)) return;
      const load = () => {
        this.voices = window.speechSynthesis.getVoices() || [];
      };
      load();
      window.speechSynthesis.onvoiceschanged = load;
    }

    _bindAudioUnlock() {
      const unlock = () => {
        if (this.unlocked) return;
        this.unlocked = true;
        try {
          const Ctx = window.AudioContext || window.webkitAudioContext;
          if (Ctx && !this.audioCtx) {
            this.audioCtx = new Ctx();
          }
          if (this.audioCtx && this.audioCtx.state === "suspended") {
            this.audioCtx.resume().catch(() => {});
          }
        } catch (_err) {}
      };
      document.addEventListener("pointerdown", unlock, { passive: true });
      document.addEventListener("keydown", unlock, { passive: true });
    }

    _playTone(freq = 780, ms = 65) {
      if (this.muted) return;
      try {
        const Ctx = window.AudioContext || window.webkitAudioContext;
        if (!Ctx) return;
        if (!this.audioCtx) this.audioCtx = new Ctx();
        if (this.audioCtx.state === "suspended") {
          this.audioCtx.resume().catch(() => {});
        }
        const osc = this.audioCtx.createOscillator();
        const gain = this.audioCtx.createGain();
        osc.type = "sine";
        osc.frequency.value = freq;
        gain.gain.setValueAtTime(0.045, this.audioCtx.currentTime);
        gain.gain.exponentialRampToValueAtTime(0.001, this.audioCtx.currentTime + ms / 1000);
        osc.connect(gain);
        gain.connect(this.audioCtx.destination);
        osc.start();
        osc.stop(this.audioCtx.currentTime + ms / 1000);
      } catch (_err) {}
    }

    syncMuteUI() {
      const btn = document.getElementById("btnVoiceMute");
      const lbl = document.getElementById("voiceMuteLabel");
      const dict = (window.HANDLOOM_I18N && window.HANDLOOM_I18N[this.lang]) || {};
      if (lbl) {
        lbl.textContent = this.muted
          ? dict.unmuteVoiceBtn || "🔇 Muted"
          : dict.muteVoiceBtn || "🔊 Voice On";
      }
      if (btn) {
        btn.classList.toggle("active", this.muted);
        btn.style.background = this.muted ? "rgba(220, 38, 38, 0.35)" : "";
        btn.style.borderColor = this.muted ? "#fca5a5" : "";
      }
      if (this.muted) {
        this.updateUI("voiceMutedTag");
      }
    }

    setMuted(muted) {
      this.muted = Boolean(muted);
      localStorage.setItem(MUTE_KEY, this.muted ? "1" : "0");
      if (this.muted) {
        this.stopSpeaking();
      } else {
        this.updateUI("voiceReady");
      }
      this.syncMuteUI();
    }

    toggleMute() {
      this.setMuted(!this.muted);
      return this.muted;
    }

    setLanguage(lang) {
      this.lang = lang === "en" ? "en" : "te";
      const dict = window.HANDLOOM_I18N && window.HANDLOOM_I18N[this.lang];
      if (dict && dict.voiceWelcomeIdle) {
        this.updateUI(this.muted ? "voiceMutedTag" : "voiceReady", dict.voiceWelcomeIdle);
      }
      document.querySelectorAll(".floating-lang-btn").forEach((b) => {
        b.classList.toggle("active", b.getAttribute("data-lang") === this.lang);
      });
      const flInput = document.getElementById("floatingCmdInput");
      if (flInput) {
        flInput.placeholder =
          this.lang === "te"
            ? "మాట్లాడండి లేదా కమాండ్ టైప్ చేయండి..."
            : "Speak or type any command...";
      }
      this._syncHandsFreeUI();
      this.syncMuteUI();
    }

    _syncHandsFreeUI() {
      const btn = document.getElementById("btnFloatingHandsFree");
      const lbl = document.getElementById("floatingHandsFreeLabel");
      if (btn) btn.classList.toggle("active", this.handsFree);
      if (lbl) {
        lbl.textContent =
          this.lang === "te"
            ? `హాండ్స్-ఫ్రీ: ${this.handsFree ? "ఆన్" : "ఆఫ్"}`
            : `Hands-Free: ${this.handsFree ? "On" : "Off"}`;
      }
    }

    setAutoSpeak(enabled) {
      this.autoSpeak = Boolean(enabled);
      if (!this.autoSpeak) {
        this.stopSpeaking();
      }
    }

    setHandsFree(enabled) {
      this.handsFree = Boolean(enabled);
      this._suppressAutoResume = !this.handsFree;
      const chk = document.getElementById("chkHandsFree");
      if (chk && chk.checked !== this.handsFree) {
        chk.checked = this.handsFree;
      }
      this._syncHandsFreeUI();
      if (!this.handsFree && this.resumeTimer) {
        clearTimeout(this.resumeTimer);
        this.resumeTimer = null;
      }
    }

    stopListening() {
      this._suppressAutoResume = true;
      if (this.resumeTimer) {
        clearTimeout(this.resumeTimer);
        this.resumeTimer = null;
      }
      if (this.isListening && this.recognition) {
        try {
          this.recognition.stop();
        } catch (_err) {}
      }
      this._resetListenUI();
    }

    _scheduleHandsFreeResume() {
      if (!this.handsFree || this._suppressAutoResume || this.muted || this.isListening || !this._lastListenOpts) {
        return;
      }
      if (this.resumeTimer) clearTimeout(this.resumeTimer);
      this.resumeTimer = setTimeout(() => {
        this.resumeTimer = null;
        if (this.handsFree && !this._suppressAutoResume && !this.muted && !this.isListening && this._lastListenOpts) {
          this.listen(this._lastListenOpts);
        }
      }, 280);
    }

    stopSpeaking() {
      this.speakSeq += 1;
      if (this.speakWatchdog) {
        clearTimeout(this.speakWatchdog);
        this.speakWatchdog = null;
      }
      if (this.resumeTimer) {
        clearTimeout(this.resumeTimer);
        this.resumeTimer = null;
      }
      if (this.currentAudio) {
        try {
          this.currentAudio.pause();
          this.currentAudio.removeAttribute("src");
          this.currentAudio.load();
        } catch (_err) {}
        this.currentAudio = null;
      }
      if ("speechSynthesis" in window) {
        try {
          window.speechSynthesis.cancel();
        } catch (_err) {}
      }
    }

    _pickVoice(targetLang) {
      if (!this.voices.length) return null;
      const prefix = targetLang === "te" ? "te" : "en";
      const candidates = this.voices.filter((v) => v.lang.toLowerCase().startsWith(prefix));
      if (!candidates.length) return null;
      const natural = candidates.find(
        (v) =>
          v.lang.toLowerCase().startsWith(`${prefix}-in`) &&
          /natural|online|google|neural/i.test(v.name)
      );
      if (natural) return natural;
      const exact = candidates.find((v) => v.lang.toLowerCase().startsWith(`${prefix}-in`));
      if (exact) return exact;
      const anyNatural = candidates.find((v) => /natural|online|google|neural/i.test(v.name));
      return anyNatural || candidates[0];
    }

    updateUI(statusKey, transcriptText) {
      const tagEl = document.getElementById("voiceStatusTag");
      const textEl = document.getElementById("voiceSubtitle");
      const flStatus = document.getElementById("floatingVoiceStatus");
      const flText = document.getElementById("floatingVoiceText");
      const flMic = document.getElementById("btnFloatingMic");
      const dict = (window.HANDLOOM_I18N && window.HANDLOOM_I18N[this.lang]) || {};
      if (tagEl && dict[statusKey]) {
        tagEl.textContent = dict[statusKey];
      }
      if (flStatus && dict[statusKey]) {
        flStatus.textContent = dict[statusKey];
      }
      if (textEl && transcriptText) {
        textEl.textContent = transcriptText;
      }
      if (flText && transcriptText) {
        flText.textContent = transcriptText;
      }
      if (flMic) {
        flMic.classList.toggle("speaking", statusKey === "voiceSpeakingTag");
      }
    }

    _cleanForSpeech(text, speakLang) {
      let cleaned = (text || "").replace(/[•🔔🧵📍👤🎙️🔊🔇✓✕×📦★🎨👗⚡]+/g, " ");
      cleaned = cleaned.replace(/(\d),(?=\d)/g, "$1");
      if (speakLang === "te") {
        cleaned = cleaned.replace(/₹\s*(\d+(?:\.\d+)?)/g, "$1 రూపాయలు").replace(/₹/g, " రూపాయలు ");
        cleaned = cleaned.replace(/(\d+(?:\.\d+)?)\s*cm\b/gi, "$1 సెంటీమీటర్లు");
      } else {
        cleaned = cleaned.replace(/₹\s*(\d+(?:\.\d+)?)/g, "$1 rupees").replace(/₹/g, " rupees ");
        cleaned = cleaned.replace(/(\d+(?:\.\d+)?)\s*cm\b/gi, "$1 centimeters");
      }
      return cleaned.replace(/\s+/g, " ").trim();
    }

    _fallbackSpeechSynthesis(displayText, speakLang, seq) {
      if (this.muted || !("speechSynthesis" in window) || seq !== this.speakSeq) {
        this.updateUI(this.muted ? "voiceMutedTag" : "voiceReady", displayText);
        return;
      }
      try {
        window.speechSynthesis.cancel();
        const spokenText = this._cleanForSpeech(displayText, speakLang);
        const utterance = new SpeechSynthesisUtterance(spokenText);
        utterance.lang = speakLang === "te" ? "te-IN" : "en-IN";
        utterance.rate = speakLang === "te" ? 0.96 : 1.02;
        utterance.pitch = 1.02;
        utterance.volume = 1.0;
        const chosenVoice = this._pickVoice(speakLang);
        if (chosenVoice) utterance.voice = chosenVoice;
        utterance.onend = () => {
          if (seq === this.speakSeq) {
            this.updateUI("voiceReady", displayText);
            this._scheduleHandsFreeResume();
          }
        };
        utterance.onerror = () => {
          if (seq === this.speakSeq) {
            this.updateUI("voiceReady", displayText);
            this._scheduleHandsFreeResume();
          }
        };
        window.speechSynthesis.speak(utterance);
      } catch (_err) {
        this.updateUI("voiceReady", displayText);
      }
    }

    speak(text, { force = false, langOverride = null } = {}) {
      if (!text) return;
      const speakLang = langOverride || this.lang;

      if (this.muted) {
        this.updateUI("voiceMutedTag", text);
        return;
      }

      this.updateUI("voiceSpeakingTag", text);
      if (!force && !this.autoSpeak) {
        this.updateUI("voiceReady", text);
        return;
      }

      this.stopSpeaking();
      const seq = this.speakSeq;
      const spokenText = this._cleanForSpeech(text, speakLang);
      if (!spokenText) {
        this.updateUI("voiceReady", text);
        return;
      }

      const apiBase = (window.KALAVASTRA_API_BASE || "").replace(/\/+$/, "");
      const ttsUrl = `${apiBase}/api/tts?lang=${encodeURIComponent(speakLang)}&text=${encodeURIComponent(spokenText)}`;
      const audioEl = document.getElementById("kalavastraTtsAudio") || new Audio();
      this.currentAudio = audioEl;
      let startedPlaying = false;

      const triggerFallback = () => {
        if (seq !== this.speakSeq || startedPlaying) return;
        if (this.speakWatchdog) {
          clearTimeout(this.speakWatchdog);
          this.speakWatchdog = null;
        }
        try {
          audioEl.pause();
        } catch (_e) {}
        this.currentAudio = null;
        this._fallbackSpeechSynthesis(text, speakLang, seq);
      };

      audioEl.onplaying = () => {
        if (seq !== this.speakSeq) return;
        startedPlaying = true;
        if (this.speakWatchdog) {
          clearTimeout(this.speakWatchdog);
          this.speakWatchdog = null;
        }
      };

      audioEl.onended = () => {
        if (seq === this.speakSeq) {
          this.currentAudio = null;
          this.updateUI("voiceReady", text);
          this._scheduleHandsFreeResume();
        }
      };

      audioEl.onerror = triggerFallback;
      audioEl.src = ttsUrl;
      audioEl.volume = 1.0;

      this.speakWatchdog = setTimeout(triggerFallback, 8000);

      try {
        const playPromise = audioEl.play();
        if (playPromise && typeof playPromise.catch === "function") {
          playPromise.catch(triggerFallback);
        }
      } catch (_err) {
        triggerFallback();
      }
    }

    speakKey(key, { force = true } = {}) {
      const dict = window.HANDLOOM_I18N[this.lang];
      if (dict && dict[key]) {
        this.speak(dict[key], { force });
      }
    }

    extractDigits(spokenText) {
      let normalized = (spokenText || "").toLowerCase();
      Object.entries(TELUGU_NUMBER_WORDS).forEach(([word, digit]) => {
        normalized = normalized.replaceAll(word, digit);
      });
      return normalized.replace(/\D/g, "");
    }

    _setMeterActive(levelPct, colorHex) {
      const track = document.getElementById("voiceLevelTrack");
      const fill = document.getElementById("voiceLevelFill");
      const wave = document.getElementById("voiceWaveBars");
      const flWave = document.getElementById("floatingWaveBars");
      if (track) track.style.display = levelPct > 0 ? "block" : "none";
      if (wave) wave.classList.toggle("active", levelPct > 0);
      if (flWave) flWave.classList.toggle("active", levelPct > 0);
      if (fill) {
        fill.style.width = `${levelPct}%`;
        if (colorHex) fill.style.background = colorHex;
      }
    }

    _resetListenUI() {
      this.isListening = false;
      if (this.silenceTimer) {
        clearTimeout(this.silenceTimer);
        this.silenceTimer = null;
      }
      if (this.listenTimeout) {
        clearTimeout(this.listenTimeout);
        this.listenTimeout = null;
      }
      if (this.meterTimer) {
        clearInterval(this.meterTimer);
        this.meterTimer = null;
      }
      this._setMeterActive(0);
      const micBtn = document.getElementById("btnVoiceMic");
      const flMic = document.getElementById("btnFloatingMic");
      const micLabel = document.getElementById("micBtnLabel");
      const pulseDot = document.getElementById("voicePulseDot");
      const dict = (window.HANDLOOM_I18N && window.HANDLOOM_I18N[this.lang]) || {};
      if (micBtn) micBtn.classList.remove("active");
      if (flMic) flMic.classList.remove("listening");
      if (micLabel && dict.micStart) micLabel.textContent = dict.micStart;
      if (pulseDot) pulseDot.classList.remove("listening");
    }

    listen({ onResult, onAudio, onError } = {}) {
      const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;

      if (this.isListening && this._mediaRecorder) {
        try {
          this._mediaRecorder.stop();
        } catch (_e) {}
        return;
      }

      if (this.isListening && this.recognition) {
        this.stopListening();
        return;
      }

      if (onResult || onAudio) {
        this._lastListenOpts = { onResult, onAudio, onError };
      }
      this._suppressAutoResume = false;
      this.stopSpeaking();
      this._playTone(820, 65);

      if (this.geminiConfigured && onAudio && navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
        this._recordGeminiAudio({ onAudio, onError });
        return;
      }

      if (!SpeechRec) {
        const msg =
          this.lang === "te"
            ? "ఈ బ్రౌజర్‌లో వాయిస్-టు-టెక్స్ట్ అందుబాటులో లేదు. క్రింద ఉన్న కమాండ్ బాక్స్ లేదా బటన్లను ఉపయోగించండి."
            : "Live Speech-to-Text is unsupported in this browser. Type your command below or tap a quick button.";
        this._resetListenUI();
        this.updateUI("voiceReady", msg);
        const inp = document.getElementById("voiceCmdInput");
        if (inp) inp.focus();
        if (!this.muted) this.speak(msg, { force: true });
        if (onError) onError(msg);
        return;
      }

      const startRecognition = (recLang, isRetry) => {
        const rec = new SpeechRec();
        this.recognition = rec;
        rec.lang = recLang;
        rec.interimResults = true;
        rec.continuous = true;
        rec.maxAlternatives = 5;

        const micBtn = document.getElementById("btnVoiceMic");
        const micLabel = document.getElementById("micBtnLabel");
        const pulseDot = document.getElementById("voicePulseDot");
        const dict = window.HANDLOOM_I18N[this.lang];

        let committedSegments = [];
        let latestTranscript = "";
        let allAltCandidates = [];
        let handled = false;
        let retriedFallbackLang = false;

        this.isListening = true;
        const flMic = document.getElementById("btnFloatingMic");
        const flHud = document.getElementById("floatingVoiceHud");
        if (micBtn) micBtn.classList.add("active");
        if (flMic) flMic.classList.add("listening");
        if (flHud) flHud.classList.remove("hidden");
        if (micLabel) micLabel.textContent = dict.micListening;
        if (pulseDot) pulseDot.classList.add("listening");
        this.updateUI("voiceListeningTag", dict.micListening);
        this._setMeterActive(22, "#f59e0b");

        rec.onaudiostart = () => {
          this._setMeterActive(45, "#f59e0b");
        };
        rec.onsoundstart = () => {
          this._setMeterActive(78, "#34d399");
        };
        rec.onspeechstart = () => {
          this._setMeterActive(94, "#34d399");
        };

        const finishWithTranscript = () => {
          if (handled) return;
          const full = [...committedSegments, latestTranscript]
            .filter(Boolean)
            .join(" ")
            .replace(/\s+/g, " ")
            .trim();
          handled = true;
          try {
            rec.stop();
          } catch (_e) {}
          this._resetListenUI();
          if (full) {
            const cmdInput = document.getElementById("voiceCmdInput");
            if (cmdInput && document.activeElement !== cmdInput) {
              cmdInput.value = "";
            }
            this._playTone(980, 50);
            this.updateUI("voiceReady", `"${full}"`);
            if (onResult) onResult(full, allAltCandidates);
          } else {
            const noSpeechMsg =
              this.lang === "te"
                ? "మాట వినిపించలేదు. మైక్ నొక్కి మళ్లీ చెప్పండి లేదా క్రింద కమాండ్ టైప్ చేయండి."
                : "Did not catch speech. Tap Speak and talk clearly, or type a command below.";
            this.updateUI("voiceReady", noSpeechMsg);
          }
        };

        this.listenTimeout = setTimeout(finishWithTranscript, 12000);

        rec.onresult = (event) => {
          let interim = "";
          this._setMeterActive(96, "#34d399");
          for (let i = event.resultIndex; i < event.results.length; i += 1) {
            const altTexts = [];
            for (let k = 0; k < event.results[i].length; k++) {
              const cand = event.results[i][k].transcript.trim();
              if (cand) {
                altTexts.push(cand);
                if (!allAltCandidates.includes(cand)) allAltCandidates.push(cand);
              }
            }
            const best = altTexts[0] || "";
            if (event.results[i].isFinal) {
              if (best && !committedSegments.includes(best)) {
                committedSegments.push(best);
              }
              latestTranscript = "";
            } else {
              interim = best;
              latestTranscript = best;
            }
          }
          const preview = [...committedSegments, interim].filter(Boolean).join(" ").trim();
          if (preview) {
            this.updateUI("voiceListeningTag", `"${preview}..."`);
            const cmdInput = document.getElementById("voiceCmdInput");
            if (cmdInput && document.activeElement !== cmdInput) {
              cmdInput.value = preview;
            }
            if (this.silenceTimer) clearTimeout(this.silenceTimer);
            const hasFinal = committedSegments.length > 0 && !interim;
            this.silenceTimer = setTimeout(finishWithTranscript, hasFinal ? 350 : 680);
          }
        };

        rec.onerror = (event) => {
          if (event.error === "language-not-supported" && !isRetry && recLang !== "en-IN") {
            retriedFallbackLang = true;
            try {
              rec.stop();
            } catch (_e) {}
            startRecognition("en-IN", true);
            return;
          }

          if (
            (event.error === "network" || event.error === "language-not-supported") &&
            this.geminiConfigured &&
            onAudio &&
            navigator.mediaDevices &&
            navigator.mediaDevices.getUserMedia
          ) {
            handled = true;
            try {
              rec.stop();
            } catch (_e) {}
            this._resetListenUI();
            this._recordGeminiAudio({ onAudio, onError });
            return;
          }

          if (event.error === "no-speech" && !committedSegments.length && !latestTranscript) {
            return;
          }

          let errMsg;
          if (event.error === "not-allowed" || event.error === "service-not-allowed") {
            errMsg =
              this.lang === "te"
                ? "మైక్రోఫోన్ అనుమతి నిరాకరించబడింది. బ్రౌజర్ మైక్ అనుమతి ఇవ్వండి లేదా క్రింద కమాండ్ టైప్ చేయండి."
                : "Microphone permission blocked. Allow mic access in browser settings or type a command below.";
          } else if (event.error === "network") {
            errMsg =
              this.lang === "te"
                ? "ఈ బ్రౌజర్‌లో క్లౌడ్ వాయిస్ గుర్తింపు కనెక్ట్ కాలేదు. క్రింది కమాండ్ బాక్స్‌లో టైప్ చేయండి."
                : "Browser speech service unreachable here. Type your command below or click any quick chip.";
          } else if (event.error === "audio-capture") {
            errMsg =
              this.lang === "te"
                ? "మైక్రోఫోన్ కనుగొనబడలేదు. దయచేసి మైక్ తనిఖీ చేయండి లేదా క్రింది కమాండ్ బాక్స్ వాడండి."
                : "No microphone detected. Check your mic or type your command below.";
          } else {
            errMsg =
              this.lang === "te"
                ? "మాట స్పష్టంగా వినిపించలేదు. మళ్లీ ప్రయత్నించండి లేదా క్రింది కమాండ్ బాక్స్ వాడండి."
                : "Could not hear clearly. Please try again or type your command below.";
          }
          handled = true;
          this._resetListenUI();
          this.updateUI("voiceReady", errMsg);
          const inp = document.getElementById("voiceCmdInput");
          if (inp) inp.focus();
          if (onError) onError(errMsg);
        };

        rec.onend = () => {
          if (retriedFallbackLang || handled) return;
          finishWithTranscript();
        };

        // Start recognition synchronously inside the user's click event
        try {
          rec.start();
        } catch (_err) {
          this._resetListenUI();
          const msg =
            this.lang === "te"
              ? "మైక్ ప్రారంభించడంలో లోపం. దయచేసి మళ్లీ ప్రయత్నించండి లేదా క్రింది కమాండ్ టైప్ చేయండి."
              : "Could not start microphone. Please try again or type your command below.";
          this.updateUI("voiceReady", msg);
          if (onError) onError(msg);
        }
      };

      startRecognition(this.lang === "te" ? "te-IN" : "en-IN", false);
    }

    _recordGeminiAudio({ onAudio, onError } = {}) {
      const dict = (window.HANDLOOM_I18N && window.HANDLOOM_I18N[this.lang]) || {};
      const micBtn = document.getElementById("btnVoiceMic");
      const micLabel = document.getElementById("micBtnLabel");
      const pulseDot = document.getElementById("voicePulseDot");

      navigator.mediaDevices
        .getUserMedia({
          audio: {
            echoCancellation: true,
            noiseSuppression: true,
            autoGainControl: true,
            channelCount: 1,
          },
        })
        .then((stream) => {
          const chunks = [];
          const preferredTypes = ["audio/webm;codecs=opus", "audio/webm", "audio/mp4"];
          const mimeType = preferredTypes.find((t) => MediaRecorder.isTypeSupported(t)) || "";
          const recOpts = mimeType ? { mimeType, audioBitsPerSecond: 48000 } : { audioBitsPerSecond: 48000 };
          const mr = new MediaRecorder(stream, recOpts);
          this._mediaRecorder = mr;
          this.isListening = true;
          const flMic = document.getElementById("btnFloatingMic");
          const flHud = document.getElementById("floatingVoiceHud");
          if (micBtn) micBtn.classList.add("active");
          if (flMic) flMic.classList.add("listening");
          if (flHud) flHud.classList.remove("hidden");
          if (micLabel) micLabel.textContent = dict.micListening || "Listening...";
          if (pulseDot) pulseDot.classList.add("listening");
          this.updateUI(
            "voiceListeningTag",
            this.lang === "te" ? "Gemini వాయిస్ వింటోంది..." : "Gemini AI listening (speak now)..."
          );
          this._setMeterActive(28, "#38bdf8");

          let analyser = null;
          let sourceNode = null;
          let heardSpeech = false;
          let consecutiveLoud = 0;
          let ambientSamples = [];
          let noiseFloor = 0.02;
          let lastLoudAt = Date.now();
          let userCancelled = false;
          try {
            const Ctx = window.AudioContext || window.webkitAudioContext;
            if (Ctx) {
              if (!this.audioCtx) this.audioCtx = new Ctx();
              if (this.audioCtx.state === "suspended") this.audioCtx.resume().catch(() => {});
              analyser = this.audioCtx.createAnalyser();
              analyser.fftSize = 256;
              sourceNode = this.audioCtx.createMediaStreamSource(stream);
              sourceNode.connect(analyser);
              const dataArr = new Uint8Array(analyser.frequencyBinCount);
              this.meterTimer = setInterval(() => {
                if (!analyser) return;
                analyser.getByteTimeDomainData(dataArr);
                let sum = 0;
                for (let i = 0; i < dataArr.length; i += 1) {
                  const v = (dataArr[i] - 128) / 128;
                  sum += v * v;
                }
                const rms = Math.sqrt(sum / dataArr.length);
                if (ambientSamples.length < 3) {
                  ambientSamples.push(rms);
                  const avg = ambientSamples.reduce((a, b) => a + b, 0) / ambientSamples.length;
                  noiseFloor = Math.max(0.022, Math.min(0.08, avg * 2.1));
                }
                const pct = Math.min(100, Math.max(16, Math.round(rms * 450)));
                const isLoud = rms > noiseFloor;
                if (isLoud) {
                  consecutiveLoud += 1;
                  if (consecutiveLoud >= 2) {
                    heardSpeech = true;
                  }
                  lastLoudAt = Date.now();
                } else {
                  consecutiveLoud = 0;
                }
                this._setMeterActive(pct, isLoud ? "#34d399" : "#38bdf8");
                if (heardSpeech && Date.now() - lastLoudAt > 950 && mr.state === "recording") {
                  mr.stop();
                }
              }, 80);
            }
          } catch (_e) {}

          const stopTimer = setTimeout(() => {
            if (mr.state === "recording") {
              if (!heardSpeech) userCancelled = true;
              mr.stop();
            }
          }, 8500);

          mr.ondataavailable = (e) => {
            if (e.data && e.data.size > 0) chunks.push(e.data);
          };

          mr.onstop = () => {
            clearTimeout(stopTimer);
            if (this.meterTimer) {
              clearInterval(this.meterTimer);
              this.meterTimer = null;
            }
            try {
              if (sourceNode) sourceNode.disconnect();
            } catch (_e) {}
            stream.getTracks().forEach((t) => t.stop());
            this._mediaRecorder = null;
            this._resetListenUI();
            if (userCancelled && !heardSpeech) {
              this._suppressAutoResume = true;
              this.updateUI(
                "voiceReady",
                this.lang === "te"
                  ? "మాట వినిపించలేదు. మైక్ నొక్కి మళ్లీ మాట్లాడండి."
                  : "Didn't catch anything. Tap the mic to speak."
              );
              return;
            }
            const blob = new Blob(chunks, { type: mr.mimeType || "audio/webm" });
            if (!blob.size) return;
            const reader = new FileReader();
            reader.onloadend = () => {
              const dataUrl = String(reader.result || "");
              const base64 = dataUrl.includes(",") ? dataUrl.split(",", 2)[1] : dataUrl;
              if (base64 && onAudio) {
                this._playTone(980, 50);
                onAudio(base64, blob.type || "audio/webm");
              }
            };
            reader.readAsDataURL(blob);
          };

          mr.start(100);
        })
        .catch(() => {
          this._resetListenUI();
          const msg =
            this.lang === "te"
              ? "మైక్రోఫోన్ అందుబాటులో లేదు. క్రింది కమాండ్ బాక్స్‌లో టైప్ చేయండి."
              : "Microphone unavailable. Please type your command below.";
          this.updateUI("voiceReady", msg);
          if (onError) onError(msg);
        });
    }
  }

  window.voiceHelper = new TeluguVoiceHelper();
})();
