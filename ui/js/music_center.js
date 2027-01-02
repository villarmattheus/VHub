/* VHub Music Center — Etapas 1 e 2 (zero innerHTML, zero frameworks, preservação total dos 5 players) */
(() => {
  'use strict';

  const byId = (id) => document.getElementById(id);
  const PROVIDER_LABEL = {
    spotify: 'Spotify',
    youtube: 'YouTube Music',
    deezer: 'Deezer',
    amazon: 'Amazon Music',
    apple: 'Apple Music',
  };

  let activeTab = 'overview';
  let activeStreamSub = 'services';
  let pollTimer = null;

  // Estado Etapa 2
  let radioMode = 'popular';
  let radioLoadedOnce = false;
  let libFilter = 'all';
  let libLoadedOnce = false;
  let libPlaylists = [];
  let currentLocalSource = null; // { kind: 'radio'|'local', title, sub, qid }

  function getApi() {
    return window.pywebview && window.pywebview.api;
  }

  function setFeedback(id, msg) {
    const el = byId(id);
    if (el) el.textContent = msg || '';
  }

  function setActiveTab(tabId) {
    activeTab = tabId;
    document.querySelectorAll('#mc-tabs .mc-tab').forEach((btn) => {
      btn.dataset.active = String(btn.dataset.mcTab === tabId);
    });
    document.querySelectorAll('#view-music .mc-panel').forEach((panel) => {
      panel.hidden = panel.dataset.mcPanel !== tabId;
    });
    refreshMusicCenter();
    if (tabId === 'radio' && !radioLoadedOnce) {
      radioLoadedOnce = true;
      loadRadio();
    }
    if (tabId === 'library' && !libLoadedOnce) {
      libLoadedOnce = true;
      loadLibrary();
    }
    if (tabId === 'queue') {
      loadQueue();
    }
  }

  function setStreamSubtab(subId) {
    activeStreamSub = subId;
    document.querySelectorAll('[data-mc-subtab]').forEach((btn) => {
      btn.dataset.active = String(btn.dataset.mcSubtab === subId);
    });
    const listBox = byId('mc-stream-services');
    const mgrBox = byId('mc-stream-manage');
    if (listBox) listBox.hidden = subId !== 'services';
    if (mgrBox) mgrBox.hidden = subId !== 'manage';
    if (subId === 'manage') refreshMusicCenter();
  }

  function formatRelative(ts) {
    const num = Number(ts) || 0;
    if (!num) return '';
    const diff = Math.max(0, Math.floor(Date.now() / 1000) - num);
    if (diff < 60) return 'agora';
    if (diff < 3600) return `${Math.floor(diff / 60)} min`;
    if (diff < 86400) return `${Math.floor(diff / 3600)} h`;
    return `${Math.floor(diff / 86400)} d`;
  }

  function makeMiniBtn(label, onClick, isActive = false) {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'mc-mini-btn';
    b.textContent = label;
    if (isActive) b.dataset.active = 'true';
    b.addEventListener('click', onClick);
    return b;
  }

  // ── Player local / rádio compartilhado (<audio>) ──────────────────────────
  function showLocalBar(sourceLabel, title, sub, playing) {
    const bar = byId('mc-local-bar');
    if (bar) bar.hidden = false;
    const sEl = byId('mc-local-source');
    const tEl = byId('mc-local-title');
    const subEl = byId('mc-local-sub');
    const tog = byId('mc-local-toggle');
    if (sEl) sEl.textContent = sourceLabel;
    if (tEl) tEl.textContent = title || '--';
    if (subEl) subEl.textContent = sub || '';
    if (tog) tog.textContent = playing ? 'Pausar' : 'Continuar';
  }

  async function playRadioStation(station) {
    const api = getApi();
    const audio = byId('mc-audio-player');
    if (!audio || !station || !station.url) return;
    setFeedback('mc-radio-feedback', `Conectando em ${station.name}...`);
    currentLocalSource = { kind: 'radio', title: station.name, sub: station.country || 'Rádio online' };
    try {
      if (api && typeof api.radio_record_play === 'function') {
        api.radio_record_play(station);
      }
      audio.src = station.url;
      showLocalBar('VHub Radio', station.name, station.country || station.tags || 'Transmissão ao vivo', true);
      await audio.play();
      setFeedback('mc-radio-feedback', `Tocando: ${station.name}`);
    } catch (_) {
      showLocalBar('VHub Radio', station.name, 'Erro ao reproduzir transmissão', false);
      setFeedback('mc-radio-feedback', `Não foi possível reproduzir "${station.name}". A transmissão pode estar offline ou em formato incompatível.`);
    }
  }

  async function playLocalTrack(trackId, title, artist, qid = null) {
    const api = getApi();
    const audio = byId('mc-audio-player');
    if (!api || !audio || typeof api.library_get_stream_url !== 'function') return;
    setFeedback('mc-lib-feedback', `Abrindo ${title}...`);
    try {
      const res = await api.library_get_stream_url(trackId);
      if (!res || !res.ok || !res.url) {
        setFeedback('mc-lib-feedback', (res && res.error) || 'Falha ao abrir arquivo.');
        return;
      }
      currentLocalSource = { kind: 'local', title, sub: artist || 'Arquivo local', qid };
      audio.src = res.url;
      showLocalBar('Biblioteca local', title, artist || 'Arquivo local', true);
      await audio.play();
      setFeedback('mc-lib-feedback', `Tocando: ${title}`);
    } catch (_) {
      setFeedback('mc-lib-feedback', `Formato não suportado pelo WebView2 ou arquivo indisponível: ${title}`);
    }
  }

  // ── Etapa 1: Visão geral & Streaming ──────────────────────────────────────
  function renderNowPlaying(np, activeProvider) {
    const titleEl = byId('mc-now-title');
    const subEl = byId('mc-now-sub');
    const kickerEl = byId('mc-now-kicker');
    const coverImg = byId('mc-now-cover-img');
    const coverIcon = byId('mc-now-cover-icon');
    const badgeEl = byId('mc-now-badge');
    const openBtn = byId('mc-now-open-btn');

    const connected = Boolean(np && np.connected);
    const prov = activeProvider || (np && np.provider) || '';
    const provName = PROVIDER_LABEL[prov] || 'Nenhum serviço';

    if (kickerEl) kickerEl.textContent = connected ? `Em reprodução • ${provName}` : 'Agora tocando';
    if (titleEl) titleEl.textContent = (np && np.title) ? String(np.title) : 'Nenhuma faixa ativa';
    if (subEl) subEl.textContent = (np && np.artist) ? String(np.artist) : 'Abra um serviço na aba Streaming para começar.';

    if (badgeEl) {
      if (connected && np.is_playing) {
        badgeEl.textContent = 'Tocando';
        badgeEl.dataset.state = 'on';
      } else if (connected) {
        badgeEl.textContent = 'Pausado';
        badgeEl.dataset.state = '';
      } else {
        badgeEl.textContent = 'Inativo';
        badgeEl.dataset.state = 'planned';
      }
    }

    const hasCover = Boolean(np && np.cover_data && String(np.cover_data).startsWith('data:image/'));
    if (coverImg && coverIcon) {
      if (hasCover) {
        if (coverImg.getAttribute('src') !== np.cover_data) coverImg.setAttribute('src', np.cover_data);
        coverImg.hidden = false;
        coverIcon.setAttribute('hidden', '');
      } else {
        coverImg.hidden = true;
        coverIcon.removeAttribute('hidden');
      }
    }

    if (openBtn) {
      openBtn.hidden = !connected || !prov;
      openBtn.dataset.provider = prov;
      openBtn.textContent = connected ? 'Expandir / Minimizar' : 'Abrir';
    }
  }

  function renderHistory(items) {
    const list = byId('mc-recent-history');
    if (!list) return;
    list.textContent = '';
    const rows = Array.isArray(items) ? items : [];
    if (!rows.length) {
      const empty = document.createElement('div');
      empty.className = 'mc-empty';
      empty.textContent = 'Nenhuma reprodução registrada ainda. O histórico é salvo localmente conforme você ouve.';
      list.appendChild(empty);
      return;
    }

    for (const item of rows) {
      const row = document.createElement('div');
      row.className = 'mc-history-row';
      const main = document.createElement('div');
      main.className = 'mc-history-main';
      const t = document.createElement('span');
      t.className = 'mc-history-title';
      t.textContent = String(item.title || 'Faixa');
      const s = document.createElement('span');
      s.className = 'mc-history-sub';
      const prov = PROVIDER_LABEL[item.provider] || String(item.provider || '');
      const artist = String(item.artist || '');
      s.textContent = artist ? `${artist} • ${prov}` : prov;
      main.appendChild(t);
      main.appendChild(s);
      const when = document.createElement('span');
      when.className = 'mc-badge';
      when.textContent = formatRelative(item.played_at);
      row.appendChild(main);
      row.appendChild(when);
      list.appendChild(row);
    }
  }

  function renderServiceBadges(services) {
    const list = Array.isArray(services) ? services : [];
    for (const svc of list) {
      const badge = byId(`mc-svc-badge-${svc.id}`);
      if (badge) {
        if (svc.status !== 'integrated') {
          badge.textContent = svc.availability || 'Planejado';
          badge.dataset.state = 'planned';
        } else if (svc.connected) {
          badge.textContent = 'Conectado';
          badge.dataset.state = 'on';
        } else {
          badge.textContent = 'Disponível';
          badge.dataset.state = '';
        }
      }
      const quick = byId(`mc-quick-${svc.id}`);
      if (quick) quick.dataset.connected = String(Boolean(svc.connected));
    }
  }

  function renderMatrix(services, capLabels) {
    const tbody = byId('mc-matrix-body');
    const theadRow = byId('mc-matrix-head');
    const notesBox = byId('mc-service-notes');
    if (!tbody || !theadRow) return;
    const caps = Array.isArray(capLabels) ? capLabels : [];
    const svcs = (Array.isArray(services) ? services : []).filter((s) => s.status === 'integrated');

    theadRow.textContent = '';
    for (const lbl of ['Serviço', 'Integração', 'Estado']) {
      const th = document.createElement('th');
      th.textContent = lbl;
      theadRow.appendChild(th);
    }
    for (const c of caps) {
      const th = document.createElement('th');
      th.className = 'mc-cap-col';
      th.textContent = String(c.label || c.key);
      theadRow.appendChild(th);
    }

    tbody.textContent = '';
    for (const svc of svcs) {
      const tr = document.createElement('tr');
      const tdName = document.createElement('td');
      tdName.textContent = String(svc.name || svc.id);
      const tdType = document.createElement('td');
      tdType.textContent = String(svc.integration_type || '');
      const tdState = document.createElement('td');
      const badge = document.createElement('span');
      badge.className = 'mc-badge';
      badge.textContent = svc.connected ? 'Conectado' : 'Disponível';
      badge.dataset.state = svc.connected ? 'on' : '';
      tdState.appendChild(badge);
      tr.appendChild(tdName);
      tr.appendChild(tdType);
      tr.appendChild(tdState);
      const capMap = svc.capabilities || {};
      for (const c of caps) {
        const td = document.createElement('td');
        const yes = Boolean(capMap[c.key]);
        td.className = yes ? 'mc-cap-yes' : 'mc-cap-no';
        td.textContent = yes ? 'Sim' : '—';
        tr.appendChild(td);
      }
      tbody.appendChild(tr);
    }

    if (notesBox) {
      notesBox.textContent = '';
      for (const svc of svcs) {
        if (!svc.notes) continue;
        const line = document.createElement('div');
        const strong = document.createElement('strong');
        strong.textContent = `${svc.name}: `;
        line.appendChild(strong);
        line.appendChild(document.createTextNode(String(svc.notes)));
        notesBox.appendChild(line);
      }
    }
  }

  async function refreshMusicCenter() {
    const view = byId('view-music');
    if (!view || view.hidden) return;
    const api = getApi();
    if (!api || typeof api.get_music_center_state !== 'function') return;
    try {
      const data = await api.get_music_center_state();
      if (!data) return;
      const pill = byId('mc-status-pill');
      if (pill) pill.textContent = `${data.integrated_count || 0} integrados • ${data.planned_count || 0} planejados`;
      const kInt = byId('mc-kpi-integrated');
      const kAct = byId('mc-kpi-active');
      const kHist = byId('mc-kpi-history');
      if (kInt) kInt.textContent = `${data.integrated_count || 0}/5 ativos`;
      if (kAct) kAct.textContent = PROVIDER_LABEL[data.active_provider] || 'Nenhum';
      if (kHist) kHist.textContent = String(data.history_count || 0);
      const settingsHist = byId('mc-settings-history-count');
      if (settingsHist) settingsHist.textContent = `${data.history_count || 0} faixas salvas localmente.`;
      renderNowPlaying(data.now_playing || {}, data.active_provider || '');
      renderHistory(data.recent_history || []);
      renderServiceBadges(data.services || []);
      renderMatrix(data.services || [], data.capability_labels || []);
    } catch (_) {}
  }

  async function handleClearHistory() {
    const api = getApi();
    if (!api || typeof api.clear_music_history !== 'function') return;
    try {
      const res = await api.clear_music_history();
      setFeedback('mc-settings-feedback', res && res.ok ? 'Histórico local limpo com sucesso.' : 'Não foi possível limpar o histórico.');
      refreshMusicCenter();
    } catch (_) {
      setFeedback('mc-settings-feedback', 'Erro ao limpar histórico local.');
    }
  }

  // ── Etapa 2: VHub Radio ───────────────────────────────────────────────────
  async function loadRadio() {
    const api = getApi();
    const list = byId('mc-radio-list');
    if (!api || !list || typeof api.radio_search !== 'function') return;
    const query = (byId('mc-radio-query') && byId('mc-radio-query').value) || '';
    const country = (byId('mc-radio-country') && byId('mc-radio-country').value) || '';
    const genre = (byId('mc-radio-genre') && byId('mc-radio-genre').value) || '';
    setFeedback('mc-radio-feedback', 'Carregando estações...');
    try {
      const res = await api.radio_search(query, radioMode, genre, country, '');
      const stations = Array.isArray(res && res.stations) ? res.stations : [];
      list.textContent = '';
      if (!res || (!res.ok && res.error)) {
        setFeedback('mc-radio-feedback', (res && res.error) || 'Falha ao consultar estações.');
        return;
      }
      if (!stations.length) {
        const empty = document.createElement('div');
        empty.className = 'mc-empty';
        empty.textContent = radioMode === 'favorites'
          ? 'Nenhuma rádio favorita ainda. Clique em "Favoritar" ou adicione uma URL manual.'
          : 'Nenhuma estação encontrada para este filtro.';
        list.appendChild(empty);
        setFeedback('mc-radio-feedback', '');
        return;
      }
      setFeedback('mc-radio-feedback', `${stations.length} estação(ões) exibida(s).`);
      for (const st of stations) {
        const row = document.createElement('div');
        row.className = 'mc-item-row';
        const main = document.createElement('div');
        main.className = 'mc-history-main';
        const title = document.createElement('span');
        title.className = 'mc-history-title';
        title.textContent = String(st.name || 'Estação');
        const sub = document.createElement('span');
        sub.className = 'mc-history-sub';
        const parts = [];
        if (st.country) parts.push(st.country);
        if (st.tags) parts.push(String(st.tags).split(',').slice(0, 3).join(', '));
        if (st.bitrate) parts.push(`${st.bitrate} kbps`);
        sub.textContent = parts.join(' • ') || st.url;
        main.appendChild(title);
        main.appendChild(sub);

        const acts = document.createElement('div');
        acts.className = 'mc-item-actions';
        acts.appendChild(makeMiniBtn('Tocar', () => playRadioStation(st)));
        acts.appendChild(makeMiniBtn('Fila', async () => {
          await api.queue_add({ source: 'radio', ref_id: st.id, title: st.name, artist: st.country || 'Rádio', url: st.url }, false);
          setFeedback('mc-radio-feedback', `"${st.name}" adicionada à fila.`);
        }));
        acts.appendChild(makeMiniBtn(st.is_favorite ? 'Favorita' : 'Favoritar', async () => {
          await api.radio_toggle_favorite(st);
          loadRadio();
        }, Boolean(st.is_favorite)));

        row.appendChild(main);
        row.appendChild(acts);
        list.appendChild(row);
      }
    } catch (_) {
      setFeedback('mc-radio-feedback', 'Erro ao consultar o VHub Radio.');
    }
  }

  async function addCustomRadio() {
    const api = getApi();
    if (!api || typeof api.radio_add_custom !== 'function') return;
    const nameEl = byId('mc-radio-custom-name');
    const urlEl = byId('mc-radio-custom-url');
    const name = nameEl ? nameEl.value.trim() : '';
    const url = urlEl ? urlEl.value.trim() : '';
    if (!url) {
      setFeedback('mc-radio-feedback', 'Informe a URL da transmissão.');
      return;
    }
    const res = await api.radio_add_custom(name, url, 'Personalizada', '');
    if (res && res.ok) {
      if (nameEl) nameEl.value = '';
      if (urlEl) urlEl.value = '';
      setFeedback('mc-radio-feedback', 'Estação manual adicionada às Favoritas.');
      radioMode = 'favorites';
      document.querySelectorAll('[data-radio-mode]').forEach((b) => {
        b.dataset.active = String(b.dataset.radioMode === 'favorites');
      });
      loadRadio();
    } else {
      setFeedback('mc-radio-feedback', (res && res.error) || 'URL inválida.');
    }
  }

  // ── Etapa 2: Biblioteca musical local ─────────────────────────────────────
  function renderFolders(folders) {
    const box = byId('mc-lib-folders');
    if (!box) return;
    box.textContent = '';
    const api = getApi();
    for (const f of folders || []) {
      const chip = document.createElement('span');
      chip.className = 'mc-folder-chip';
      const txt = document.createElement('span');
      txt.textContent = String(f);
      chip.appendChild(txt);
      chip.appendChild(makeMiniBtn('×', async () => {
        if (api && typeof api.library_remove_folder === 'function') {
          await api.library_remove_folder(f);
          loadLibrary();
        }
      }));
      box.appendChild(chip);
    }
  }

  function renderPlaylists(playlists) {
    libPlaylists = Array.isArray(playlists) ? playlists : [];
    const box = byId('mc-pl-list');
    if (!box) return;
    box.textContent = '';
    const api = getApi();
    if (!libPlaylists.length) {
      const empty = document.createElement('div');
      empty.className = 'mc-empty';
      empty.textContent = 'Nenhuma playlist local criada ainda.';
      box.appendChild(empty);
      return;
    }
    for (const pl of libPlaylists) {
      const row = document.createElement('div');
      row.className = 'mc-item-row';
      const main = document.createElement('div');
      main.className = 'mc-history-main';
      const t = document.createElement('span');
      t.className = 'mc-history-title';
      t.textContent = String(pl.name || 'Playlist');
      const s = document.createElement('span');
      s.className = 'mc-history-sub';
      const cnt = Array.isArray(pl.track_ids) ? pl.track_ids.length : 0;
      s.textContent = `${cnt} faixa(s)`;
      main.appendChild(t);
      main.appendChild(s);

      const acts = document.createElement('div');
      acts.className = 'mc-item-actions';
      acts.appendChild(makeMiniBtn('Exportar M3U', async () => {
        const res = await api.library_export_m3u(pl.id);
        if (res && res.ok) setFeedback('mc-lib-feedback', `Playlist salva em: ${res.path}`);
        else if (res && !res.cancelled) setFeedback('mc-lib-feedback', res.error || 'Falha ao exportar M3U.');
      }));
      acts.appendChild(makeMiniBtn('Excluir', async () => {
        await api.library_delete_playlist(pl.id);
        loadLibrary();
      }));

      row.appendChild(main);
      row.appendChild(acts);
      box.appendChild(row);
    }
  }

  async function loadLibrary() {
    const api = getApi();
    const list = byId('mc-lib-list');
    if (!api || !list || typeof api.library_get_state !== 'function') return;
    const q = (byId('mc-lib-search') && byId('mc-lib-search').value) || '';
    try {
      const res = await api.library_get_state(q, libFilter);
      if (!res || !res.ok) return;
      const cntEl = byId('mc-lib-count');
      if (cntEl) cntEl.textContent = `${res.total_tracks || 0} faixa(s)`;
      renderFolders(res.folders || []);
      renderPlaylists(res.playlists || []);

      const tracks = Array.isArray(res.tracks) ? res.tracks : [];
      list.textContent = '';
      if (!tracks.length) {
        const empty = document.createElement('div');
        empty.className = 'mc-empty';
        empty.textContent = (res.folders || []).length
          ? 'Nenhuma música encontrada para este filtro.'
          : 'Clique em "Adicionar pasta" para indexar suas músicas locais (MP3, FLAC, WAV, AAC, M4A, OGG, Opus).';
        list.appendChild(empty);
        return;
      }
      for (const tr of tracks) {
        const row = document.createElement('div');
        row.className = 'mc-item-row';
        const main = document.createElement('div');
        main.className = 'mc-history-main';
        const t = document.createElement('span');
        t.className = 'mc-history-title';
        t.textContent = String(tr.title || tr.filename || 'Faixa');
        const s = document.createElement('span');
        s.className = 'mc-history-sub';
        const parts = [];
        if (tr.artist) parts.push(tr.artist);
        if (tr.album) parts.push(tr.album);
        parts.push(String(tr.ext || '').replace('.', '').toUpperCase());
        if (tr.is_duplicate) parts.push('DUPLICADA');
        s.textContent = parts.join(' • ');
        main.appendChild(t);
        main.appendChild(s);

        const acts = document.createElement('div');
        acts.className = 'mc-item-actions';
        acts.appendChild(makeMiniBtn('Tocar', () => playLocalTrack(tr.id, tr.title, tr.artist)));
        acts.appendChild(makeMiniBtn('Fila', async () => {
          await api.queue_add({ source: 'local', ref_id: tr.id, title: tr.title, artist: tr.artist || '', url: '' }, false);
          setFeedback('mc-lib-feedback', `"${tr.title}" adicionada à fila.`);
        }));
        acts.appendChild(makeMiniBtn(tr.is_favorite ? 'Favorita' : 'Favoritar', async () => {
          await api.library_toggle_favorite(tr.id);
          loadLibrary();
        }, Boolean(tr.is_favorite)));
        if (libPlaylists.length > 0) {
          acts.appendChild(makeMiniBtn('+ Playlist', async () => {
            await api.library_add_to_playlist(libPlaylists[0].id, tr.id);
            setFeedback('mc-lib-feedback', `Adicionada à playlist "${libPlaylists[0].name}".`);
            loadLibrary();
          }));
        }

        row.appendChild(main);
        row.appendChild(acts);
        list.appendChild(row);
      }
    } catch (_) {}
  }

  async function analyzeLibrary() {
    const api = getApi();
    const box = byId('mc-lib-report');
    if (!api || !box || typeof api.library_analyze !== 'function') return;
    const res = await api.library_analyze();
    if (!res || !res.ok) return;
    box.hidden = false;
    box.textContent =
      `Organizar minha biblioteca (${res.total_tracks} faixas): ` +
      `${res.duplicate_files_count} duplicada(s) • ` +
      `${res.missing_artist_count} sem artista identificado • ` +
      `${res.missing_album_count} sem álbum • ` +
      `${res.inconsistent_names_count} com nome inconsistente. ` +
      `${res.note}`;
  }

  // ── Etapa 2: Minha Fila ───────────────────────────────────────────────────
  async function loadQueue() {
    const api = getApi();
    const list = byId('mc-queue-list');
    if (!api || !list || typeof api.queue_get !== 'function') return;
    const res = await api.queue_get();
    const items = Array.isArray(res && res.items) ? res.items : [];
    const cnt = byId('mc-queue-count');
    if (cnt) cnt.textContent = `${items.length} item(ns)`;
    list.textContent = '';
    if (!items.length) {
      const empty = document.createElement('div');
      empty.className = 'mc-empty';
      empty.textContent = 'Fila vazia. Adicione músicas da Biblioteca local ou estações do VHub Radio.';
      list.appendChild(empty);
      return;
    }
    items.forEach((item, idx) => {
      const row = document.createElement('div');
      row.className = 'mc-item-row';
      const main = document.createElement('div');
      main.className = 'mc-history-main';
      const t = document.createElement('span');
      t.className = 'mc-history-title';
      t.textContent = `${idx + 1}. ${item.title}`;
      const s = document.createElement('span');
      s.className = 'mc-history-sub';
      const orig = item.source === 'radio' ? 'Rádio' : (item.source === 'local' ? 'Local' : item.source);
      s.textContent = item.artist ? `${item.artist} • ${orig}` : orig;
      main.appendChild(t);
      main.appendChild(s);

      const acts = document.createElement('div');
      acts.className = 'mc-item-actions';
      acts.appendChild(makeMiniBtn('Tocar', () => {
        if (item.source === 'radio') playRadioStation({ id: item.ref_id, name: item.title, url: item.url, country: item.artist });
        else playLocalTrack(item.ref_id, item.title, item.artist, item.qid);
      }));
      if (idx > 0) {
        acts.appendChild(makeMiniBtn('↑', async () => { await api.queue_move(idx, idx - 1); loadQueue(); }));
      }
      if (idx < items.length - 1) {
        acts.appendChild(makeMiniBtn('↓', async () => { await api.queue_move(idx, idx + 1); loadQueue(); }));
      }
      acts.appendChild(makeMiniBtn('Remover', async () => { await api.queue_remove(item.qid); loadQueue(); }));

      row.appendChild(main);
      row.appendChild(acts);
      list.appendChild(row);
    });
  }

  function bindEvents() {
    document.querySelectorAll('#mc-tabs .mc-tab').forEach((btn) => {
      btn.addEventListener('click', () => setActiveTab(btn.dataset.mcTab || 'overview'));
    });
    document.querySelectorAll('[data-mc-subtab]').forEach((btn) => {
      btn.addEventListener('click', () => setStreamSubtab(btn.dataset.mcSubtab || 'services'));
    });
    document.querySelectorAll('[data-mc-jump]').forEach((btn) => {
      btn.addEventListener('click', () => setActiveTab(btn.dataset.mcJump || 'overview'));
    });
    document.querySelectorAll('.mc-quick-btn[data-open-provider]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const target = byId(`btn-music-open-${btn.dataset.openProvider}`);
        if (target) target.click();
        window.setTimeout(refreshMusicCenter, 350);
      });
    });

    const nowOpenBtn = byId('mc-now-open-btn');
    if (nowOpenBtn) {
      nowOpenBtn.addEventListener('click', () => {
        const api = getApi();
        if (api && typeof api.toggle_music_dock_expand === 'function') api.toggle_music_dock_expand();
      });
    }

    const clearHistBtn = byId('btn-mc-clear-history');
    if (clearHistBtn) clearHistBtn.addEventListener('click', handleClearHistory);

    // Barra local/rádio
    const audio = byId('mc-audio-player');
    const localToggle = byId('mc-local-toggle');
    const localStop = byId('mc-local-stop');
    if (localToggle && audio) {
      localToggle.addEventListener('click', () => {
        if (audio.paused) {
          audio.play().catch(() => {});
          localToggle.textContent = 'Pausar';
        } else {
          audio.pause();
          localToggle.textContent = 'Continuar';
        }
      });
    }
    if (localStop && audio) {
      localStop.addEventListener('click', () => {
        audio.pause();
        audio.removeAttribute('src');
        const bar = byId('mc-local-bar');
        if (bar) bar.hidden = true;
        currentLocalSource = null;
      });
    }
    if (audio) {
      audio.addEventListener('ended', async () => {
        const api = getApi();
        if (!api || typeof api.queue_get !== 'function') return;
        const q = await api.queue_get();
        const items = Array.isArray(q && q.items) ? q.items : [];
        if (!items.length) return;
        const curIdx = currentLocalSource && currentLocalSource.qid
          ? items.findIndex((i) => i.qid === currentLocalSource.qid)
          : -1;
        const next = items[curIdx + 1];
        if (!next) return;
        if (next.source === 'radio') playRadioStation({ id: next.ref_id, name: next.title, url: next.url, country: next.artist });
        else playLocalTrack(next.ref_id, next.title, next.artist, next.qid);
      });
    }

    // Rádio
    document.querySelectorAll('[data-radio-mode]').forEach((btn) => {
      btn.addEventListener('click', () => {
        radioMode = btn.dataset.radioMode || 'popular';
        document.querySelectorAll('[data-radio-mode]').forEach((b) => {
          b.dataset.active = String(b.dataset.radioMode === radioMode);
        });
        loadRadio();
      });
    });
    const rSearchBtn = byId('mc-radio-search-btn');
    if (rSearchBtn) rSearchBtn.addEventListener('click', loadRadio);
    const rGenre = byId('mc-radio-genre');
    if (rGenre) rGenre.addEventListener('change', loadRadio);
    const rQuery = byId('mc-radio-query');
    if (rQuery) rQuery.addEventListener('keydown', (e) => { if (e.key === 'Enter') loadRadio(); });
    const rCustomAdd = byId('mc-radio-custom-add');
    if (rCustomAdd) rCustomAdd.addEventListener('click', addCustomRadio);

    // Biblioteca local
    const libAdd = byId('mc-lib-add-folder');
    if (libAdd) {
      libAdd.addEventListener('click', async () => {
        const api = getApi();
        if (!api || typeof api.library_pick_and_add_folder !== 'function') return;
        setFeedback('mc-lib-feedback', 'Selecione uma pasta com suas músicas...');
        const res = await api.library_pick_and_add_folder();
        if (res && res.ok) {
          setFeedback('mc-lib-feedback', `Pasta adicionada — ${res.scanned_count || 0} faixa(s) indexada(s).`);
          loadLibrary();
        } else if (res && !res.cancelled) {
          setFeedback('mc-lib-feedback', res.error || 'Falha ao adicionar pasta.');
        } else {
          setFeedback('mc-lib-feedback', '');
        }
      });
    }
    const libScan = byId('mc-lib-scan');
    if (libScan) {
      libScan.addEventListener('click', async () => {
        const api = getApi();
        if (!api) return;
        setFeedback('mc-lib-feedback', 'Reescaneando pastas...');
        const res = await api.library_scan();
        setFeedback('mc-lib-feedback', `Reescanemento concluído: ${res.scanned_count || 0} faixa(s).`);
        loadLibrary();
      });
    }
    const libAnalyze = byId('mc-lib-analyze');
    if (libAnalyze) libAnalyze.addEventListener('click', analyzeLibrary);
    const libSearch = byId('mc-lib-search');
    if (libSearch) libSearch.addEventListener('input', loadLibrary);
    document.querySelectorAll('[data-lib-filter]').forEach((btn) => {
      btn.addEventListener('click', () => {
        libFilter = btn.dataset.libFilter || 'all';
        document.querySelectorAll('[data-lib-filter]').forEach((b) => {
          b.dataset.active = String(b.dataset.libFilter === libFilter);
        });
        loadLibrary();
      });
    });
    const plCreate = byId('mc-pl-create');
    if (plCreate) {
      plCreate.addEventListener('click', async () => {
        const api = getApi();
        const input = byId('mc-pl-new-name');
        const name = input ? input.value.trim() : '';
        const res = await api.library_create_playlist(name, []);
        if (res && res.ok) {
          if (input) input.value = '';
          setFeedback('mc-lib-feedback', `Playlist "${name}" criada.`);
          loadLibrary();
        } else {
          setFeedback('mc-lib-feedback', (res && res.error) || 'Informe um nome.');
        }
      });
    }

    // Fila
    const qClear = byId('mc-queue-clear');
    if (qClear) {
      qClear.addEventListener('click', async () => {
        const api = getApi();
        await api.queue_clear();
        setFeedback('mc-queue-feedback', 'Fila limpa.');
        loadQueue();
      });
    }
    const qSave = byId('mc-queue-save-pl');
    if (qSave) {
      qSave.addEventListener('click', async () => {
        const api = getApi();
        const input = byId('mc-queue-pl-name');
        const name = input ? input.value.trim() : '';
        const res = await api.queue_save_playlist(name);
        if (res && res.ok) {
          if (input) input.value = '';
          setFeedback('mc-queue-feedback', `Playlist "${name}" criada com as faixas locais da fila.`);
          loadLibrary();
        } else {
          setFeedback('mc-queue-feedback', (res && res.error) || 'Não foi possível salvar a playlist.');
        }
      });
    }

    const navMusic = byId('btn-nav-music');
    if (navMusic) {
      navMusic.addEventListener('click', () => window.setTimeout(refreshMusicCenter, 80));
    }

    if (!pollTimer) pollTimer = window.setInterval(refreshMusicCenter, 1500);
    window.addEventListener('pywebviewready', refreshMusicCenter);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', bindEvents);
  } else {
    bindEvents();
  }
})();
