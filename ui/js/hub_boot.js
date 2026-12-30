(() => {
  'use strict';

  const byId = (id) => document.getElementById(id);
  let booted = false;
  let metricsTimer = null;
  let isPollingMetrics = false;
  let cachedGpuMeta = 'Detectando...';
  let piLoaded = false;
  let piCatalog = { categories: [], items: [] };
  let piActiveCategory = 'all';
  let piSearchQuery = '';
  let piSelectedIds = new Set();
  let piFavoritesData = { favorites: [], last_selection: [], lists: {}, list_names: [] };

  function setText(id, value) {
    const el = byId(id);
    if (el) el.textContent = String(value ?? '');
  }

  function renderKvList(containerId, rows) {
    const container = byId(containerId);
    if (!container) return;
    container.textContent = '';
    for (const row of rows) {
      const wrap = document.createElement('div');
      wrap.className = 'vh-kv';
      const k = document.createElement('span');
      k.className = 'vh-kv-key';
      k.textContent = row.key;
      const v = document.createElement('span');
      v.className = 'vh-kv-val';
      v.textContent = row.value;
      wrap.appendChild(k);
      wrap.appendChild(v);
      container.appendChild(wrap);
    }
  }

  function applyProfile(profile) {
    if (!profile) return;
    const os = profile.os || {};
    const osEdition = os.edition ? ` ${os.edition}` : '';
    const osVer = os.display_version ? ` ${os.display_version}` : '';
    setText('env-os', `${os.family || 'Windows'}${osEdition}${osVer} (Build ${os.build || '--'})`);

    const cpu = profile.cpu || {};
    const cores = cpu.physical_cores && cpu.logical_threads
      ? `${cpu.physical_cores}C/${cpu.logical_threads}T`
      : '';
    setText('hw-cpu-name', [cpu.name || '--', cores].filter(Boolean).join(' • '));

    const gpus = Array.isArray(profile.gpus) ? profile.gpus : [];
    const gpu = gpus[0] || null;
    if (gpu) {
      const vram = gpu.vram_gb ? `${gpu.vram_gb} GB` : '';
      cachedGpuMeta = [gpu.name, vram, gpu.recommended_codec].filter(Boolean).join(' • ');
      setText('hw-gpu-name', cachedGpuMeta);
    } else {
      cachedGpuMeta = 'GPU não detectada';
      setText('hw-gpu-pct', '--%');
      setText('hw-gpu-name', cachedGpuMeta);
    }
  }

  function applyLiveMetrics(live) {
    if (!live) return;
    const cpuPct = live.cpu_percent ?? '--';
    const cpuTemp = live.cpu_temp_c !== null && live.cpu_temp_c !== undefined
      ? `${live.cpu_temp_c}°C`
      : '--°C';
    setText('hw-cpu-pct', `${cpuPct}%`);
    setText('hw-cpu-temp', cpuTemp);

    const gpuPct = live.gpu_percent !== null && live.gpu_percent !== undefined
      ? `${live.gpu_percent}%`
      : '--%';
    const gpuTemp = live.gpu_temp_c !== null && live.gpu_temp_c !== undefined
      ? `${live.gpu_temp_c}°C`
      : '--°C';
    setText('hw-gpu-pct', gpuPct);
    setText('hw-gpu-temp', gpuTemp);
    if (cachedGpuMeta) setText('hw-gpu-name', cachedGpuMeta);

    const ramUsed = typeof live.ram_used_gb === 'number' ? live.ram_used_gb.toFixed(2) : (live.ram_used_gb ?? '--');
    const ramTotal = typeof live.ram_total_gb === 'number' ? live.ram_total_gb.toFixed(2) : (live.ram_total_gb ?? '--');
    setText('hw-ram-pct', `${live.ram_percent ?? '--'}%`);
    setText('hw-ram-used', `${ramUsed} / ${ramTotal} GB`);

    const disks = Array.isArray(live.disks) ? live.disks : [];
    const primary = disks.find((d) => String(d.mountpoint || '').toUpperCase().startsWith('C:')) || disks[0];
    if (primary) {
      const ssdTemp = live.storage_temp_c !== null && live.storage_temp_c !== undefined
        ? `${live.storage_temp_c}°C`
        : '--°C';
      setText('hw-ssd-pct', `${primary.percent ?? '--'}%`);
      setText('hw-ssd-temp', ssdTemp);
      setText('hw-ssd-meta', `${primary.mountpoint} • ${primary.free_gb ?? '--'} GB livres`);
    }
  }

  async function refreshDiagnostics() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.get_diagnostics_summary !== 'function') return;
    try {
      const diag = await api.get_diagnostics_summary();
      setText('diag-uptime', diag.uptime || '--');
      applyLiveMetrics(diag.live);

      const recs = Array.isArray(diag.recommendations) ? diag.recommendations : [];
      renderKvList('diag-recommendations', recs.map((r) => ({
        key: r.title || 'Status',
        value: r.detail || '',
      })));

      const procs = Array.isArray(diag.top_processes) ? diag.top_processes : [];
      renderKvList('diag-top-processes', procs.map((p) => ({
        key: p.name || 'Processo',
        value: `${p.ram_mb ?? 0} MB`,
      })));
    } catch (err) {
      setText('hub-feedback', `Erro no diagnóstico: ${err}`);
    }
  }

  async function refreshLiveMetrics() {
    if (isPollingMetrics) return;
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.get_live_metrics !== 'function') return;
    isPollingMetrics = true;
    try {
      const live = await api.get_live_metrics();
      applyLiveMetrics(live);
    } catch (_) {
      // Ignora erro transitório de polling
    } finally {
      isPollingMetrics = false;
    }
  }

  async function handleRescanPc() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.get_pc_profile !== 'function') return;
    setText('hub-feedback', 'Reescaneando hardware do computador...');
    try {
      const profile = await api.get_pc_profile(true);
      applyProfile(profile);
      await refreshDiagnostics();
      setText('hub-feedback', 'Perfil do computador atualizado com sucesso.');
    } catch (err) {
      setText('hub-feedback', `Falha ao reescanear PC: ${err}`);
    }
  }

  async function loadBootstrap() {
    if (booted) return;
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.get_bootstrap_info !== 'function') return;
    booted = true;

    try {
      const info = await api.get_bootstrap_info();
      const env = info.environment || {};

      setText('env-os', `${env.os_label || 'Windows'} (Build ${env.build || '--'})`);
      setText('env-python', env.python || '--');
      setText('env-winget', env.winget_available ? 'Disponível' : 'Indisponível');
      setText('env-data', env.data_dir || '--');

      const badge = byId('badge-privilege');
      if (badge) {
        badge.textContent = env.is_admin ? 'Modo Administrador' : 'Modo Seguro (Sem Admin)';
        badge.dataset.status = env.is_admin ? 'warn' : 'ok';
      }

      if (typeof api.get_pc_profile === 'function') {
        const isFirstRun = !(info.settings && info.settings.first_run_completed);
        const modal = byId('first-run-modal');
        const fill = byId('fr-progress-fill');
        const setFr = (pct, label) => {
          if (fill) fill.style.width = `${pct}%`;
          setText('fr-progress-pct', `${pct}%`);
          setText('fr-step-label', label);
        };
        if (isFirstRun && modal) {
          modal.hidden = false;
          setFr(20, 'Identificando Windows e edição...');
          const profile = await api.get_pc_profile(true);
          setFr(65, 'Mapeando CPU, GPU, RAM e discos...');
          applyProfile(profile);
          setFr(90, 'Iniciando diagnóstico e sensores...');
          await refreshDiagnostics();
          setFr(100, 'Tudo pronto!');
          if (typeof api.mark_first_run_completed === 'function') {
            await api.mark_first_run_completed();
          }
          window.setTimeout(() => { modal.hidden = true; }, 450);
        } else {
          const profile = await api.get_pc_profile(false);
          applyProfile(profile);
          await refreshDiagnostics();
        }
      } else {
        await refreshDiagnostics();
      }

      if (!metricsTimer) {
        metricsTimer = window.setInterval(refreshLiveMetrics, 1000);
      }
    } catch (err) {
      booted = false;
      setText('hub-feedback', `Erro ao carregar diagnóstico: ${err}`);
    }
  }

  async function handleOpenOptimizer() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.open_optimizer_window !== 'function') return;

    setText('hub-feedback', 'Solicitando permissão de Administrador (UAC)...');
    try {
      const res = await api.open_optimizer_window();
      if (res && res.ok) {
        setText('hub-feedback', 'Janela de Otimização aberta em processo separado.');
      } else {
        setText('hub-feedback', (res && res.error) || 'Não foi possível abrir a Otimização.');
      }
    } catch (err) {
      setText('hub-feedback', `Falha ao abrir Otimização: ${err}`);
    }
  }

  function switchView(viewName) {
    const views = ['home', 'cleanup', 'startup', 'postinstall'];
    for (const name of views) {
      const el = byId(`view-${name}`);
      if (el) el.hidden = name !== viewName;
      const nav = byId(`btn-nav-${name}`);
      if (nav) nav.dataset.active = String(name === viewName);
    }
    if (viewName === 'cleanup') handleCleanupScan();
    if (viewName === 'startup') handleStartupRefresh();
    if (viewName === 'postinstall' && !piLoaded) loadPostInstallBootstrap();
  }

  function renderCleanupList(data) {
    const container = byId('cleanup-list');
    if (!container) return;
    container.textContent = '';
    const items = Array.isArray(data && data.items) ? data.items : [];

    for (const item of items) {
      const row = document.createElement('div');
      row.className = 'vh-kv';

      const label = document.createElement('label');
      label.className = 'vh-check-label';

      const cb = document.createElement('input');
      cb.type = 'checkbox';
      cb.dataset.cleanupId = item.id;
      cb.checked = Boolean(item.can_clean && item.size_bytes > 0);
      cb.disabled = !item.can_clean;

      const text = document.createElement('span');
      text.textContent = item.requires_admin && !item.can_clean
        ? `${item.label} (requer Admin)`
        : item.label;

      label.appendChild(cb);
      label.appendChild(text);

      const val = document.createElement('span');
      val.className = 'vh-kv-val';
      val.textContent = `${item.size_mb ?? 0} MB (${item.file_count ?? 0} itens)`;

      row.appendChild(label);
      row.appendChild(val);
      container.appendChild(row);
    }
  }

  function getSelectedCleanupIds() {
    const container = byId('cleanup-list');
    if (!container) return [];
    const boxes = container.querySelectorAll('input[type="checkbox"][data-cleanup-id]');
    const ids = [];
    for (const box of boxes) {
      if (box.checked && !box.disabled) ids.push(box.dataset.cleanupId);
    }
    return ids;
  }

  async function handleCleanupScan() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.scan_cleanup !== 'function') return;
    setText('cleanup-feedback', 'Analisando pastas temporárias e Lixeira...');
    try {
      const data = await api.scan_cleanup();
      renderCleanupList(data);
      setText('cleanup-feedback', `Total detectado: ${data.total_mb ?? 0} MB.`);
    } catch (err) {
      setText('cleanup-feedback', `Erro na análise: ${err}`);
    }
  }

  async function handleCleanupRun(dryRun) {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.run_cleanup !== 'function') return;
    const ids = getSelectedCleanupIds();
    if (!ids.length) {
      setText('cleanup-feedback', 'Selecione ao menos uma categoria disponível para limpar.');
      return;
    }
    setText('cleanup-feedback', dryRun ? 'Simulando limpeza...' : 'Limpando arquivos selecionados...');
    try {
      const res = await api.run_cleanup(ids, Boolean(dryRun));
      if (res && res.ok) {
        const freed = Number(res.total_freed_mb ?? 0);
        const skipped = Number(res.skipped ?? 0);
        if (!dryRun && freed === 0 && skipped > 0) {
          setText('cleanup-feedback', `Nada extra pôde ser apagado agora (${skipped} arquivo(s) em uso pelo Windows ou apps abertos).`);
        } else {
          const prefix = dryRun ? 'Simulação: seria liberado' : 'Limpeza concluída: liberado';
          const skipTxt = skipped ? ` (${skipped} em uso ignorados)` : '';
          setText('cleanup-feedback', `${prefix} ${freed} MB${skipTxt}.`);
        }
        if (!dryRun) await handleCleanupScan();
      } else {
        setText('cleanup-feedback', (res && res.error) || 'Não foi possível concluir a limpeza.');
      }
    } catch (err) {
      setText('cleanup-feedback', `Erro na limpeza: ${err}`);
    }
  }

  function renderStartupList(items) {
    const container = byId('startup-list');
    if (!container) return;
    container.textContent = '';

    if (!Array.isArray(items) || !items.length) {
      renderKvList('startup-list', [{ key: 'Inicialização', value: 'Nenhum programa encontrado.' }]);
      return;
    }

    for (const item of items) {
      const row = document.createElement('div');
      row.className = 'vh-kv';

      const info = document.createElement('span');
      info.className = 'vh-kv-key';
      const srcTag = item.source_label ? ` [${item.source_label}]` : '';
      info.textContent = `${item.name}${srcTag}`;
      info.title = item.command || '';

      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = item.enabled ? 'vh-btn vh-row-btn' : 'vh-btn vh-btn-secondary vh-row-btn';
      btn.textContent = item.enabled ? 'Ativado' : 'Desativado';
      btn.disabled = !item.can_toggle;
      if (!item.can_toggle) {
        btn.title = 'Requer modo Administrador (HKLM)';
      } else {
        btn.addEventListener('click', () => handleToggleStartup(item));
      }

      row.appendChild(info);
      row.appendChild(btn);
      container.appendChild(row);
    }
  }

  async function handleScanLargeFiles() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.scan_large_files !== 'function') return;
    setText('cleanup-extra-feedback', 'Buscando arquivos grandes em Downloads...');
    try {
      const files = await api.scan_large_files(null, 200);
      if (!Array.isArray(files) || !files.length) {
        renderKvList('cleanup-extra-list', [{ key: 'Resultado', value: 'Nenhum arquivo >= 200 MB encontrado.' }]);
        setText('cleanup-extra-feedback', 'Busca concluída.');
        return;
      }
      renderKvList('cleanup-extra-list', files.map((f) => ({
        key: f.name,
        value: `${f.size_mb} MB`,
      })));
      setText('cleanup-extra-feedback', `${files.length} arquivo(s) grande(s) encontrado(s).`);
    } catch (err) {
      setText('cleanup-extra-feedback', `Erro: ${err}`);
    }
  }

  async function handleScanDuplicates() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.scan_duplicate_files !== 'function') return;
    setText('cleanup-extra-feedback', 'Comparando arquivos com hash SHA-256...');
    try {
      const groups = await api.scan_duplicate_files(null, 1);
      if (!Array.isArray(groups) || !groups.length) {
        renderKvList('cleanup-extra-list', [{ key: 'Resultado', value: 'Nenhuma duplicata encontrada em Downloads.' }]);
        setText('cleanup-extra-feedback', 'Busca concluída.');
        return;
      }
      renderKvList('cleanup-extra-list', groups.map((g) => ({
        key: `${g.files.length}x cópias (${g.sha256})`,
        value: `${g.wasted_mb} MB extras`,
      })));
      setText('cleanup-extra-feedback', `${groups.length} grupo(s) de duplicatas encontrado(s).`);
    } catch (err) {
      setText('cleanup-extra-feedback', `Erro: ${err}`);
    }
  }

  async function loadAutorunsExtra() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.list_autoruns_extra !== 'function') return;
    try {
      const entries = await api.list_autoruns_extra();
      if (!Array.isArray(entries) || !entries.length) {
        renderKvList('autoruns-extra-list', [{ key: 'Status', value: 'Nenhuma entrada extra encontrada.' }]);
        return;
      }
      renderKvList('autoruns-extra-list', entries.map((e) => ({
        key: `[${e.source}] ${e.name}`,
        value: e.value,
      })));
    } catch (_) {
      // Silencioso
    }
  }

  async function handleStartupRefresh() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.list_startup_items !== 'function') return;
    setText('startup-feedback', 'Carregando programas de inicialização...');
    try {
      const items = await api.list_startup_items();
      renderStartupList(items);
      setText('startup-feedback', `${items.length} programa(s) encontrado(s).`);
      await loadAutorunsExtra();
    } catch (err) {
      setText('startup-feedback', `Erro ao listar inicialização: ${err}`);
    }
  }

  async function handleToggleStartup(item) {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.set_startup_enabled !== 'function') return;
    const nextState = !item.enabled;
    try {
      const targetName = item.registry_name || item.name;
      const res = await api.set_startup_enabled(item.scope, targetName, nextState);
      if (res && res.ok) {
        setText('startup-feedback', `${item.name}: ${nextState ? 'ativado' : 'desativado'} na inicialização.`);
        await handleStartupRefresh();
      } else {
        setText('startup-feedback', (res && res.error) || 'Não foi possível alterar este item.');
      }
    } catch (err) {
      setText('startup-feedback', `Erro ao alterar ${item.name}: ${err}`);
    }
  }

  function switchPiSubtab(tab) {
    const isApps = tab === 'apps';
    const panelApps = byId('pi-panel-apps');
    const panelDrivers = byId('pi-panel-drivers');
    const btnApps = byId('pi-subtab-apps');
    const btnDrivers = byId('pi-subtab-drivers');
    if (panelApps) panelApps.hidden = !isApps;
    if (panelDrivers) panelDrivers.hidden = isApps;
    if (btnApps) {
      btnApps.className = isApps ? 'vh-btn vh-row-btn' : 'vh-btn vh-btn-secondary vh-row-btn';
      btnApps.dataset.active = String(isApps);
    }
    if (btnDrivers) {
      btnDrivers.className = !isApps ? 'vh-btn vh-row-btn' : 'vh-btn vh-btn-secondary vh-row-btn';
      btnDrivers.dataset.active = String(!isApps);
    }
  }

  function updatePiFeedback() {
    setText('pi-feedback', `${piSelectedIds.size} selecionado(s)`);
  }

  function openPiListsModal() {
    const modal = byId('pi-lists-modal');
    if (modal) modal.hidden = false;
    setText('pi-modal-feedback', '');
  }

  function closePiListsModal() {
    const modal = byId('pi-lists-modal');
    if (modal) modal.hidden = true;
  }

  function getFilteredPiItems() {
    const q = piSearchQuery.trim().toLowerCase();
    return piCatalog.items.filter((item) => {
      if (piActiveCategory !== 'all' && item.category !== piActiveCategory) return false;
      if (!q) return true;
      return (
        String(item.name || '').toLowerCase().includes(q)
        || String(item.description || '').toLowerCase().includes(q)
        || String(item.source || '').toLowerCase().includes(q)
      );
    });
  }

  function renderPiCategories() {
    const tabs = byId('pi-category-tabs');
    if (!tabs) return;
    tabs.textContent = '';
    const allTabs = [{ id: 'all', label: `Todas (${piCatalog.items.length})` }, ...piCatalog.categories];
    for (const cat of allTabs) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'pi-side-btn';
      btn.dataset.active = String(cat.id === piActiveCategory);
      btn.textContent = cat.label;
      btn.addEventListener('click', () => {
        piActiveCategory = cat.id;
        renderPiCategories();
        renderPiCatalog();
      });
      tabs.appendChild(btn);
    }
  }

  function getAppMonogram(name) {
    const clean = String(name || '').replace(/[^a-zA-Z0-9\s]/g, '').trim();
    if (!clean) return '?';
    const parts = clean.split(/\s+/);
    if (parts.length >= 2) return `${parts[0][0]}${parts[1][0]}`.toUpperCase();
    return clean.slice(0, 2).toUpperCase();
  }

  function renderPiCatalog() {
    const container = byId('pi-catalog-list');
    if (!container) return;
    container.textContent = '';
    const items = getFilteredPiItems();
    if (!items.length) {
      const empty = document.createElement('div');
      empty.className = 'pi-app-meta';
      empty.textContent = 'Nenhum aplicativo encontrado para o filtro atual.';
      container.appendChild(empty);
      updatePiFeedback();
      return;
    }

    for (const item of items) {
      const card = document.createElement('label');
      card.className = 'pi-app-card';
      card.dataset.selected = String(piSelectedIds.has(item.id));
      card.title = item.description || item.name;

      const cb = document.createElement('input');
      cb.type = 'checkbox';
      cb.className = 'pi-app-check';
      cb.checked = piSelectedIds.has(item.id);
      cb.addEventListener('change', () => {
        if (cb.checked) piSelectedIds.add(item.id);
        else piSelectedIds.delete(item.id);
        card.dataset.selected = String(cb.checked);
        updatePiFeedback();
      });

      const icon = document.createElement('span');
      icon.className = 'pi-app-icon';
      icon.textContent = getAppMonogram(item.name);

      const info = document.createElement('span');
      info.className = 'pi-app-info';

      const title = document.createElement('span');
      title.className = 'pi-app-name';
      title.textContent = item.name;

      const meta = document.createElement('span');
      meta.className = 'pi-app-meta';
      meta.textContent = item.install_method === 'winget' ? 'winget' : item.source;

      info.appendChild(title);
      info.appendChild(meta);
      card.appendChild(cb);
      card.appendChild(icon);
      card.appendChild(info);
      container.appendChild(card);
    }
    updatePiFeedback();
  }

  function applyPiProfile(profileId) {
    piSelectedIds.clear();
    for (const item of piCatalog.items) {
      if (Array.isArray(item.profiles) && item.profiles.includes(profileId)) {
        piSelectedIds.add(item.id);
      }
    }
    renderPiCatalog();
  }

  function renderPiSavedLists() {
    const sel = byId('pi-list-select');
    if (sel) {
      sel.textContent = '';
      const opt0 = document.createElement('option');
      opt0.value = '';
      const names = Array.isArray(piFavoritesData.list_names) ? piFavoritesData.list_names : [];
      opt0.textContent = names.length ? `Listas salvas (${names.length})...` : 'Nenhuma lista salva';
      sel.appendChild(opt0);
      for (const name of names) {
        const opt = document.createElement('option');
        opt.value = name;
        const count = Array.isArray(piFavoritesData.lists && piFavoritesData.lists[name])
          ? piFavoritesData.lists[name].length
          : 0;
        opt.textContent = `${name} (${count})`;
        sel.appendChild(opt);
      }
    }

    const sideBox = byId('pi-saved-lists');
    if (sideBox) {
      sideBox.textContent = '';
      const names = Array.isArray(piFavoritesData.list_names) ? piFavoritesData.list_names : [];
      for (const name of names) {
        const count = Array.isArray(piFavoritesData.lists && piFavoritesData.lists[name])
          ? piFavoritesData.lists[name].length
          : 0;
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'pi-side-btn';
        btn.textContent = `${name} (${count})`;
        btn.addEventListener('click', () => {
          const ids = (piFavoritesData.lists && piFavoritesData.lists[name]) || [];
          setPiSelection(ids, `Lista "${name}" carregada`);
        });
        sideBox.appendChild(btn);
      }
    }
  }

  function setPiSelection(ids, message) {
    piSelectedIds.clear();
    const valid = new Set(piCatalog.items.map((i) => i.id));
    for (const id of (Array.isArray(ids) ? ids : [])) {
      if (valid.has(id)) piSelectedIds.add(id);
    }
    renderPiCatalog();
    if (message) {
      setText('pi-modal-feedback', message);
    }
  }

  async function handlePiSaveFavorites() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.save_post_install_favorites !== 'function') return;
    const res = await api.save_post_install_favorites(Array.from(piSelectedIds));
    if (res && res.ok) {
      piFavoritesData.favorites = res.favorites || [];
      setText('pi-modal-feedback', `Favoritos salvos (${res.count} item(ns)).`);
    } else {
      setText('pi-modal-feedback', (res && res.error) || 'Não foi possível salvar os favoritos.');
    }
  }

  function handlePiLoadFavorites() {
    const favs = Array.isArray(piFavoritesData.favorites) ? piFavoritesData.favorites : [];
    if (!favs.length) {
      setText('pi-modal-feedback', 'Nenhum favorito salvo ainda.');
      openPiListsModal();
      setText('pi-modal-feedback', 'Nenhum favorito salvo ainda. Marque apps e clique em "Salvar seleção nos Favoritos".');
      return;
    }
    setPiSelection(favs, `Favoritos carregados (${favs.length} item(ns)).`);
  }

  async function handlePiSaveList() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.save_post_install_list !== 'function') return;
    const nameInput = byId('pi-list-name');
    const name = (nameInput && nameInput.value || '').trim();
    if (!name) {
      setText('pi-modal-feedback', 'Digite um nome para salvar a lista.');
      return;
    }
    const ids = Array.from(piSelectedIds);
    let res = await api.save_post_install_list(name, ids, false);
    if (res && res.exists) {
      if (!window.confirm(`Já existe uma lista chamada "${name}". Deseja sobrescrever?`)) {
        setText('pi-modal-feedback', 'Salvamento cancelado.');
        return;
      }
      res = await api.save_post_install_list(name, ids, true);
    }
    if (res && res.ok) {
      piFavoritesData.lists = piFavoritesData.lists || {};
      piFavoritesData.lists[res.name] = ids;
      piFavoritesData.list_names = res.list_names || [];
      renderPiSavedLists();
      if (nameInput) nameInput.value = '';
      setText('pi-modal-feedback', `Lista "${res.name}" salva (${res.count} item(ns)).`);
    } else {
      setText('pi-modal-feedback', (res && res.error) || 'Erro ao salvar lista.');
    }
  }

  function handlePiLoadList() {
    const sel = byId('pi-list-select');
    const name = (sel && sel.value) || '';
    if (!name) {
      setText('pi-modal-feedback', 'Escolha uma lista salva no menu.');
      return;
    }
    const ids = (piFavoritesData.lists && piFavoritesData.lists[name]) || [];
    setPiSelection(ids, `Lista "${name}" carregada (${ids.length} item(ns)).`);
  }

  async function handlePiDeleteList() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.delete_post_install_list !== 'function') return;
    const sel = byId('pi-list-select');
    const name = (sel && sel.value) || '';
    if (!name) {
      setText('pi-modal-feedback', 'Escolha uma lista salva para excluir.');
      return;
    }
    const res = await api.delete_post_install_list(name);
    if (res && res.ok) {
      if (piFavoritesData.lists) delete piFavoritesData.lists[name];
      piFavoritesData.list_names = res.list_names || [];
      renderPiSavedLists();
      setText('pi-modal-feedback', `Lista "${name}" excluída.`);
    } else {
      setText('pi-modal-feedback', (res && res.error) || 'Erro ao excluir lista.');
    }
  }

  async function handlePiExportList() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.export_post_install_list !== 'function') return;
    const nameInput = byId('pi-list-name');
    const name = ((nameInput && nameInput.value) || '').trim() || 'MinhaLista';
    const res = await api.export_post_install_list(name, Array.from(piSelectedIds));
    if (res && res.ok) {
      setText('pi-modal-feedback', `Exportada (${res.count} item(ns)) em: ${res.path}`);
    } else {
      setText('pi-modal-feedback', (res && res.error) || 'Erro ao exportar JSON.');
    }
  }

  async function handlePiImportList() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.import_post_install_list !== 'function') return;
    const res = await api.import_post_install_list();
    if (res && res.ok) {
      const ignored = Array.isArray(res.ignored) && res.ignored.length
        ? ` (${res.ignored.length} desconhecido(s) ignorado(s))`
        : '';
      setPiSelection(res.item_ids || [], `Importada "${res.name}": ${(res.item_ids || []).length} item(ns)${ignored}.`);
    } else {
      setText('pi-modal-feedback', (res && res.error) || 'Erro ao importar JSON.');
    }
  }

  async function loadPostInstallBootstrap() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.get_post_install_bootstrap !== 'function') return;
    piLoaded = true;
    try {
      const data = await api.get_post_install_bootstrap();
      const env = data.environment || {};
      const net = env.internet || {};
      const wg = env.winget || {};
      const mobo = env.motherboard || {};

      const parts = [
        net.online ? 'Internet: OK' : 'Internet: OFFLINE',
        wg.available ? `WinGet: ${wg.version || 'OK'}` : 'WinGet: indisponível',
      ];
      if (mobo.product) parts.push(`Placa-mãe: ${mobo.manufacturer || ''} ${mobo.product}`.trim());
      if (mobo.bios_version) parts.push(`BIOS: ${mobo.bios_version}`);
      setText('pi-env-status', parts.join(' • '));

      piCatalog = data.catalog || { categories: [], items: [] };
      piFavoritesData = data.favorites || { favorites: [], last_selection: [], lists: {}, list_names: [] };
      renderPiCategories();
      renderPiSavedLists();
      renderPiCatalog();
    } catch (err) {
      piLoaded = false;
      setText('pi-env-status', `Erro ao carregar catálogo Pós-Formatação: ${err}`);
    }
  }

  function bindEvents() {
    const btnOpt = byId('btn-open-optimizer');
    const btnNavOpt = byId('btn-nav-optimizer');
    const btnRescan = byId('btn-rescan-pc');
    const navHome = byId('btn-nav-home');
    const navCleanup = byId('btn-nav-cleanup');
    const navStartup = byId('btn-nav-startup');
    const navPostInstall = byId('btn-nav-postinstall');
    const btnCleanScan = byId('btn-cleanup-scan');
    const btnCleanDry = byId('btn-cleanup-dryrun');
    const btnCleanRun = byId('btn-cleanup-run');
    const btnScanLarge = byId('btn-scan-large');
    const btnScanDups = byId('btn-scan-dups');
    const btnStartRefresh = byId('btn-startup-refresh');
    const piSearch = byId('pi-search');
    const piSubApps = byId('pi-subtab-apps');
    const piSubDrivers = byId('pi-subtab-drivers');
    const piProfEss = byId('pi-prof-essential');
    const piProfGamer = byId('pi-prof-gamer');
    const piProfComp = byId('pi-prof-complete');
    const piSelectAll = byId('pi-select-all');
    const piClearAll = byId('pi-clear-all');
    const piFavSave = byId('pi-fav-save');
    const piFavLoad = byId('pi-fav-load');
    const piFavLoadModal = byId('pi-fav-load-modal');
    const piListsOpen = byId('pi-lists-open');
    const piListsClose = byId('pi-lists-close');
    const piListSave = byId('pi-list-save');
    const piListLoad = byId('pi-list-load');
    const piListDel = byId('pi-list-del');
    const piListExport = byId('pi-list-export');
    const piListImport = byId('pi-list-import');

    if (btnOpt) btnOpt.addEventListener('click', handleOpenOptimizer);
    if (btnNavOpt) btnNavOpt.addEventListener('click', handleOpenOptimizer);
    if (btnRescan) btnRescan.addEventListener('click', handleRescanPc);
    if (navHome) navHome.addEventListener('click', () => switchView('home'));
    if (navCleanup) navCleanup.addEventListener('click', () => switchView('cleanup'));
    if (navStartup) navStartup.addEventListener('click', () => switchView('startup'));
    if (navPostInstall) navPostInstall.addEventListener('click', () => switchView('postinstall'));
    if (btnCleanScan) btnCleanScan.addEventListener('click', handleCleanupScan);
    if (btnCleanDry) btnCleanDry.addEventListener('click', () => handleCleanupRun(true));
    if (btnCleanRun) btnCleanRun.addEventListener('click', () => handleCleanupRun(false));
    if (btnScanLarge) btnScanLarge.addEventListener('click', handleScanLargeFiles);
    if (btnScanDups) btnScanDups.addEventListener('click', handleScanDuplicates);
    if (btnStartRefresh) btnStartRefresh.addEventListener('click', handleStartupRefresh);
    if (piSubApps) piSubApps.addEventListener('click', () => switchPiSubtab('apps'));
    if (piSubDrivers) piSubDrivers.addEventListener('click', () => switchPiSubtab('drivers'));
    if (piSearch) {
      piSearch.addEventListener('input', () => {
        piSearchQuery = piSearch.value || '';
        renderPiCatalog();
      });
    }
    if (piProfEss) piProfEss.addEventListener('click', () => applyPiProfile('essential'));
    if (piProfGamer) piProfGamer.addEventListener('click', () => applyPiProfile('gamer'));
    if (piProfComp) piProfComp.addEventListener('click', () => applyPiProfile('complete'));
    if (piSelectAll) {
      piSelectAll.addEventListener('click', () => {
        for (const item of getFilteredPiItems()) piSelectedIds.add(item.id);
        renderPiCatalog();
      });
    }
    if (piClearAll) {
      piClearAll.addEventListener('click', () => {
        piSelectedIds.clear();
        renderPiCatalog();
      });
    }
    if (piFavSave) piFavSave.addEventListener('click', handlePiSaveFavorites);
    if (piFavLoad) piFavLoad.addEventListener('click', handlePiLoadFavorites);
    if (piFavLoadModal) piFavLoadModal.addEventListener('click', handlePiLoadFavorites);
    if (piListsOpen) piListsOpen.addEventListener('click', openPiListsModal);
    if (piListsClose) piListsClose.addEventListener('click', closePiListsModal);
    if (piListSave) piListSave.addEventListener('click', handlePiSaveList);
    if (piListLoad) piListLoad.addEventListener('click', handlePiLoadList);
    if (piListDel) piListDel.addEventListener('click', handlePiDeleteList);
    if (piListExport) piListExport.addEventListener('click', handlePiExportList);
    if (piListImport) piListImport.addEventListener('click', handlePiImportList);
  }

  if (document.readyState === 'loading') {
    window.addEventListener('DOMContentLoaded', bindEvents, { once: true });
  } else {
    bindEvents();
  }

  if (window.pywebview && window.pywebview.api) {
    loadBootstrap();
  } else {
    window.addEventListener('pywebviewready', loadBootstrap, { once: true });
  }
})();
