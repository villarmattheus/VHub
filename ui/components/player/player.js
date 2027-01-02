(() => {
  'use strict';

  const PROVIDER_NAMES = {
    default: 'Abrir Spotify',
    spotify: 'Spotify',
    youtube: 'YouTube Music',
    deezer: 'Deezer',
    amazon: 'Amazon Music',
    apple: 'Apple Music',
  };

  const state = {
    connected: false,
    provider: 'default',
    isPlaying: false,
    elapsed: 0,
    duration: 0,
    volume: 75,
    muted: false,
    shuffleMode: 'off',
    repeatMode: 'off',
    isLiked: false,
    draggingProgress: false,
    draggingVolume: false,
    lastVolSendAt: 0,
    lastControlAt: 0,
    optimisticUntil: 0,
    expectedAction: null,
    pollTimer: null,
  };

  const byId = (id) => document.getElementById(id);

  // Funciona em HTMLElement e SVGElement (em SVG, el.hidden não altera o atributo HTML)
  function setHidden(el, shouldHide) {
    if (!el) return;
    if (shouldHide) {
      el.setAttribute('hidden', '');
    } else {
      el.removeAttribute('hidden');
    }
  }

  const fmt = (sec) => {
    const s = Math.max(0, Math.floor(Number(sec) || 0));
    const m = Math.floor(s / 60);
    const minStr = state.provider === 'deezer' ? String(m).padStart(2, '0') : String(m);
    return `${minStr}:${String(s % 60).padStart(2, '0')}`;
  };

  function setRangeFill(el, value, max) {
    if (!el) return;
    const m = Number(max) > 0 ? Number(max) : 100;
    const pct = Math.max(0, Math.min(100, (Number(value) / m) * 100));
    el.style.setProperty('--val', `${pct.toFixed(2)}%`);
  }

  function updateVolumeIcon() {
    const v = state.muted ? 0 : state.volume;
    setHidden(byId('icon-vol-mute'), v > 0);
    setHidden(byId('icon-vol-low'), !(v > 0 && v < 60));
    setHidden(byId('icon-vol-high'), v < 60);
    const muteBtn = byId('btn-pl-mute');
    if (muteBtn) muteBtn.dataset.muted = v === 0 ? 'true' : 'false';
  }

  async function openProvider(providerId) {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.open_music_provider !== 'function') return;
    await api.open_music_provider(providerId);
    pollMusicState();
  }

  async function openSpotify() {
    await openProvider('spotify');
  }

  function applyControlIcons() {
    setHidden(byId('icon-pl-play'), state.isPlaying);
    setHidden(byId('icon-pl-pause'), !state.isPlaying);
    setHidden(byId('icon-pl-dz-play'), state.isPlaying);
    setHidden(byId('icon-pl-dz-pause'), !state.isPlaying);

    const shuffleBtn = byId('btn-pl-shuffle');
    if (shuffleBtn) {
      shuffleBtn.dataset.shuffle = state.shuffleMode;
    }
    setHidden(byId('icon-pl-shuffle-normal'), state.shuffleMode === 'smart');
    setHidden(byId('icon-pl-shuffle-smart'), state.shuffleMode !== 'smart');

    const repeatBtn = byId('btn-pl-repeat');
    if (repeatBtn) {
      repeatBtn.dataset.repeat = state.repeatMode;
    }
    setHidden(byId('icon-pl-repeat-all'), state.repeatMode === 'track');
    setHidden(byId('icon-pl-repeat-one'), state.repeatMode !== 'track');

    const likeBtn = byId('btn-pl-like');
    if (likeBtn) {
      likeBtn.dataset.liked = state.isLiked ? 'true' : 'false';
    }
    setHidden(byId('icon-pl-like-add'), state.isLiked);
    setHidden(byId('icon-pl-like-check'), !state.isLiked);

    updateVolumeIcon();
  }

  function applyOptimistic(action, value = null) {
    if (!state.connected) return;
    if (action === 'play_pause') {
      state.isPlaying = !state.isPlaying;
    } else if (action === 'shuffle') {
      // No Spotify: off→normal e smart→off são imediatos; normal→(smart ou off) aguarda confirmação real sem piscar errado.
      if (state.provider === 'spotify') {
        if (state.shuffleMode === 'off') {
          state.shuffleMode = 'normal';
        } else if (state.shuffleMode === 'smart') {
          state.shuffleMode = 'off';
        } else {
          return;
        }
      } else {
        const order = (state.provider === 'youtube' || state.provider === 'deezer' || state.provider === 'apple') ? ['off', 'normal'] : ['off', 'normal', 'smart'];
        const idx = order.indexOf(state.shuffleMode);
        state.shuffleMode = order[(idx + 1) % order.length];
      }
    } else if (action === 'repeat') {
      const order = ['off', 'context', 'track'];
      const idx = order.indexOf(state.repeatMode);
      state.repeatMode = order[(idx + 1) % order.length];
    } else if (action === 'like') {
      state.isLiked = !state.isLiked;
    } else if (action === 'mute') {
      state.muted = !state.muted;
      const vol = byId('pl-volume');
      const displayVol = state.muted ? 0 : state.volume;
      if (vol) {
        vol.value = String(displayVol);
        setRangeFill(vol, displayVol, 100);
      }
    } else if (action === 'volume' && value !== null) {
      const v = Math.max(0, Math.min(100, Math.round(Number(value) || 0)));
      state.volume = v;
      state.muted = v === 0;
      const vol = byId('pl-volume');
      if (vol) {
        vol.value = String(v);
        setRangeFill(vol, v, 100);
      }
    } else {
      return;
    }
    state.lastControlAt = Date.now();
    state.optimisticUntil = state.lastControlAt + 850;
    state.expectedAction = action;
    applyControlIcons();
  }

  async function sendControl(action, value = null) {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.music_control !== 'function') return;
    applyOptimistic(action, value);
    try {
      const res = await api.music_control(action, value);
      if (!res || !res.ok) {
        // Se o comando real falhou no player original, cancela o estado otimista e volta para a verdade real
        state.optimisticUntil = 0;
        state.expectedAction = null;
        pollMusicState();
        return;
      }
    } catch (_) {
      state.optimisticUntil = 0;
      state.expectedAction = null;
    }
    window.setTimeout(pollMusicState, 180);
  }

  function renderState(data) {
    const dock = byId('media-dock');
    const titleEl = byId('pl-track-title');
    const artistEl = byId('pl-track-artist');
    const badgeBtn = byId('pl-provider-btn');
    const iconPlay = byId('icon-pl-play');
    const iconPause = byId('icon-pl-pause');
    const prog = byId('pl-progress');
    const elTime = byId('pl-time-elapsed');
    const totTime = byId('pl-time-total');
    const vol = byId('pl-volume');
    const shuffleBtn = byId('btn-pl-shuffle');
    const shufNormal = byId('icon-pl-shuffle-normal');
    const shufSmart = byId('icon-pl-shuffle-smart');
    const repeatBtn = byId('btn-pl-repeat');
    const repNormal = byId('icon-pl-repeat-all');
    const repOne = byId('icon-pl-repeat-one');
    const likeBtn = byId('btn-pl-like');
    const iconLikeAdd = byId('icon-pl-like-add');
    const iconLikeCheck = byId('icon-pl-like-check');
    const coverImg = byId('pl-cover-img');

    const provider = data.connected ? (data.provider || 'default') : 'default';
    state.connected = Boolean(data.connected);
    state.provider = provider;
    state.elapsed = Number(data.elapsed) || 0;
    state.duration = Number(data.duration) || 0;

    // Durante janela curta após clique no mini player, mantém o ícone otimista sem piscar
    // e confirma cedo assim que o player real já refletir o estado esperado.
    const inOptimistic = Date.now() < state.optimisticUntil;
    if (inOptimistic && state.expectedAction) {
      const confirmed =
        (state.expectedAction === 'play_pause' && Boolean(data.is_playing) === state.isPlaying) ||
        (state.expectedAction === 'mute' && Boolean(data.is_muted) === state.muted) ||
        (state.expectedAction === 'shuffle' && (data.shuffle_mode || 'off') === state.shuffleMode) ||
        (state.expectedAction === 'repeat' && (data.repeat_mode || 'off') === state.repeatMode) ||
        (state.expectedAction === 'like' && Boolean(data.is_liked) === state.isLiked);
      if (confirmed) {
        state.optimisticUntil = 0;
        state.expectedAction = null;
      }
    }
    if (Date.now() >= state.optimisticUntil) {
      state.isPlaying = Boolean(data.is_playing);
      state.shuffleMode = data.shuffle_mode || 'off';
      state.repeatMode = data.repeat_mode || 'off';
      state.isLiked = Boolean(data.is_liked);
      state.muted = Boolean(data.is_muted);
      state.expectedAction = null;
    }

    if (dock) dock.dataset.provider = provider;
    if (titleEl) titleEl.textContent = data.title || 'Nenhuma faixa ativa';
    if (artistEl) artistEl.textContent = data.artist || 'Clique em "Abrir Spotify" para começar';

    if (badgeBtn) {
      badgeBtn.textContent = state.connected
        ? (PROVIDER_NAMES[provider] || provider)
        : PROVIDER_NAMES.default;
      badgeBtn.title = state.connected
        ? 'Clique para trazer a janela do Spotify para frente'
        : 'Clique para abrir o Spotify Web Player';
    }

    const hasCover = Boolean(data.cover_data && data.cover_data.startsWith('data:image/'));
    if (coverImg) {
      if (hasCover) {
        if (coverImg.getAttribute('src') !== data.cover_data) {
          coverImg.setAttribute('src', data.cover_data);
        }
        setHidden(coverImg, false);
      } else {
        setHidden(coverImg, true);
      }
    }

    document.querySelectorAll('#pl-cover-badge [data-logo]').forEach((svg) => {
      setHidden(svg, hasCover || svg.dataset.logo !== provider);
    });

    if (likeBtn) {
      setHidden(likeBtn, !(state.connected && (provider === 'spotify' || provider === 'deezer')));
      likeBtn.dataset.liked = state.isLiked ? 'true' : 'false';
      likeBtn.title = state.isLiked ? 'Remover das Músicas Curtidas' : 'Adicionar às Músicas Curtidas';
    }
    setHidden(iconLikeAdd, state.isLiked);
    setHidden(iconLikeCheck, !state.isLiked);

    // Pill 👍 | 👎 exclusiva do YouTube Music
    const ytPill = byId('pl-yt-pill');
    const ytLikeBtn = byId('btn-pl-yt-like');
    const ytDislikeBtn = byId('btn-pl-yt-dislike');
    const ytLikeCount = byId('pl-yt-like-count');
    if (ytPill) {
      setHidden(ytPill, !(state.connected && provider === 'youtube'));
    }
    if (ytLikeBtn) {
      ytLikeBtn.dataset.active = state.isLiked ? 'true' : 'false';
    }
    if (ytDislikeBtn) {
      ytDislikeBtn.dataset.active = Boolean(data.is_disliked) ? 'true' : 'false';
    }
    if (ytLikeCount) {
      ytLikeCount.textContent = String(data.like_count || '');
    }
    const ytExpandBtn = byId('btn-pl-yt-expand');
    if (ytExpandBtn) {
      setHidden(ytExpandBtn, !(state.connected && provider === 'youtube'));
    }
    if (dock && provider !== 'youtube') {
      dock.dataset.ytExpanded = 'false';
      if (ytExpandBtn) ytExpandBtn.setAttribute('aria-expanded', 'false');
    }

    const prevBtn = byId('btn-pl-prev');
    const nextBtn = byId('btn-pl-next');
    if (prevBtn) {
      const canPrev = data.can_prev !== false;
      prevBtn.dataset.disabled = canPrev ? 'false' : 'true';
      prevBtn.disabled = !canPrev;
    }
    if (nextBtn) {
      const canNext = data.can_next !== false;
      nextBtn.dataset.disabled = canNext ? 'false' : 'true';
      nextBtn.disabled = !canNext;
    }

    const navDockBtn = byId('btn-nav-music-toggle');
    const miniHandle = byId('vh-dock-handle-mini');
    const amzTimeLeft = byId('vh-amz-time-left');
    const amzTimeRight = byId('vh-amz-time-right');
    const isDocked = state.connected && (provider === 'spotify' || provider === 'youtube' || provider === 'deezer' || provider === 'amazon' || provider === 'apple');
    const isExp = navDockBtn && navDockBtn.dataset.expanded === 'true';
    if (navDockBtn) {
      setHidden(navDockBtn, !isDocked);
    }
    if (miniHandle) {
      setHidden(miniHandle, !(isDocked && !isExp));
    }
    const showAmzTime = Boolean(isDocked && provider === 'amazon' && !isExp && state.duration > 0);
    if (amzTimeLeft) {
      amzTimeLeft.textContent = fmt(state.elapsed);
      setHidden(amzTimeLeft, !showAmzTime);
    }
    if (amzTimeRight) {
      const rem = Math.max(0, state.duration - state.elapsed);
      amzTimeRight.textContent = `-${fmt(rem)}`;
      setHidden(amzTimeRight, !showAmzTime);
    }

    setHidden(iconPlay, state.isPlaying);
    setHidden(iconPause, !state.isPlaying);
    setHidden(byId('icon-pl-dz-play'), state.isPlaying);
    setHidden(byId('icon-pl-dz-pause'), !state.isPlaying);

    if (shuffleBtn) {
      shuffleBtn.dataset.shuffle = state.shuffleMode;
      shuffleBtn.title = state.shuffleMode === 'smart'
        ? 'Ordem aleatória inteligente (Smart Shuffle)'
        : (state.shuffleMode === 'normal' ? 'Ordem aleatória ativa' : 'Ativar ordem aleatória');
    }
    setHidden(shufNormal, state.shuffleMode === 'smart');
    setHidden(shufSmart, state.shuffleMode !== 'smart');

    if (repeatBtn) {
      repeatBtn.dataset.repeat = state.repeatMode;
      repeatBtn.title = state.repeatMode === 'track'
        ? 'Repetindo uma faixa'
        : (state.repeatMode === 'context' ? 'Repetindo tudo' : 'Ativar repetição');
    }
    setHidden(repNormal, state.repeatMode === 'track');
    setHidden(repOne, state.repeatMode !== 'track');

    if (!state.draggingProgress) {
      const maxDur = state.duration > 0 ? state.duration : 100;
      const curPos = state.duration > 0 ? Math.min(state.elapsed, maxDur) : 0;
      if (prog) {
        prog.max = String(maxDur);
        prog.value = String(curPos);
        setRangeFill(prog, curPos, maxDur);
      }
      if (elTime) elTime.textContent = fmt(state.elapsed);
      if (totTime) totTime.textContent = fmt(state.duration);
      const ytTime = byId('pl-yt-time');
      if (ytTime) ytTime.textContent = `${fmt(state.elapsed)} / ${fmt(state.duration)}`;
    }

    if (!state.draggingVolume && Date.now() >= state.optimisticUntil && typeof data.volume === 'number') {
      state.volume = data.volume;
      const displayVol = state.muted ? 0 : state.volume;
      if (vol) {
        vol.value = String(displayVol);
        setRangeFill(vol, displayVol, 100);
      }
      updateVolumeIcon();
    }
  }

  async function pollMusicState() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.get_music_state !== 'function') return;
    const reqStartedAt = Date.now();
    try {
      const data = await api.get_music_state();
      // Descarta resposta de poll que começou antes do último clique do usuário (evita pisca-pisca)
      if (reqStartedAt < state.lastControlAt) return;
      if (data && typeof data === 'object') {
        renderState(data);
      }
    } catch (_err) {
      // Ignora falha transitória durante fechamento
    }
  }

  function startPolling() {
    if (state.pollTimer) return;
    pollMusicState();
    state.pollTimer = window.setInterval(pollMusicState, 250);
  }

  function bindUI() {
    byId('pl-provider-btn')?.addEventListener('click', () => openSpotify());
    byId('pl-provider-yt-btn')?.addEventListener('click', () => openProvider('youtube'));

    byId('btn-pl-play')?.addEventListener('click', () => {
      if (!state.connected) {
        openSpotify();
        return;
      }
      sendControl('play_pause');
    });

    byId('btn-pl-prev')?.addEventListener('click', () => sendControl('prev'));
    byId('btn-pl-next')?.addEventListener('click', () => sendControl('next'));
    byId('btn-pl-shuffle')?.addEventListener('click', () => sendControl('shuffle'));
    byId('btn-pl-repeat')?.addEventListener('click', () => sendControl('repeat'));
    byId('btn-pl-like')?.addEventListener('click', () => sendControl('like'));
    byId('btn-pl-yt-like')?.addEventListener('click', () => sendControl('like'));
    byId('btn-pl-yt-dislike')?.addEventListener('click', () => sendControl('dislike'));
    byId('btn-pl-mute')?.addEventListener('click', () => sendControl('mute'));
    byId('vh-dock-handle-mini')?.addEventListener('click', async () => {
      const api = window.pywebview && window.pywebview.api;
      if (!api || typeof api.toggle_music_dock_expand !== 'function') return;
      try {
        await api.toggle_music_dock_expand();
      } catch (_) {}
    });
    byId('vh-dock-toggle')?.addEventListener('click', async () => {
      const api = window.pywebview && window.pywebview.api;
      if (!api || typeof api.toggle_music_dock_expand !== 'function') return;
      try {
        await api.toggle_music_dock_expand();
      } catch (_) {}
    });
    byId('btn-nav-music-toggle')?.addEventListener('click', async (e) => {
      e.stopPropagation();
      const api = window.pywebview && window.pywebview.api;
      if (!api || typeof api.toggle_music_dock_expand !== 'function') return;
      try {
        await api.toggle_music_dock_expand();
      } catch (_) {}
    });
    // Ao clicar em outra aba do menu lateral (Início, Limpeza, etc.), recolhe o player expandido automaticamente
    ['btn-nav-home', 'btn-nav-cleanup', 'btn-nav-startup', 'btn-nav-postinstall'].forEach((id) => {
      byId(id)?.addEventListener('click', async () => {
        const tog = byId('btn-nav-music-toggle');
        if (!tog || tog.hasAttribute('hidden') || tog.dataset.expanded !== 'true') return;
        const api = window.pywebview && window.pywebview.api;
        if (!api || typeof api.toggle_music_dock_expand !== 'function') return;
        try {
          await api.toggle_music_dock_expand();
        } catch (_) {}
      });
    });
    byId('btn-pl-yt-expand')?.addEventListener('click', () => {
      const dock = byId('media-dock');
      const btn = byId('btn-pl-yt-expand');
      if (!dock || !btn) return;
      const next = dock.dataset.ytExpanded !== 'true';
      dock.dataset.ytExpanded = next ? 'true' : 'false';
      btn.setAttribute('aria-expanded', next ? 'true' : 'false');
    });

    // Abertura suave no hover da área direita (igual ao YouTube Music)
    let ytHoverTimer = null;
    const ytRightIds = ['btn-pl-yt-expand', 'btn-pl-shuffle', 'btn-pl-repeat', 'btn-pl-mute', 'pl-volume'];
    const setYtHover = (active) => {
      const dock = byId('media-dock');
      if (!dock || dock.dataset.provider !== 'youtube') return;
      if (ytHoverTimer) {
        window.clearTimeout(ytHoverTimer);
        ytHoverTimer = null;
      }
      if (active) {
        dock.dataset.ytHover = 'true';
      } else {
        ytHoverTimer = window.setTimeout(() => {
          dock.dataset.ytHover = 'false';
          ytHoverTimer = null;
        }, 200);
      }
    };
    ytRightIds.forEach((id) => {
      const el = byId(id);
      if (!el) return;
      el.addEventListener('pointerenter', () => setYtHover(true));
      el.addEventListener('pointerleave', () => setYtHover(false));
    });

    const prog = byId('pl-progress');
    if (prog) {
      setRangeFill(prog, 0, 100);
      prog.addEventListener('pointerdown', () => { state.draggingProgress = true; });
      prog.addEventListener('input', (e) => {
        const val = Number(e.target.value) || 0;
        const max = Number(prog.max) || 100;
        setRangeFill(prog, val, max);
        const elTime = byId('pl-time-elapsed');
        if (elTime) elTime.textContent = fmt(val);
        const ytTime = byId('pl-yt-time');
        if (ytTime) ytTime.textContent = `${fmt(val)} / ${fmt(state.duration)}`;
      });
      prog.addEventListener('change', (e) => {
        const val = Number(e.target.value) || 0;
        const max = Number(prog.max) || 0;
        state.draggingProgress = false;
        if (max > 0 && state.connected) {
          sendControl('seek', val / max);
        }
      });
      const seekTip = byId('pl-seek-tip');
      const updateSeekTip = (e) => {
        if (!seekTip || state.duration <= 0) {
          if (seekTip) setHidden(seekTip, true);
          return;
        }
        const rect = prog.getBoundingClientRect();
        if (!rect.width) return;
        const ratio = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
        seekTip.textContent = fmt(ratio * state.duration);
        const parentRect = prog.parentElement ? prog.parentElement.getBoundingClientRect() : rect;
        const leftPx = (rect.left - parentRect.left) + (rect.width * ratio);
        seekTip.style.left = `${leftPx.toFixed(1)}px`;
        setHidden(seekTip, false);
      };
      prog.addEventListener('pointermove', updateSeekTip);
      prog.addEventListener('pointerenter', updateSeekTip);
      prog.addEventListener('pointerleave', () => {
        if (seekTip) setHidden(seekTip, true);
      });
      window.addEventListener('pointerup', () => { state.draggingProgress = false; });
    }

    const vol = byId('pl-volume');
    if (vol) {
      setRangeFill(vol, state.volume, 100);
      vol.addEventListener('pointerdown', () => { state.draggingVolume = true; });
      vol.addEventListener('input', (e) => {
        const v = Math.max(0, Math.min(100, Math.round(Number(e.target.value) || 0)));
        state.volume = v;
        state.muted = v === 0;
        state.optimisticUntil = Date.now() + 700;
        setRangeFill(vol, v, 100);
        updateVolumeIcon();
        const now = Date.now();
        if (state.connected && now - state.lastVolSendAt >= 60) {
          state.lastVolSendAt = now;
          sendControl('volume', v);
        }
      });
      vol.addEventListener('change', (e) => {
        state.draggingVolume = false;
        const v = Math.max(0, Math.min(100, Math.round(Number(e.target.value) || 0)));
        state.lastVolSendAt = Date.now();
        sendControl('volume', v);
      });
      window.addEventListener('pointerup', () => { state.draggingVolume = false; });
    }

    renderState({
      provider: 'default',
      connected: false,
      is_playing: false,
      title: 'Nenhuma faixa ativa',
      artist: 'Clique em "Abrir Spotify" para começar',
      elapsed: 0,
      duration: 0,
      shuffle_mode: 'off',
      repeat_mode: 'off',
      is_liked: false,
      is_muted: false,
      volume: 75,
    });
  }

  if (document.readyState === 'loading') {
    window.addEventListener('DOMContentLoaded', bindUI, { once: true });
  } else {
    bindUI();
  }

  if (window.pywebview && window.pywebview.api) {
    startPolling();
  } else {
    window.addEventListener('pywebviewready', startPolling, { once: true });
  }
})();
