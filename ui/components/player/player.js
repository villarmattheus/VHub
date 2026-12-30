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
    optimisticUntil: 0,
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
    return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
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
  }

  async function openSpotify() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.open_music_provider !== 'function') return;
    await api.open_music_provider('spotify');
    pollMusicState();
  }

  function applyControlIcons() {
    setHidden(byId('icon-pl-play'), state.isPlaying);
    setHidden(byId('icon-pl-pause'), !state.isPlaying);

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

  function applyOptimistic(action) {
    if (!state.connected) return;
    if (action === 'play_pause') {
      state.isPlaying = !state.isPlaying;
    } else if (action === 'shuffle') {
      const order = ['off', 'normal', 'smart'];
      const idx = order.indexOf(state.shuffleMode);
      state.shuffleMode = order[(idx + 1) % order.length];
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
    } else {
      return;
    }
    state.optimisticUntil = Date.now() + 500;
    applyControlIcons();
  }

  async function sendControl(action, value = null) {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.music_control !== 'function') return;
    applyOptimistic(action);
    await api.music_control(action, value);
    window.setTimeout(pollMusicState, 120);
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
    if (Date.now() >= state.optimisticUntil) {
      state.isPlaying = Boolean(data.is_playing);
      state.shuffleMode = data.shuffle_mode || 'off';
      state.repeatMode = data.repeat_mode || 'off';
      state.isLiked = Boolean(data.is_liked);
      state.muted = Boolean(data.is_muted);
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
      setHidden(likeBtn, !(state.connected && provider === 'spotify'));
      likeBtn.dataset.liked = state.isLiked ? 'true' : 'false';
      likeBtn.title = state.isLiked ? 'Remover das Músicas Curtidas' : 'Adicionar às Músicas Curtidas';
    }
    setHidden(iconLikeAdd, state.isLiked);
    setHidden(iconLikeCheck, !state.isLiked);

    setHidden(iconPlay, state.isPlaying);
    setHidden(iconPause, !state.isPlaying);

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
    }

    if (!state.draggingVolume && typeof data.volume === 'number') {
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
    try {
      const data = await api.get_music_state();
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
    byId('btn-pl-mute')?.addEventListener('click', () => sendControl('mute'));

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
      });
      prog.addEventListener('change', (e) => {
        const val = Number(e.target.value) || 0;
        const max = Number(prog.max) || 0;
        state.draggingProgress = false;
        if (max > 0 && state.connected) {
          sendControl('seek', val / max);
        }
      });
      window.addEventListener('pointerup', () => { state.draggingProgress = false; });
    }

    const vol = byId('pl-volume');
    if (vol) {
      setRangeFill(vol, state.volume, 100);
      vol.addEventListener('pointerdown', () => { state.draggingVolume = true; });
      vol.addEventListener('input', (e) => {
        const v = Number(e.target.value) || 0;
        state.volume = v;
        state.muted = v === 0;
        setRangeFill(vol, v, 100);
        updateVolumeIcon();
      });
      vol.addEventListener('change', (e) => {
        state.draggingVolume = false;
        const v = Number(e.target.value) || 0;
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
