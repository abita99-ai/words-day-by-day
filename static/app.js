(() => {
  "use strict";

  // Global state
  const state = {
    curriculum: null,
    progress: { completed_days: [], starred_ids: [], mistakes: {} },
    settings: {
      voice: localStorage.getItem("voca_voice") || "en-US-JennyNeural",
      indianVoice: localStorage.getItem("voca_indian_voice") || "en-IN-PrabhatNeural",
      speed: (() => {
        const s = parseFloat(localStorage.getItem("voca_speed") || "1.0");
        return Number.isFinite(s) && s >= 0.5 && s <= 2.5 ? s : 1.0;
      })(),
      pauseSeconds: (() => {
        const p = parseInt(localStorage.getItem("voca_pause") || "3", 10);
        return Number.isFinite(p) && p >= 1 && p <= 15 ? p : 3;
      })(),
    },
    // Study view state
    currentDay: null,
    wordIndex: 0,
    steps: [],
    stepIndex: 0,
    isPlaying: false,
    blindMode: false,
    runToken: 0,
    resumeToken: 0,
    currentAudio: null,
    isMobile: /Mobi|Android|iPhone|iPad|iPod/i.test(navigator.userAgent) || window.matchMedia("(pointer: coarse)").matches,
    homeFilter: "active",
    // Recorder state
    mediaRecorder: null,
    recordedChunks: [],
    recordedUrl: null,
    isRecording: false,
    // Review state
    quickPlaying: false,
    quickIndex: 0,
    quickToken: 0,
    quizIndex: 0,
    quizScore: 0,
    quizResults: {},
  };

  const $ = (id) => document.getElementById(id);

  // Views
  const views = {
    home: $("view-home"),
    study: $("view-study"),
    review: $("view-review"),
  };
  let activeView = "home";
  const viewHistory = [];

  function showView(name, pushHistory = true) {
    stopAllPlayback();
    if (pushHistory && activeView !== name) {
      viewHistory.push(activeView);
      try {
        window.history.pushState({ view: name }, "");
      } catch {}
    }
    activeView = name;
    Object.entries(views).forEach(([k, el]) => {
      el.hidden = k !== name;
    });
    const searchWrap = $("header-search-wrap");
    if (searchWrap) {
      searchWrap.hidden = name !== "home";
    }
    if (name !== "home") {
      window.scrollTo(0, 0);
    }
  }

  function goToPreviousView() {
    const prev = viewHistory.pop() || "home";
    showView(prev, false);
  }

  window.addEventListener("popstate", () => {
    if (activeView !== "home") {
      const prev = viewHistory.pop() || "home";
      showView(prev, false);
    }
  });

  const SILENT_WAV = "data:audio/wav;base64,UklGRigAAABXQVZFZm10IBIAAAABAAEARKwAAIhYAQACABAAAABkYXRhAgAAAAEA";
  const sharedAudio = new Audio();
  sharedAudio.preload = "auto";
  let audioUnlocked = !state.isMobile;
  let activeAudioCleanup = null;

  function unlockAudioPlayer() {
    if (!state.isMobile || audioUnlocked || activeAudioCleanup || state.currentAudio || !sharedAudio.paused) return;
    try {
      sharedAudio.muted = true;
      sharedAudio.src = SILENT_WAV;
      const p = sharedAudio.play();
      if (p && typeof p.then === "function") {
        p.then(() => {
          audioUnlocked = true;
          sharedAudio.muted = false;
          // Only pause the silent unlock clip; never pause if playTts already replaced src.
          if (sharedAudio.src === SILENT_WAV) {
            sharedAudio.pause();
          }
        }).catch(() => {
          sharedAudio.muted = false;
        });
      } else {
        audioUnlocked = true;
        sharedAudio.muted = false;
      }
    } catch {
      sharedAudio.muted = false;
    }
  }

  if (state.isMobile) {
    document.addEventListener("pointerdown", unlockAudioPlayer, { capture: true, passive: true });
    document.addEventListener("keydown", unlockAudioPlayer, { capture: true, passive: true });
  }

  function stopCurrentAudio() {
    if (activeAudioCleanup) {
      const cleanup = activeAudioCleanup;
      activeAudioCleanup = null;
      cleanup();
    }
    if (state.currentAudio) {
      state.currentAudio.pause();
      state.currentAudio = null;
    }
  }

  function cancelAutoResume() {
    state.resumeToken++;
  }

  function stopAllPlayback() {
    state.runToken++;
    state.quickToken++;
    cancelAutoResume();
    state.isPlaying = false;
    state.quickPlaying = false;
    stopCurrentAudio();
    updatePlayButton();
    updateQuickPlayButton();
    $("countdown-badge").hidden = true;
  }

  async function scheduleAutoResume(prefixMsg) {
    if (state.isMobile) return;
    const token = ++state.resumeToken;
    for (let s = 3; s >= 1; s--) {
      if (state.resumeToken !== token || state.isPlaying || state.isRecording) return;
      $("recorder-status").textContent = `${prefixMsg} (${s}초 후 자동 학습 재개...)`;
      const ok = await sleep(1000, state, "resumeToken", token);
      if (!ok) return;
    }
    if (state.resumeToken === token && !state.isPlaying && !state.isRecording && !views.study.hidden) {
      $("recorder-status").textContent = "자동 학습을 재개합니다.";
      runStudyLoop();
    }
  }

  function sleep(ms, tokenObj, tokenKey, expectedToken) {
    return new Promise((resolve) => {
      const start = Date.now();
      const timer = setInterval(() => {
        if (tokenObj[tokenKey] !== expectedToken) {
          clearInterval(timer);
          resolve(false);
          return;
        }
        if (Date.now() - start >= ms) {
          clearInterval(timer);
          resolve(true);
        }
      }, 60);
    });
  }

  const ttsBlobCache = new Map();

  function buildTtsUrl(text, voice) {
    return `/api/tts?text=${encodeURIComponent(text)}&voice=${encodeURIComponent(voice)}`;
  }

  function getCachedAudioUrl(text, voice) {
    const url = buildTtsUrl(text, voice);
    if (ttsBlobCache.has(url)) {
      return ttsBlobCache.get(url);
    }
    const controller = typeof AbortController !== "undefined" ? new AbortController() : null;
    const timeoutId = controller ? setTimeout(() => controller.abort(), 15000) : null;
    const promise = fetch(url, controller ? { signal: controller.signal } : undefined)
      .then((res) => {
        if (!res.ok) throw new Error(`TTS fetch failed (${res.status})`);
        return res.blob();
      })
      .then((blob) => URL.createObjectURL(blob))
      .catch((err) => {
        ttsBlobCache.delete(url);
        throw err;
      })
      .finally(() => {
        if (timeoutId) clearTimeout(timeoutId);
      });
    ttsBlobCache.set(url, promise);
    return promise;
  }

  function prefetchWordAudio(word) {
    if (!word) return;
    const primary = state.settings.voice;
    const indian = state.settings.indianVoice;
    const warm = (t, v) => getCachedAudioUrl(t, v).catch(() => {});
    if (word.type === "comparison" && word.comparison) {
      const { avoid, prefer_tts } = word.comparison;
      warm(`Instead of ${avoid}, say ${prefer_tts}`, primary);
      warm(prefer_tts, primary);
      warm(prefer_tts, indian);
    } else {
      warm(word.word, primary);
      warm(word.word, indian);
    }
    (word.expressions || []).forEach((expr) => {
      warm(expr.en, primary);
      warm(expr.en, indian);
    });
  }

  async function playTts(text, speed = state.settings.speed, tokenObj = state, tokenKey = "runToken", expectedToken = state.runToken, voiceOverride = null) {
    state.lastAudioError = null;
    if (tokenObj[tokenKey] !== expectedToken) return false;
    const safeSpeed = Number.isFinite(speed) && speed >= 0.5 && speed <= 2.5 ? speed : 1.0;
    const targetVoice = voiceOverride || state.settings.voice;
    const rawUrl = buildTtsUrl(text, targetVoice);
    let audioSrc;
    try {
      audioSrc = await getCachedAudioUrl(text, targetVoice);
    } catch {
      if (tokenObj[tokenKey] === expectedToken) {
        state.lastAudioError = "error";
      }
      return false;
    }
    if (tokenObj[tokenKey] !== expectedToken) return false;

    const attemptPlay = (srcUrl, useFreshAudio) =>
      new Promise((resolve) => {
        stopCurrentAudio();
        if (tokenObj[tokenKey] !== expectedToken) {
          resolve({ ok: false, retryFresh: false, retryRaw: false });
          return;
        }
        const audio = useFreshAudio ? new Audio() : sharedAudio;
        let settled = false;
        let watchdog = null;
        let stallTimer = null;

        const finish = (ok, errReason = null, retryFresh = false, retryRaw = false) => {
          if (settled) return;
          settled = true;
          if (watchdog) clearTimeout(watchdog);
          if (stallTimer) clearTimeout(stallTimer);
          audio.onended = null;
          audio.onerror = null;
          audio.onloadedmetadata = null;
          if (activeAudioCleanup) activeAudioCleanup = null;
          if (state.currentAudio === audio) state.currentAudio = null;
          if (!ok && errReason) state.lastAudioError = errReason;
          resolve({ ok: ok && tokenObj[tokenKey] === expectedToken, retryFresh, retryRaw });
        };

        activeAudioCleanup = () => finish(false, null, false, false);

        audio.onended = null;
        audio.onerror = null;
        audio.onloadedmetadata = null;
        if (!useFreshAudio) {
          try {
            audio.pause();
          } catch {}
        }
        audio.muted = false;
        audio.src = srcUrl;
        audio.playbackRate = safeSpeed;
        audio.onloadedmetadata = () => {
          audio.playbackRate = safeSpeed;
          if (Number.isFinite(audio.duration) && audio.duration > 0) {
            if (watchdog) clearTimeout(watchdog);
            const expectedMs = Math.ceil((audio.duration * 1000) / safeSpeed) + 5000;
            watchdog = setTimeout(() => finish(false, "error"), Math.max(8000, expectedMs));
          }
        };
        audio.onended = () => finish(true);
        audio.onerror = () => {
          const canRetryRaw = srcUrl !== rawUrl;
          finish(false, canRetryRaw ? null : "error", false, canRetryRaw);
        };
        state.currentAudio = audio;

        watchdog = setTimeout(() => finish(false, "error"), 20000);

        try {
          const playPromise = audio.play();
          if (playPromise && typeof playPromise.then === "function") {
            playPromise
              .then(() => {
                audioUnlocked = true;
                audio.playbackRate = safeSpeed;
                stallTimer = setTimeout(() => {
                  if (!settled && audio.currentTime === 0 && !audio.ended) {
                    finish(false, "error");
                  }
                }, 6000);
              })
              .catch((err) => {
                const isAutoplay = err && (err.name === "NotAllowedError" || String(err).includes("NotAllowedError"));
                const isAbort = err && err.name === "AbortError";
                if (isAbort && !useFreshAudio && tokenObj[tokenKey] === expectedToken) {
                  finish(false, null, true, false);
                  return;
                }
                finish(false, isAutoplay ? "autoplay" : isAbort ? null : "error");
              });
          }
        } catch {
          finish(false, "error");
        }
      });

    const preferFresh = !state.isMobile;
    let result = await attemptPlay(audioSrc, preferFresh);
    if (result.retryFresh && tokenObj[tokenKey] === expectedToken) {
      result = await attemptPlay(audioSrc, true);
    }
    if (result.retryRaw && tokenObj[tokenKey] === expectedToken) {
      result = await attemptPlay(rawUrl, true);
    }
    return result.ok;
  }

  async function runCountdown(seconds, tokenObj, tokenKey, expectedToken) {
    const badge = $("countdown-badge");
    badge.hidden = false;
    for (let s = seconds; s >= 1; s--) {
      if (tokenObj[tokenKey] !== expectedToken) {
        badge.hidden = true;
        return false;
      }
      badge.textContent = String(s);
      const ok = await sleep(1000, tokenObj, tokenKey, expectedToken);
      if (!ok) {
        badge.hidden = true;
        return false;
      }
    }
    badge.hidden = true;
    return true;
  }

  function getSavedSession() {
    if (state.progress && state.progress.last_session) {
      return state.progress.last_session;
    }
    try {
      const raw = localStorage.getItem("voca_last_session");
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  }

  function saveLastSession(day, wordIndex, wordText) {
    const session = { day, word_index: wordIndex, word: wordText };
    state.progress.last_session = session;
    try {
      localStorage.setItem("voca_last_session", JSON.stringify(session));
    } catch {}
    fetch("/api/progress", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ last_session: session }),
    }).catch(() => {});
  }

  function askResumeOrRestart(dayNumber, savedSession) {
    return new Promise((resolve) => {
      const dlg = $("resume-dialog");
      const msg = $("resume-message");
      const num = (savedSession.word_index || 0) + 1;
      msg.textContent = `Day ${dayNumber}에서 이전에 학습하던 기록(${num}번 단어: "${savedSession.word}")이 있습니다. 어디부터 시작할까요?`;
      const onClose = () => {
        unlockAudioPlayer();
        dlg.removeEventListener("close", onClose);
        resolve(dlg.returnValue);
      };
      dlg.addEventListener("close", onClose);
      dlg.showModal();
    });
  }

  function loadLocalProgress() {
    try {
      const raw = localStorage.getItem("voca_progress");
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  }

  function saveLocalProgress(progress) {
    try {
      localStorage.setItem("voca_progress", JSON.stringify(progress));
    } catch {}
  }

  function mergeProgress(serverProg, localProg) {
    if (!localProg) return serverProg;
    const completed = Array.from(new Set([...(serverProg.completed_days || []), ...(localProg.completed_days || [])])).sort((a, b) => a - b);
    const starred = Array.from(new Set([...(serverProg.starred_ids || []), ...(localProg.starred_ids || [])])).sort((a, b) => a - b);
    const mistakes = { ...(localProg.mistakes || {}), ...(serverProg.mistakes || {}) };
    const last_session = serverProg.last_session || localProg.last_session || null;
    return { ...serverProg, completed_days: completed, starred_ids: starred, mistakes, last_session };
  }

  // ---------------- Curriculum / Home ----------------
  async function loadCurriculum() {
    const res = await fetch("/api/curriculum");
    const data = await res.json();
    state.curriculum = data;
    state.progress = mergeProgress(data.progress, loadLocalProgress());
    saveLocalProgress(state.progress);
    populateVoiceSelect(data.voices, data.indian_voices);
    if (state.isMobile) {
      $("recorder-box").hidden = true;
    }
    renderHome();

    const saved = getSavedSession();
    if (saved && saved.day) {
      const choice = await askResumeOrRestart(saved.day, saved);
      if (choice === "resume") {
        openDay(saved.day, saved.word_index || 0);
      } else if (choice === "restart") {
        openDay(saved.day, 0);
      }
    }
  }

  function populateVoiceSelect(voices, indianVoices) {
    const sel = $("setting-voice");
    sel.innerHTML = "";
    Object.entries(voices).forEach(([id, label]) => {
      if (id.startsWith("en-IN-")) return;
      const opt = document.createElement("option");
      opt.value = id;
      opt.textContent = label;
      if (id === state.settings.voice) opt.selected = true;
      sel.appendChild(opt);
    });
    const indSel = $("setting-indian-voice");
    indSel.innerHTML = "";
    Object.entries(indianVoices || { "en-IN-PrabhatNeural": "인도식 남성 (Prabhat)" }).forEach(([id, label]) => {
      const opt = document.createElement("option");
      opt.value = id;
      opt.textContent = label;
      if (id === state.settings.indianVoice) opt.selected = true;
      indSel.appendChild(opt);
    });
    $("setting-speed").value = String(state.settings.speed);
    $("setting-pause").value = String(state.settings.pauseSeconds);
  }

  function renderHome() {
    const { days, total_words, total_days } = state.curriculum;
    const completed = new Set(state.progress.completed_days || []);
    const doneCount = completed.size;
    const pct = total_days ? Math.round((doneCount / total_days) * 100) : 0;

    $("overall-progress-text").textContent = `${doneCount} / ${total_days}일 완료`;
    $("overall-progress-bar").max = Math.max(1, total_days);
    $("overall-progress-bar").value = doneCount;

    $("home-summary").textContent = `총 ${total_words}단어 · ${total_days}일`;

    // Bento Card 1: Profile & Ring
    $("bento-progress-pct").textContent = `${pct}%`;
    $("bento-progress-detail").textContent = `${doneCount} / ${total_days}일 완료`;
    const ring = $("bento-ring-fg");
    if (ring) {
      const circumference = 169.65;
      ring.style.strokeDashoffset = String(circumference * (1 - pct / 100));
    }

    // Bento Card 2: Today's Session
    const nextDayNum = getNextUncompletedDay();
    const nextDay = days.find((d) => d.day === nextDayNum) || days[0];
    if (nextDay) {
      $("bento-next-title").textContent = nextDay.title;
      $("bento-next-sub").textContent = `${nextDay.subtitle} · ${nextDay.count}개`;
    }

    // Bento Card 3: Quick Stats & Comparison Day
    $("bento-starred-count").textContent = String((state.progress.starred_ids || []).length);
    const compDay = days.find((d) => d.title && d.title.includes("비교 표현"));
    if (compDay) {
      $("bento-comp-day").textContent = `Day ${compDay.day}`;
    }

    // Filter Day Grid
    let visibleDays = days;
    if (state.homeFilter === "active") {
      const upcoming = days.filter((d) => !completed.has(d.day));
      visibleDays = upcoming.length ? upcoming.slice(0, 12) : days.slice(-8);
    } else if (state.homeFilter === "review") {
      visibleDays = days.filter((d) => d.type === "review");
    }

    const grid = $("day-grid");
    grid.innerHTML = "";
    visibleDays.forEach((d) => {
      const card = document.createElement("button");
      card.type = "button";
      card.className = "day-card";
      if (d.type === "review") card.classList.add("review-card");
      if (completed.has(d.day)) card.classList.add("completed");

      const statusIcon = completed.has(d.day) ? "✅" : d.type === "review" ? "🔥" : "📘";
      card.innerHTML = `
        <div class="day-card-top">
          <span>${d.title}</span>
          <span>${statusIcon}</span>
        </div>
        <div class="day-card-sub">${escapeHtml(d.subtitle)}</div>
        <div class="day-card-meta">${d.type === "review" ? "빠른 듣기 100 + 중요도 20 퀴즈" : `${d.count}개 단어 · 약 10~15분`}</div>
      `;
      card.addEventListener("click", () => {
        unlockAudioPlayer();
        openDay(d.day);
      });
      grid.appendChild(card);
    });
  }

  function getNextUncompletedDay() {
    const completed = new Set(state.progress.completed_days || []);
    const next = state.curriculum.days.find((d) => !completed.has(d.day));
    return next ? next.day : state.curriculum.days[0].day;
  }

  async function openDay(dayNumber, startWordIndex = null) {
    const res = await fetch(`/api/day/${dayNumber}`);
    const dayData = await res.json();
    state.currentDay = dayData;
    if (dayData.type === "review") {
      openReviewView(dayData);
    } else {
      let initialIdx = 0;
      if (startWordIndex !== null) {
        initialIdx = startWordIndex;
      } else {
        const saved = getSavedSession();
        if (saved && saved.day === dayNumber && saved.word_index > 0) {
          const choice = await askResumeOrRestart(dayNumber, saved);
          if (choice === "dismiss") return;
          initialIdx = choice === "resume" ? saved.word_index : 0;
        }
      }
      openStudyView(dayData, initialIdx);
    }
  }

  // ---------------- Daily 10-Word Study View ----------------
  function buildWordSteps(word) {
    const steps = [];
    const isComp = word.type === "comparison" && word.comparison;
    const primaryWordText = isComp ? word.comparison.prefer_tts : word.word;
    const contrastText = isComp
      ? `Instead of ${word.comparison.avoid}, say ${word.comparison.prefer_tts}`
      : word.word;

    for (let r = 1; r <= 3; r++) {
      steps.push({
        kind: "word_listen",
        voiceType: "primary",
        label: isComp
          ? `권장 표현 기본 듣기 (${r} / 3 · 총 ${r}/5)`
          : `단어 기본 원어민 듣기 (${r} / 3 · 총 ${r}/5)`,
        detail: isComp
          ? `"${word.comparison.avoid}" 대신 "${word.comparison.prefer}" 표현을 강조해 들어보세요.`
          : "기본 원어민 발음을 집중해서 들어보세요.",
        text: r === 1 ? contrastText : primaryWordText,
        exprIndex: -1,
        emphasizePrefer: isComp,
      });
    }
    for (let r = 1; r <= 2; r++) {
      steps.push({
        kind: "word_listen",
        voiceType: "indian",
        label: isComp
          ? `권장 표현 인도식 듣기 (${r} / 2 · 총 ${r + 3}/5)`
          : `단어 인도식 발음 듣기 (${r} / 2 · 총 ${r + 3}/5)`,
        detail: "인도인 스타일 영어 발음을 듣고 귀를 익혀보세요.",
        text: primaryWordText,
        exprIndex: -1,
        emphasizePrefer: isComp,
      });
    }
    steps.push({
      kind: "word_shadow",
      label: isComp ? "권장 표현 따라하기 연습" : "단어 따라하기 연습",
      detail: "큰 소리로 따라 말해보세요. (마이크 녹음으로 비교 가능)",
      text: primaryWordText,
      exprIndex: -1,
      emphasizePrefer: isComp,
    });

    (word.expressions || []).forEach((expr, idx) => {
      for (let r = 1; r <= 2; r++) {
        steps.push({
          kind: "expr_listen",
          voiceType: "primary",
          label: `표현문 ${idx + 1} 기본 듣기 (${r} / 2 · 총 ${r}/3)`,
          detail: "기본 원어민 표현문의 억양과 리듬을 들어보세요.",
          text: expr.en,
          exprIndex: idx,
        });
      }
      steps.push({
        kind: "expr_listen",
        voiceType: "indian",
        label: `표현문 ${idx + 1} 인도식 듣기 (1 / 1 · 총 3/3)`,
        detail: "인도인 스타일 발음으로 표현문을 들어보세요.",
        text: expr.en,
        exprIndex: idx,
      });
      for (let r = 1; r <= 3; r++) {
        steps.push({
          kind: "expr_shadow",
          label: `표현문 ${idx + 1} 따라하기 (${r} / 3)`,
          detail: "카운트다운 동안 원어민처럼 따라 말해보세요.",
          text: expr.en,
          exprIndex: idx,
        });
      }
    });

    return steps;
  }

  function openStudyView(dayData, initialIdx = 0) {
    showView("study");
    state.wordIndex = initialIdx;
    loadWordIntoStudy(initialIdx);
    runStudyLoop();
  }

  function loadWordIntoStudy(index) {
    cancelAutoResume();
    const words = state.currentDay.words;
    state.wordIndex = Math.max(0, Math.min(index, words.length - 1));
    const word = words[state.wordIndex];
    state.steps = buildWordSteps(word);
    state.stepIndex = 0;
    clearRecording();
    saveLastSession(state.currentDay.day, state.wordIndex, word.word);
    prefetchWordAudio(word);
    if (state.wordIndex + 1 < words.length) {
      prefetchWordAudio(words[state.wordIndex + 1]);
    }

    $("study-day-title").textContent = state.currentDay.title;
    $("study-word-counter").textContent = `${state.wordIndex + 1} / ${words.length}`;
    $("study-progress-bar").max = words.length;
    $("study-progress-bar").value = state.wordIndex + 1;

    if (word.type === "comparison" && word.comparison) {
      $("word-main-row").hidden = true;
      $("study-word").textContent = "";
      $("study-phonetic").textContent = "";
      $("comparison-hero").hidden = false;
      $("comp-avoid-word").textContent = word.comparison.avoid;
      $("comp-prefer-word").textContent = word.comparison.prefer;
    } else {
      $("word-main-row").hidden = false;
      $("comparison-hero").hidden = true;
      $("comp-avoid-word").textContent = "";
      $("comp-prefer-word").textContent = "";
      $("study-word").textContent = word.word;
      $("study-phonetic").textContent = word.phonetic || "";
    }
    $("study-meaning").textContent = word.meaning_ko || "";

    const starBtn = $("btn-toggle-star");
    const isStarred = (state.progress.starred_ids || []).includes(word.id);
    starBtn.setAttribute("aria-pressed", String(isStarred));
    starBtn.textContent = isStarred ? "⭐ 중요 표시됨" : "☆ 중요 표시";

    renderExpressionsList(word);
    renderCurrentStepUI();
  }

  function renderExpressionsList(word) {
    const ul = $("expressions-list");
    ul.innerHTML = "";
    (word.expressions || []).forEach((expr, idx) => {
      const li = document.createElement("li");
      li.className = "expr-item";
      li.dataset.exprIdx = String(idx);
      li.innerHTML = `
        <div>
          <div class="expr-en">${escapeHtml(expr.en)}</div>
          <div class="expr-ko">${escapeHtml(expr.ko || "")}</div>
        </div>
        <button type="button" class="btn btn-ghost btn-sm" data-play-expr="${idx}" aria-label="표현문 듣기">🔊</button>
      `;
      li.querySelector("[data-play-expr]").addEventListener("click", () => {
        const token = ++state.runToken;
        state.isPlaying = false;
        updatePlayButton();
        playTts(expr.en, state.settings.speed, state, "runToken", token);
      });
      ul.appendChild(li);
    });
  }

  function renderCurrentStepUI() {
    const step = state.steps[state.stepIndex];
    const pill = $("phase-pill");
    const detail = $("phase-detail");
    if (!step) {
      pill.textContent = "단어 완료";
      pill.className = "phase-pill done";
      detail.textContent = "이 단어의 모든 듣기·따라하기를 마쳤습니다!";
      return;
    }

    pill.textContent = step.label;
    pill.className = "phase-pill" + (step.kind.includes("shadow") ? " shadowing" : "");
    detail.textContent = step.detail;

    document.querySelectorAll("#expressions-list .expr-item").forEach((el) => {
      el.classList.toggle("active-expr", Number(el.dataset.exprIdx) === step.exprIndex);
    });
    const preferCard = $("comp-prefer-card");
    if (preferCard) {
      preferCard.classList.toggle("emphasized", Boolean(step.emphasizePrefer));
    }
  }

  function updatePlayButton() {
    const label = state.isPlaying ? "⏸ 일시정지" : "▶ 자동 학습 시작";
    $("btn-play-pause").textContent = label;
    const bannerBtn = $("btn-phase-play");
    if (bannerBtn) bannerBtn.textContent = label;
  }

  async function runStudyLoop() {
    const token = ++state.runToken;
    state.isPlaying = true;
    updatePlayButton();

    while (state.isPlaying && state.runToken === token) {
      if (state.stepIndex >= state.steps.length) {
        // Move to next word or complete day
        if (state.wordIndex < state.currentDay.words.length - 1) {
          loadWordIntoStudy(state.wordIndex + 1);
          // Continue automatically on next word
          state.isPlaying = true;
          updatePlayButton();
        } else {
          await markDayCompleted(state.currentDay.day);
          state.isPlaying = false;
          updatePlayButton();
          $("phase-pill").textContent = "🎉 오늘 학습 완료!";
          $("phase-pill").className = "phase-pill done";
          $("phase-detail").textContent = `${state.currentDay.title} 10개 단어 학습을 모두 마쳤습니다.`;
          break;
        }
      }

      renderCurrentStepUI();
      const step = state.steps[state.stepIndex];

      if (step.kind === "word_listen" || step.kind === "expr_listen") {
        const voiceOverride = step.voiceType === "indian" ? state.settings.indianVoice : null;
        const ok = await playTts(step.text, state.settings.speed, state, "runToken", token, voiceOverride);
        if (!ok) {
          if (state.runToken === token) {
            state.isPlaying = false;
            updatePlayButton();
            if (state.lastAudioError === "autoplay") {
              $("phase-detail").textContent = "브라우저 자동재생 제한으로 대기 중입니다. '▶ 자동 학습 시작'을 눌러주세요.";
            } else {
              $("phase-detail").textContent = "음성 재생에 일시적 오류가 발생했습니다. '▶ 자동 학습 시작'을 다시 눌러주세요.";
            }
          }
          break;
        }
        const gapMs = step.kind === "expr_listen" ? 220 : 450;
        const paused = await sleep(gapMs, state, "runToken", token);
        if (!paused) break;
      } else if (step.kind === "word_shadow" || step.kind === "expr_shadow") {
        const ok = await runCountdown(state.settings.pauseSeconds, state, "runToken", token);
        if (!ok) break;
      }

      if (state.runToken !== token) break;
      state.stepIndex++;
    }
  }

  function togglePlayPause() {
    unlockAudioPlayer();
    cancelAutoResume();
    if (state.isPlaying) {
      state.runToken++;
      state.isPlaying = false;
      stopCurrentAudio();
      $("countdown-badge").hidden = true;
      updatePlayButton();
      $("phase-detail").textContent = "일시정지됨. '▶ 자동 학습 시작'을 누르면 이어서 재생됩니다.";
    } else {
      runStudyLoop();
    }
  }

  // ---------------- Voice Recording (MediaRecorder) ----------------
  function clearRecording() {
    if (state.recordedUrl) {
      URL.revokeObjectURL(state.recordedUrl);
      state.recordedUrl = null;
    }
    $("btn-play-mine").disabled = true;
    $("btn-compare-native").disabled = true;
    $("recorder-status").textContent = "따라하기 녹음으로 내 발음을 원어민과 비교해 보세요.";
  }

  async function toggleRecording() {
    cancelAutoResume();
    const btn = $("btn-record");
    if (state.isRecording && state.mediaRecorder) {
      state.mediaRecorder.stop();
      return;
    }

    // Pause auto loop while recording
    if (state.isPlaying) {
      togglePlayPause();
      $("phase-detail").textContent = "녹음 중이라 자동 학습을 일시정지했습니다. 녹음 후 '▶ 자동 학습 시작'을 눌러 재개하세요.";
    }

    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      $("recorder-status").textContent = "이 브라우저는 마이크 녹음을 지원하지 않습니다.";
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      state.recordedChunks = [];
      const mr = new MediaRecorder(stream);
      state.mediaRecorder = mr;
      state.isRecording = true;
      btn.classList.add("recording");
      btn.textContent = "⏹ 녹음 중지";
      $("recorder-status").textContent = "녹음 중입니다... 말씀하신 뒤 중지를 눌러주세요.";

      mr.ondataavailable = (e) => {
        if (e.data.size > 0) state.recordedChunks.push(e.data);
      };

      mr.onstop = () => {
        stream.getTracks().forEach((t) => t.stop());
        state.isRecording = false;
        btn.classList.remove("recording");
        btn.textContent = "🎙️ 다시 녹음";
        const blob = new Blob(state.recordedChunks, { type: mr.mimeType || "audio/webm" });
        if (state.recordedUrl) URL.revokeObjectURL(state.recordedUrl);
        state.recordedUrl = URL.createObjectURL(blob);
        $("btn-play-mine").disabled = false;
        $("btn-compare-native").disabled = false;
        scheduleAutoResume("녹음 완료!");
      };

      mr.start();
    } catch (err) {
      $("recorder-status").textContent = "마이크 권한이 필요합니다. 브라우저 설정에서 허용해 주세요.";
    }
  }

  function playMyRecording() {
    if (!state.recordedUrl) return Promise.resolve();
    return new Promise((resolve) => {
      stopCurrentAudio();
      const audio = new Audio(state.recordedUrl);
      state.currentAudio = audio;
      audio.addEventListener("ended", () => resolve(), { once: true });
      audio.addEventListener("error", () => resolve(), { once: true });
      audio.play().catch(() => resolve());
    });
  }

  async function handlePlayMineClick() {
    cancelAutoResume();
    if (state.isPlaying) togglePlayPause();
    $("recorder-status").textContent = "내 녹음 재생 중...";
    await playMyRecording();
    scheduleAutoResume("내 녹음 듣기 완료!");
  }

  async function compareWithNative() {
    cancelAutoResume();
    const step = state.steps[state.stepIndex] || { text: state.currentDay.words[state.wordIndex].word };
    const token = ++state.runToken;
    state.isPlaying = false;
    updatePlayButton();
    $("recorder-status").textContent = "1) 원어민 발음 재생 중...";
    const ok = await playTts(step.text, state.settings.speed, state, "runToken", token);
    if (!ok) return;
    await sleep(300, state, "runToken", token);
    $("recorder-status").textContent = "2) 내 녹음 발음 재생 중...";
    await playMyRecording();
    scheduleAutoResume("비교 듣기 완료!");
  }

  // ---------------- Progress API ----------------
  async function markDayCompleted(day) {
    const completed = new Set(state.progress.completed_days || []);
    completed.add(day);
    state.progress.completed_days = Array.from(completed).sort((a, b) => a - b);
    saveLocalProgress(state.progress);
    renderHome();
    fetch("/api/progress", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ day, completed: true }),
    }).catch(() => {});
  }

  async function toggleStarCurrentWord() {
    const word = state.currentDay.words[state.wordIndex];
    const starred = new Set(state.progress.starred_ids || []);
    if (starred.has(word.id)) starred.delete(word.id);
    else starred.add(word.id);
    state.progress.starred_ids = Array.from(starred).sort((a, b) => a - b);
    saveLocalProgress(state.progress);

    const isStarred = starred.has(word.id);
    const btn = $("btn-toggle-star");
    btn.setAttribute("aria-pressed", String(isStarred));
    btn.textContent = isStarred ? "⭐ 중요 표시됨" : "☆ 중요 표시";

    fetch("/api/progress", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ toggle_star_id: word.id }),
    }).catch(() => {});
  }

  // ---------------- Review View (Day 11, 22, 33...) ----------------
  function openReviewView(dayData) {
    showView("review");
    $("review-day-title").textContent = dayData.title;
    $("review-pool-badge").textContent = `${dayData.words.length}단어`;
    switchReviewTab("quick");
    renderQuickListen(dayData.words);
    initQuiz(dayData.quiz || []);
  }

  function switchReviewTab(tab) {
    const isQuick = tab === "quick";
    $("tab-quick-listen").classList.toggle("active", isQuick);
    $("tab-quick-listen").setAttribute("aria-selected", String(isQuick));
    $("tab-priority-quiz").classList.toggle("active", !isQuick);
    $("tab-priority-quiz").setAttribute("aria-selected", String(!isQuick));
    $("panel-quick-listen").hidden = !isQuick;
    $("panel-priority-quiz").hidden = isQuick;
    if (!isQuick) {
      state.quickToken++;
      state.quickPlaying = false;
      stopCurrentAudio();
      updateQuickPlayButton();
    }
  }

  function renderQuickListen(words) {
    state.quickIndex = 0;
    $("quick-counter").textContent = `0 / ${words.length}`;
    const list = $("quick-word-list");
    list.innerHTML = "";
    words.forEach((w, idx) => {
      const chip = document.createElement("button");
      chip.type = "button";
      chip.className = "quick-chip";
      chip.dataset.qidx = String(idx);
      const firstLine = (w.meaning_ko || "").splitlines ? w.meaning_ko : (w.meaning_ko || "").split("\n")[0];
      chip.innerHTML = `<strong>${idx + 1}. ${escapeHtml(w.word)}</strong><br><span style="color:var(--text-muted)">${escapeHtml(firstLine.slice(0, 28))}</span>`;
      chip.addEventListener("click", () => {
        state.quickIndex = idx;
        if (!state.quickPlaying) {
          runQuickListenLoop();
        } else {
          state.quickToken++;
          runQuickListenLoop();
        }
      });
      list.appendChild(chip);
    });
  }

  function updateQuickPlayButton() {
    $("btn-quick-play").textContent = state.quickPlaying ? "⏸ 일시정지" : "▶ 빠르게 듣기 시작";
  }

  function handleQuickPlayFail(token) {
    if (state.quickToken !== token) return;
    state.quickPlaying = false;
    updateQuickPlayButton();
    if (state.lastAudioError === "autoplay") {
      $("quick-current-meaning").textContent = "브라우저 자동재생 제한으로 대기 중입니다. '▶ 빠르게 듣기 시작'을 눌러주세요.";
    } else if (state.lastAudioError === "error") {
      $("quick-current-meaning").textContent = "음성 재생에 일시적 오류가 발생했습니다. 다시 시작해 주세요.";
    }
  }

  async function runQuickListenLoop() {
    const words = state.currentDay.words;
    const token = ++state.quickToken;
    state.quickPlaying = true;
    updateQuickPlayButton();

    while (state.quickPlaying && state.quickToken === token && state.quickIndex < words.length) {
      const w = words[state.quickIndex];
      const speed = parseFloat($("quick-speed").value || "1.2");
      const mode = $("quick-mode").value;

      $("quick-counter").textContent = `${state.quickIndex + 1} / ${words.length}`;
      $("quick-current-word").textContent = w.word;
      $("quick-current-meaning").textContent = (w.meaning_ko || "").split("\n")[0];

      document.querySelectorAll("#quick-word-list .quick-chip").forEach((el) => {
        const active = Number(el.dataset.qidx) === state.quickIndex;
        el.classList.toggle("active", active);
        if (active) el.scrollIntoView({ block: "nearest", behavior: "smooth" });
      });

      const ok1 = await playTts(w.word, speed, state, "quickToken", token);
      if (!ok1) {
        handleQuickPlayFail(token);
        break;
      }

      if (mode === "word-expr" && w.expressions && w.expressions.length > 0) {
        const paused = await sleep(250, state, "quickToken", token);
        if (!paused) break;
        const ok2 = await playTts(w.expressions[0].en, speed, state, "quickToken", token);
        if (!ok2) {
          handleQuickPlayFail(token);
          break;
        }
      }

      const gap = await sleep(400, state, "quickToken", token);
      if (!gap) break;
      state.quickIndex++;
    }

    if (state.quickIndex >= words.length) {
      state.quickPlaying = false;
      updateQuickPlayButton();
      $("quick-current-word").textContent = "🎉 100개 빠른 듣기 완료!";
    }
  }

  // ---------------- Priority 20 Quiz ----------------
  function initQuiz(quizItems) {
    state.quizItems = quizItems;
    state.quizIndex = 0;
    state.quizScore = 0;
    state.quizResults = {};
    $("quiz-stage").hidden = false;
    $("quiz-result").hidden = true;
    renderQuizQuestion();
  }

  function renderQuizQuestion() {
    const items = state.quizItems;
    if (state.quizIndex >= items.length) {
      finishQuiz();
      return;
    }
    const q = items[state.quizIndex];
    $("quiz-progress-text").textContent = `문제 ${state.quizIndex + 1} / ${items.length}`;
    $("quiz-priority-reason").textContent = q.priority_reason;
    $("quiz-score-text").textContent = `점수: ${state.quizScore}`;
    $("quiz-progress-bar").max = items.length;
    $("quiz-progress-bar").value = state.quizIndex + 1;
    $("quiz-word").textContent = q.word;
    $("quiz-phonetic").textContent = q.phonetic || "";
    $("quiz-feedback").hidden = true;

    const optsBox = $("quiz-options");
    optsBox.innerHTML = "";
    q.options.forEach((optText) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "quiz-opt";
      btn.textContent = optText;
      btn.addEventListener("click", () => handleQuizAnswer(btn, optText, q));
      optsBox.appendChild(btn);
    });

    const token = ++state.runToken;
    playTts(q.word, state.settings.speed, state, "runToken", token);
  }

  function handleQuizAnswer(clickedBtn, chosen, q) {
    const isCorrect = chosen === q.correct_meaning;
    state.quizResults[String(q.id)] = isCorrect;
    if (isCorrect) state.quizScore++;

    document.querySelectorAll("#quiz-options .quiz-opt").forEach((b) => {
      b.disabled = true;
      if (b.textContent === q.correct_meaning) b.classList.add("correct");
      else if (b === clickedBtn && !isCorrect) b.classList.add("wrong");
    });

    $("quiz-score-text").textContent = `점수: ${state.quizScore}`;
    $("quiz-feedback-text").textContent = isCorrect
      ? `정답입니다! (${q.correct_meaning})`
      : `오답입니다. 정답: ${q.correct_meaning}`;
    $("quiz-feedback").hidden = false;
  }

  async function finishQuiz() {
    $("quiz-stage").hidden = true;
    $("quiz-result").hidden = false;
    $("quiz-final-score").textContent = `${state.quizScore} / ${state.quizItems.length}점`;

    try {
      const res = await fetch("/api/progress", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ quiz_result: state.quizResults }),
      });
      const serverProg = await res.json();
      state.progress = mergeProgress(serverProg, state.progress);
      saveLocalProgress(state.progress);
    } catch {
      saveLocalProgress(state.progress);
    }
  }

  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  // ---------------- Header Search ----------------
  function renderSearchResults(query) {
    const box = $("search-results");
    const q = query.trim().toLowerCase();
    if (!q || !state.curriculum || !state.curriculum.search_index) {
      box.hidden = true;
      box.innerHTML = "";
      return;
    }

    const index = state.curriculum.search_index;
    const prefixMatches = [];
    const otherMatches = [];

    for (const item of index) {
      const wLower = item.word.toLowerCase();
      const mLower = (item.meaning || "").toLowerCase();
      const exprs = item.expressions || [];
      const matchedExpr = exprs.find((ex) => ex.toLowerCase().includes(q));

      if (wLower.startsWith(q)) {
        prefixMatches.push({ item, matchedExpr });
      } else if (wLower.includes(q) || mLower.includes(q) || matchedExpr) {
        otherMatches.push({ item, matchedExpr });
      }
      if (prefixMatches.length + otherMatches.length >= 30) break;
    }

    const results = [...prefixMatches, ...otherMatches].slice(0, 15);
    box.innerHTML = "";

    if (results.length === 0) {
      box.innerHTML = `<div class="search-empty">일치하는 단어 또는 표현이 없습니다.</div>`;
      box.hidden = false;
      return;
    }

    results.forEach(({ item, matchedExpr }) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "search-result-item";
      btn.setAttribute("role", "option");
      const firstMeaning = (item.meaning || "").split("\n")[0];
      const subText = matchedExpr ? `${firstMeaning} · ${matchedExpr}` : firstMeaning;
      btn.innerHTML = `
        <div class="search-result-top">
          <span>${escapeHtml(item.word)}</span>
          <span class="search-result-day">Day ${item.day} · ${item.word_index + 1}번</span>
        </div>
        <div class="search-result-sub">${escapeHtml(subText)}</div>
      `;
      btn.addEventListener("click", () => {
        box.hidden = true;
        openDay(item.day, item.word_index);
      });
      box.appendChild(btn);
    });

    box.hidden = false;
  }

  const searchInput = $("vocab-search-input");
  const searchResultsBox = $("search-results");
  if (searchInput) {
    searchInput.addEventListener("input", (e) => renderSearchResults(e.target.value));
    searchInput.addEventListener("focus", (e) => {
      if (e.target.value.trim()) renderSearchResults(e.target.value);
    });
    searchInput.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        searchResultsBox.hidden = true;
        searchInput.blur();
      }
    });
    document.addEventListener("click", (e) => {
      if (!$("header-search-wrap").contains(e.target)) {
        searchResultsBox.hidden = true;
      }
    });
  }

  // ---------------- Event Wiring ----------------
  $("brand-home").addEventListener("click", () => showView("home"));
  $("btn-study-back").addEventListener("click", goToPreviousView);
  $("btn-review-back").addEventListener("click", goToPreviousView);

  $("btn-continue-next").addEventListener("click", () => {
    unlockAudioPlayer();
    openDay(getNextUncompletedDay());
  });

  $("btn-jump-comp").addEventListener("click", () => {
    unlockAudioPlayer();
    const compDay = (state.curriculum?.days || []).find((d) => d.title && d.title.includes("비교 표현"));
    if (compDay) openDay(compDay.day);
  });

  document.querySelectorAll(".bento-tab").forEach((tab) => {
    tab.addEventListener("click", () => {
      state.homeFilter = tab.dataset.filter || "active";
      document.querySelectorAll(".bento-tab").forEach((t) => {
        const active = t === tab;
        t.classList.toggle("active", active);
        t.setAttribute("aria-selected", String(active));
      });
      renderHome();
    });
  });

  function getPhaseKey(step) {
    return step ? `${step.kind}:${step.exprIndex}` : "";
  }

  function findCurrentPhaseStartIndex() {
    if (!state.steps.length) return 0;
    const idx = Math.min(state.stepIndex, state.steps.length - 1);
    const key = getPhaseKey(state.steps[idx]);
    let start = idx;
    while (start > 0 && getPhaseKey(state.steps[start - 1]) === key) {
      start--;
    }
    return start;
  }

  function findNextPhaseStartIndex() {
    if (!state.steps.length) return 0;
    const idx = Math.min(state.stepIndex, state.steps.length - 1);
    const key = getPhaseKey(state.steps[idx]);
    let next = idx + 1;
    while (next < state.steps.length && getPhaseKey(state.steps[next]) === key) {
      next++;
    }
    return next;
  }

  $("btn-play-pause").addEventListener("click", togglePlayPause);
  if ($("btn-phase-play")) {
    $("btn-phase-play").addEventListener("click", togglePlayPause);
  }

  $("btn-replay-step").addEventListener("click", () => {
    unlockAudioPlayer();
    cancelAutoResume();
    state.runToken++;
    stopCurrentAudio();
    $("countdown-badge").hidden = true;
    state.stepIndex = findCurrentPhaseStartIndex();
    renderCurrentStepUI();
    runStudyLoop();
  });

  $("btn-next-step").addEventListener("click", () => {
    unlockAudioPlayer();
    cancelAutoResume();
    state.runToken++;
    stopCurrentAudio();
    $("countdown-badge").hidden = true;
    const nextIdx = findNextPhaseStartIndex();
    if (nextIdx < state.steps.length) {
      state.stepIndex = nextIdx;
      renderCurrentStepUI();
      runStudyLoop();
    } else if (state.wordIndex < state.currentDay.words.length - 1) {
      loadWordIntoStudy(state.wordIndex + 1);
      runStudyLoop();
    } else {
      markDayCompleted(state.currentDay.day);
      showView("home");
    }
  });

  $("btn-prev-word").addEventListener("click", () => {
    unlockAudioPlayer();
    stopAllPlayback();
    if (state.wordIndex > 0) {
      loadWordIntoStudy(state.wordIndex - 1);
    } else {
      loadWordIntoStudy(0);
    }
    runStudyLoop();
  });

  $("btn-next-word").addEventListener("click", () => {
    unlockAudioPlayer();
    stopAllPlayback();
    if (state.wordIndex < state.currentDay.words.length - 1) {
      loadWordIntoStudy(state.wordIndex + 1);
      runStudyLoop();
    } else {
      markDayCompleted(state.currentDay.day);
      showView("home");
    }
  });

  $("btn-toggle-blind").addEventListener("click", (e) => {
    state.blindMode = !state.blindMode;
    e.currentTarget.setAttribute("aria-pressed", String(state.blindMode));
    document.querySelector(".study-card").classList.toggle("blind-active", state.blindMode);
  });

  $("btn-toggle-star").addEventListener("click", toggleStarCurrentWord);
  $("btn-record").addEventListener("click", toggleRecording);
  $("btn-play-mine").addEventListener("click", handlePlayMineClick);
  $("btn-compare-native").addEventListener("click", compareWithNative);

  // Review events
  $("tab-quick-listen").addEventListener("click", () => switchReviewTab("quick"));
  $("tab-priority-quiz").addEventListener("click", () => switchReviewTab("quiz"));
  $("btn-quick-play").addEventListener("click", () => {
    if (state.quickPlaying) {
      state.quickToken++;
      state.quickPlaying = false;
      stopCurrentAudio();
      updateQuickPlayButton();
    } else {
      if (state.quickIndex >= state.currentDay.words.length) state.quickIndex = 0;
      runQuickListenLoop();
    }
  });

  $("btn-quiz-audio").addEventListener("click", () => {
    const q = state.quizItems[state.quizIndex];
    if (q) {
      const token = ++state.runToken;
      playTts(q.word, state.settings.speed, state, "runToken", token);
    }
  });

  $("btn-quiz-next").addEventListener("click", () => {
    state.quizIndex++;
    renderQuizQuestion();
  });

  $("btn-quiz-restart").addEventListener("click", () => {
    initQuiz(state.quizItems);
  });

  $("btn-complete-review").addEventListener("click", async () => {
    await markDayCompleted(state.currentDay.day);
    showView("home");
  });

  // Settings dialog
  const dialog = $("settings-dialog");
  $("btn-open-settings").addEventListener("click", () => dialog.showModal());
  dialog.addEventListener("close", () => {
    if (dialog.returnValue === "save") {
      state.settings.voice = $("setting-voice").value;
      state.settings.indianVoice = $("setting-indian-voice").value;
      state.settings.speed = parseFloat($("setting-speed").value);
      state.settings.pauseSeconds = parseInt($("setting-pause").value, 10);
      localStorage.setItem("voca_voice", state.settings.voice);
      localStorage.setItem("voca_indian_voice", state.settings.indianVoice);
      localStorage.setItem("voca_speed", String(state.settings.speed));
      localStorage.setItem("voca_pause", String(state.settings.pauseSeconds));
    }
  });

  // PWA Service Worker & Install Prompt
  if ("serviceWorker" in navigator) {
    navigator.serviceWorker
      .register("/sw.js")
      .then((reg) => {
        reg.update().catch(() => {});
      })
      .catch(() => {});
  }
  let deferredInstallPrompt = null;
  const installBtn = $("btn-install-app");
  window.addEventListener("beforeinstallprompt", (e) => {
    e.preventDefault();
    deferredInstallPrompt = e;
    if (installBtn) installBtn.hidden = false;
  });
  if (installBtn) {
    installBtn.addEventListener("click", async () => {
      if (!deferredInstallPrompt) return;
      deferredInstallPrompt.prompt();
      await deferredInstallPrompt.userChoice;
      deferredInstallPrompt = null;
      installBtn.hidden = true;
    });
  }

  // Init
  loadCurriculum();
})();
