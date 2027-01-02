/* VHub Music Center — Etapa 1 (zero innerHTML, zero frameworks, preservação total dos 5 players) */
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

  function setActiveTab(tabId) {
    activeTab = tabId;
    document.querySelectorAll('#mc-tabs .mc-tab').forEach((btn) => {
      btn.dataset.active = String(btn.dataset.mcTab === tabId);
    });
    document.querySelectorAll('#view-music .mc-panel').forEach((panel) => {
      panel.hidden = panel.dataset.mcPanel !== tabId;
    });
    refreshMusicCenter();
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
        if (coverImg.getAttribute('src') !== np.cover_data) {
          coverImg.setAttribute('src', np.cover_data);
        }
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
      if (quick) {
        quick.dataset.connected = String(Boolean(svc.connected));
      }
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
    const thName = document.createElement('th');
    thName.textContent = 'Serviço';
    const thType = document.createElement('th');
    thType.textContent = 'Integração';
    const thState = document.createElement('th');
    thState.textContent = 'Estado';
    theadRow.appendChild(thName);
    theadRow.appendChild(thType);
    theadRow.appendChild(thState);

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
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.get_music_center_state !== 'function') return;

    try {
      const data = await api.get_music_center_state();
      if (!data) return;

      const pill = byId('mc-status-pill');
      if (pill) {
        pill.textContent = `${data.integrated_count || 0} integrados • ${data.planned_count || 0} planejados`;
      }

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
    } catch (_) {
      // Silencioso durante inicialização do PyWebView
    }
  }

  async function handleClearHistory() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.clear_music_history !== 'function') return;
    const fb = byId('mc-settings-feedback');
    try {
      const res = await api.clear_music_history();
      if (res && res.ok) {
        if (fb) fb.textContent = 'Histórico local limpo com sucesso.';
        refreshMusicCenter();
      } else if (fb) {
        fb.textContent = 'Não foi possível limpar o histórico.';
      }
    } catch (_) {
      if (fb) fb.textContent = 'Erro ao limpar histórico local.';
    }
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
        const pid = btn.dataset.openProvider;
        const target = byId(`btn-music-open-${pid}`);
        if (target) target.click();
        window.setTimeout(refreshMusicCenter, 350);
      });
    });

    const nowOpenBtn = byId('mc-now-open-btn');
    if (nowOpenBtn) {
      nowOpenBtn.addEventListener('click', () => {
        const api = window.pywebview && window.pywebview.api;
        if (api && typeof api.toggle_music_dock_expand === 'function') {
          api.toggle_music_dock_expand();
        }
      });
    }

    const clearBtn = byId('btn-mc-clear-history');
    if (clearBtn) {
      clearBtn.addEventListener('click', handleClearHistory);
    }

    const navMusic = byId('btn-nav-music');
    if (navMusic) {
      navMusic.addEventListener('click', () => window.setTimeout(refreshMusicCenter, 80));
    }

    if (!pollTimer) {
      pollTimer = window.setInterval(refreshMusicCenter, 1500);
    }
    window.addEventListener('pywebviewready', refreshMusicCenter);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', bindEvents);
  } else {
    bindEvents();
  }
})();
