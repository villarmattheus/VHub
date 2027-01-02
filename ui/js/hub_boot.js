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
  let piSortMode = 'default';
  let piSelectedIds = new Set();
  let piInstalledIds = new Set();
  let piFavoritesData = { favorites: [], last_selection: [], lists: {}, list_names: [] };
  let piQueueTimer = null;
  let piDriversLoaded = false;
  let piUsbLoaded = false;
  let piUninstLoaded = false;
  let piUninstItems = [];
  let piUninstSearch = '';
  let piPendingUpgrades = [];
  let piPendingOfficialItems = [];
  let piOfficialOpened = false;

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
    const views = ['home', 'cleanup', 'startup', 'postinstall', 'music'];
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

  async function handleOpenMusicProvider(providerId, label) {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.open_music_provider !== 'function') return;
    setText('music-hub-feedback', `Abrindo ${label}...`);
    try {
      const res = await api.open_music_provider(providerId);
      if (res && res.ok) {
        setText('music-hub-feedback', `${label} ativo e conectado ao player inferior.`);
      } else {
        setText('music-hub-feedback', (res && res.error) || `Não foi possível abrir ${label}.`);
      }
    } catch (err) {
      setText('music-hub-feedback', `Erro ao abrir ${label}: ${err}`);
    }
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
    const isDrivers = tab === 'drivers';
    const isUsb = tab === 'usb';
    const isUninst = tab === 'uninstall';
    const panelApps = byId('pi-panel-apps');
    const panelDrivers = byId('pi-panel-drivers');
    const panelUsb = byId('pi-panel-usb');
    const panelUninst = byId('pi-panel-uninstall');
    const btnApps = byId('pi-subtab-apps');
    const btnDrivers = byId('pi-subtab-drivers');
    const btnUsb = byId('pi-subtab-usb');
    const btnUninst = byId('pi-subtab-uninstall');
    if (panelApps) panelApps.hidden = !isApps;
    if (panelDrivers) panelDrivers.hidden = !isDrivers;
    if (panelUsb) panelUsb.hidden = !isUsb;
    if (panelUninst) panelUninst.hidden = !isUninst;
    if (btnApps) {
      btnApps.className = isApps ? 'vh-btn vh-row-btn' : 'vh-btn vh-btn-secondary vh-row-btn';
      btnApps.dataset.active = String(isApps);
    }
    if (btnDrivers) {
      btnDrivers.className = isDrivers ? 'vh-btn vh-row-btn' : 'vh-btn vh-btn-secondary vh-row-btn';
      btnDrivers.dataset.active = String(isDrivers);
    }
    if (btnUsb) {
      btnUsb.className = isUsb ? 'vh-btn vh-row-btn' : 'vh-btn vh-btn-secondary vh-row-btn';
      btnUsb.dataset.active = String(isUsb);
    }
    if (btnUninst) {
      btnUninst.className = isUninst ? 'vh-btn vh-row-btn' : 'vh-btn vh-btn-secondary vh-row-btn';
      btnUninst.dataset.active = String(isUninst);
    }
    if (isDrivers && !piDriversLoaded) {
      loadDriversOverview(false);
    }
    if (isUsb && !piUsbLoaded) {
      loadUsbBootGuide();
    }
    if (isUninst && !piUninstLoaded) {
      loadInstalledPrograms();
    }
  }

  function renderInstalledPrograms() {
    const list = byId('pi-uninst-list');
    if (!list) return;
    const q = piUninstSearch.trim().toLowerCase();
    const filtered = piUninstItems.filter((p) => {
      if (!q) return true;
      return (
        String(p.name || '').toLowerCase().includes(q)
        || String(p.publisher || '').toLowerCase().includes(q)
      );
    });
    setText('pi-uninst-count', `${filtered.length} programa(s)`);
    list.textContent = '';
    if (!filtered.length) {
      const empty = document.createElement('div');
      empty.className = 'pi-app-meta';
      empty.textContent = 'Nenhum programa encontrado.';
      list.appendChild(empty);
      return;
    }

    for (const prog of filtered) {
      const row = document.createElement('div');
      row.className = 'vh-kv';

      const info = document.createElement('span');
      info.className = 'vh-kv-key';
      const meta = [prog.publisher, prog.version, prog.size_mb > 0 ? `${prog.size_mb} MB` : ''].filter(Boolean).join(' • ');
      info.textContent = meta ? `${prog.name} (${meta})` : prog.name;

      const actions = document.createElement('span');
      actions.className = 'vh-actions';

      const scanBtn = document.createElement('button');
      scanBtn.type = 'button';
      scanBtn.className = 'vh-btn vh-btn-secondary vh-row-btn';
      scanBtn.textContent = 'Sobras';
      scanBtn.addEventListener('click', () => handleScanLeftovers(prog));

      const rmBtn = document.createElement('button');
      rmBtn.type = 'button';
      rmBtn.className = 'vh-btn vh-row-btn';
      rmBtn.textContent = 'Desinstalar';
      rmBtn.addEventListener('click', () => handleUninstallProgram(prog));

      actions.appendChild(scanBtn);
      actions.appendChild(rmBtn);
      row.appendChild(info);
      row.appendChild(actions);
      list.appendChild(row);
    }
  }

  async function loadInstalledPrograms() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.list_installed_programs !== 'function') return;
    piUninstLoaded = true;
    setText('pi-uninst-feedback', 'Carregando programas instalados...');
    try {
      const items = await api.list_installed_programs();
      piUninstItems = Array.isArray(items) ? items : [];
      renderInstalledPrograms();
      setText('pi-uninst-feedback', 'Usa o desinstalador oficial do programa e permite revisar sobras antes de apagar.');
    } catch (err) {
      piUninstLoaded = false;
      setText('pi-uninst-feedback', `Erro ao listar programas: ${err}`);
    }
  }

  async function handleUninstallProgram(prog) {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.run_official_uninstaller !== 'function') return;
    setText('pi-uninst-feedback', `Abrindo desinstalador oficial de ${prog.name}...`);
    try {
      const res = await api.run_official_uninstaller(prog.id);
      if (res && res.ok) {
        setText('pi-uninst-feedback', res.message || 'Desinstalador aberto.');
      } else {
        setText('pi-uninst-feedback', (res && res.error) || 'Não foi possível abrir o desinstalador.');
      }
    } catch (err) {
      setText('pi-uninst-feedback', `Erro: ${err}`);
    }
  }

  async function handleScanLeftovers(prog) {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.scan_program_leftovers !== 'function') return;
    const modal = byId('pi-leftovers-modal');
    const list = byId('pi-lo-list');
    const delBtn = byId('pi-lo-delete');
    if (!modal || !list) return;
    setText('pi-lo-title', `Sobras — ${prog.name}`);
    setText('pi-lo-feedback', 'Analisando AppData e ProgramData...');
    list.textContent = '';
    if (delBtn) delBtn.disabled = true;
    modal.hidden = false;

    try {
      const res = await api.scan_program_leftovers(prog.name, prog.publisher || '');
      const items = Array.isArray(res && res.leftovers) ? res.leftovers : [];
      if (!items.length) {
        setText('pi-lo-feedback', (res && res.note) || 'Nenhuma pasta de sobra segura encontrada.');
        return;
      }
      for (const lo of items) {
        const row = document.createElement('div');
        row.className = 'vh-kv';
        const lbl = document.createElement('label');
        lbl.className = 'vh-check-label';
        const cb = document.createElement('input');
        cb.type = 'checkbox';
        cb.dataset.leftoverPath = lo.path;
        cb.checked = true;
        const txt = document.createElement('span');
        txt.textContent = `${lo.root}\\${lo.name} (${lo.size_mb} MB)`;
        txt.title = lo.path;
        lbl.appendChild(cb);
        lbl.appendChild(txt);
        row.appendChild(lbl);
        list.appendChild(row);
      }
      if (delBtn) delBtn.disabled = false;
      setText('pi-lo-feedback', `${items.length} pasta(s) encontrada(s). Desmarque o que quiser manter.`);
    } catch (err) {
      setText('pi-lo-feedback', `Erro na busca: ${err}`);
    }
  }

  async function handleDeleteLeftovers() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.delete_program_leftovers !== 'function') return;
    const list = byId('pi-lo-list');
    if (!list) return;
    const selected = [];
    for (const cb of list.querySelectorAll('input[type="checkbox"][data-leftover-path]')) {
      if (cb.checked) selected.push(cb.dataset.leftoverPath);
    }
    if (!selected.length) {
      setText('pi-lo-feedback', 'Selecione ao menos uma pasta.');
      return;
    }
    setText('pi-lo-feedback', 'Removendo pastas selecionadas...');
    try {
      const res = await api.delete_program_leftovers(selected);
      if (res && res.ok) {
        setText('pi-lo-feedback', `Removidas: ${res.deleted_count} • Falhas/bloqueadas: ${res.failed_count}.`);
      } else {
        setText('pi-lo-feedback', (res && res.error) || 'Não foi possível remover.');
      }
    } catch (err) {
      setText('pi-lo-feedback', `Erro ao remover: ${err}`);
    }
  }

  function closeLeftoversModal() {
    const modal = byId('pi-leftovers-modal');
    if (modal) modal.hidden = true;
  }

  async function loadUsbBootGuide() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.get_usb_boot_guide !== 'function') return;
    piUsbLoaded = true;
    try {
      const data = await api.get_usb_boot_guide();
      const boot = (data && data.boot_info) || {};
      setText('pi-usb-boot-msg', boot.message || 'Use sempre as ferramentas oficiais da Microsoft.');

      const warnBox = byId('pi-usb-warnings');
      if (warnBox) {
        warnBox.textContent = '';
        for (const w of (Array.isArray(data && data.warnings) ? data.warnings : [])) {
          const div = document.createElement('div');
          div.className = 'pi-usb-warn-item';
          div.textContent = w;
          warnBox.appendChild(div);
        }
      }

      const dlBox = byId('pi-usb-downloads');
      if (dlBox) {
        dlBox.textContent = '';
        for (const dl of (Array.isArray(data && data.downloads) ? data.downloads : [])) {
          const card = document.createElement('div');
          card.className = 'pi-drv-card';
          const title = document.createElement('div');
          title.className = 'pi-drv-name';
          title.textContent = dl.label;
          const note = document.createElement('div');
          note.className = 'pi-drv-meta';
          note.textContent = dl.note || '';
          const foot = document.createElement('div');
          foot.className = 'pi-drv-foot';
          const btn = document.createElement('button');
          btn.type = 'button';
          btn.className = dl.id === 'win11' ? 'vh-btn vh-row-btn' : 'vh-btn vh-btn-secondary vh-row-btn';
          btn.textContent = 'Abrir página Microsoft';
          btn.addEventListener('click', () => {
            if (typeof api.open_official_url === 'function') {
              api.open_official_url(dl.url);
            }
          });
          foot.appendChild(btn);
          card.appendChild(title);
          card.appendChild(note);
          card.appendChild(foot);
          dlBox.appendChild(card);
        }
      }

      const chkBox = byId('pi-usb-checklist');
      if (chkBox) {
        chkBox.textContent = '';
        for (const item of (Array.isArray(data && data.checklist) ? data.checklist : [])) {
          const row = document.createElement('div');
          row.className = 'vh-kv';
          const lbl = document.createElement('label');
          lbl.className = 'vh-check-label';
          const cb = document.createElement('input');
          cb.type = 'checkbox';
          const span = document.createElement('span');
          span.textContent = item.text;
          lbl.appendChild(cb);
          lbl.appendChild(span);
          row.appendChild(lbl);
          chkBox.appendChild(row);
        }
      }

      const stepsBox = byId('pi-usb-steps');
      if (stepsBox) {
        stepsBox.textContent = '';
        for (const s of (Array.isArray(data && data.steps) ? data.steps : [])) {
          const wrap = document.createElement('div');
          wrap.className = 'pi-usb-step';
          const t = document.createElement('div');
          t.className = 'pi-usb-step-title';
          t.textContent = `${s.step}. ${s.title}`;
          const d = document.createElement('div');
          d.className = 'pi-usb-step-detail';
          d.textContent = s.detail;
          wrap.appendChild(t);
          wrap.appendChild(d);
          stepsBox.appendChild(wrap);
        }
      }
    } catch (err) {
      piUsbLoaded = false;
      setText('pi-usb-boot-msg', `Erro ao carregar guia USB: ${err}`);
    }
  }

  async function loadDriversOverview(forceRescan) {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.get_drivers_overview !== 'function') return;
    piDriversLoaded = true;
    try {
      const data = await api.get_drivers_overview(Boolean(forceRescan));
      setText('pi-drv-note', (data && data.windows_update_note) || '');
      const list = byId('pi-drv-list');
      if (!list) return;
      list.textContent = '';

      for (const entry of (Array.isArray(data && data.entries) ? data.entries : [])) {
        const card = document.createElement('div');
        card.className = 'pi-drv-card';
        card.dataset.vendor = entry.vendor_theme || 'generic';

        const grp = document.createElement('div');
        grp.className = 'pi-drv-group';
        grp.textContent = `${entry.group} • ${(entry.vendor_theme || 'generic').toUpperCase()}`;

        const name = document.createElement('div');
        name.className = 'pi-drv-name';
        name.textContent = entry.name;

        const ver = document.createElement('div');
        ver.className = 'pi-drv-ver';
        ver.textContent = `Atual: ${entry.current_version}`;

        card.appendChild(grp);
        card.appendChild(name);
        card.appendChild(ver);

        if (entry.meta_line) {
          const meta = document.createElement('div');
          meta.className = 'pi-drv-meta';
          meta.textContent = entry.meta_line;
          card.appendChild(meta);
        }

        if (entry.warning) {
          const warn = document.createElement('div');
          warn.className = 'pi-drv-warn';
          warn.textContent = entry.warning;
          card.appendChild(warn);
        }

        const foot = document.createElement('div');
        foot.className = 'pi-drv-foot';

        if (entry.vendor_app_label) {
          const appBtn = document.createElement('button');
          appBtn.type = 'button';
          appBtn.className = 'vh-btn vh-row-btn';
          appBtn.textContent = entry.vendor_app_label;
          appBtn.addEventListener('click', () => {
            if (typeof api.open_gpu_vendor_app === 'function') {
              api.open_gpu_vendor_app(entry.vendor_theme || '');
            }
          });
          foot.appendChild(appBtn);
        }

        if (entry.official_url) {
          const btn = document.createElement('button');
          btn.type = 'button';
          btn.className = 'vh-btn vh-btn-secondary vh-row-btn';
          btn.textContent = 'Update';
          btn.addEventListener('click', () => {
            if (typeof api.open_official_url === 'function') {
              api.open_official_url(entry.official_url);
            }
          });
          foot.appendChild(btn);
        }

        card.appendChild(foot);
        list.appendChild(card);
      }
    } catch (err) {
      piDriversLoaded = false;
      setText('pi-drv-note', `Erro ao carregar drivers: ${err}`);
    }
  }

  async function handleCheckWuDrivers() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.check_windows_update_drivers !== 'function') return;
    const btn = byId('pi-wu-check');
    if (btn) btn.disabled = true;
    setText('pi-wu-feedback', 'Consultando Windows Update (pode levar alguns segundos)...');
    try {
      const res = await api.check_windows_update_drivers();
      const list = byId('pi-wu-list');
      if (!list) return;
      list.textContent = '';

      if (!res || !res.ok) {
        setText('pi-wu-feedback', (res && res.error) || 'Não foi possível consultar o Windows Update.');
        return;
      }
      const items = Array.isArray(res.drivers) ? res.drivers : [];
      if (!items.length) {
        setText('pi-wu-feedback', 'Tudo atualizado — nenhuma pendência encontrada no Windows Update.');
        return;
      }
      const adminHint = res.is_admin ? '' : ' (para instalar direto por aqui, abra como Administrador).';
      setText('pi-wu-feedback', `${items.length} atualização(ões) pendente(s) no Windows Update${adminHint}`);
      for (const drv of items) {
        const row = document.createElement('div');
        row.className = 'vh-kv';

        const left = document.createElement('span');
        left.className = 'vh-kv-key';
        const tag = drv.update_type ? `[${drv.update_type}] ` : '';
        const sizeTxt = typeof drv.size_mb === 'number' && drv.size_mb > 0 ? ` (${drv.size_mb} MB)` : '';
        left.textContent = `${tag}${drv.title || drv.model || 'Atualização'}${sizeTxt}`;

        const act = document.createElement('button');
        act.type = 'button';
        act.className = 'vh-btn vh-btn-secondary vh-row-btn';
        act.textContent = 'Instalar';
        act.addEventListener('click', () => handleInstallWuItem(drv, act));

        row.appendChild(left);
        row.appendChild(act);
        list.appendChild(row);
      }
    } catch (err) {
      setText('pi-wu-feedback', `Erro ao consultar Windows Update: ${err}`);
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  async function handleInstallWuItem(item, btn) {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.install_windows_update_item !== 'function') return;
    btn.disabled = true;
    btn.textContent = 'Instalando...';
    setText('pi-wu-feedback', `Baixando e instalando "${item.title}"...`);
    try {
      const res = await api.install_windows_update_item(item.update_id || '');
      if (res && res.ok) {
        btn.textContent = 'Instalado';
        setText('pi-wu-feedback', res.message || 'Atualização instalada com sucesso!');
      } else {
        btn.disabled = false;
        btn.textContent = 'Instalar';
        setText('pi-wu-feedback', (res && res.error) || 'Não foi possível instalar.');
      }
    } catch (err) {
      btn.disabled = false;
      btn.textContent = 'Instalar';
      setText('pi-wu-feedback', `Erro: ${err}`);
    }
  }

  async function handleOpenWuSettings() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.open_windows_update_settings !== 'function') return;
    const res = await api.open_windows_update_settings();
    if (!res || !res.ok) {
      setText('pi-wu-feedback', (res && res.error) || 'Não foi possível abrir o Windows Update.');
    }
  }

  async function handleCheckAppUpgrades() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.check_app_upgrades !== 'function') return;
    const btn = byId('pi-upg-check');
    let allBtn = byId('pi-upg-all');
    if (!allBtn && btn && btn.parentElement) {
      allBtn = document.createElement('button');
      allBtn.type = 'button';
      allBtn.id = 'pi-upg-all';
      allBtn.className = 'vh-btn vh-btn-secondary vh-row-btn';
      allBtn.hidden = true;
      allBtn.addEventListener('click', handleUpgradeAllApps);
      btn.parentElement.insertBefore(allBtn, btn);
    }
    if (btn) btn.disabled = true;
    if (allBtn) allBtn.hidden = true;
    piPendingUpgrades = [];
    setText('pi-upg-feedback', 'Consultando atualizações no WinGet oficial...');
    try {
      const res = await api.check_app_upgrades();
      const list = byId('pi-upg-list');
      if (!list) return;
      list.textContent = '';

      if (!res || !res.ok) {
        setText('pi-upg-feedback', (res && res.error) || 'Consulta indisponível no momento.');
        return;
      }
      const items = Array.isArray(res.upgrades) ? res.upgrades : [];
      if (!items.length) {
        setText('pi-upg-feedback', 'Nenhuma atualização pendente encontrada via WinGet.');
        return;
      }
      setText('pi-upg-feedback', `${items.length} atualização(ões) disponível(is).`);
      for (const upg of items) {
        const row = document.createElement('div');
        row.className = 'vh-kv';

        const left = document.createElement('span');
        left.className = 'vh-kv-key';
        left.textContent = `${upg.name} (${upg.current_version} → ${upg.available_version})`;

        const act = document.createElement('button');
        act.type = 'button';
        act.className = 'vh-btn vh-btn-secondary vh-row-btn';
        act.textContent = 'Atualizar';
        act.addEventListener('click', () => handleUpgradeSingleApp(upg, act));

        row.appendChild(left);
        row.appendChild(act);
        list.appendChild(row);
        piPendingUpgrades.push({ upg, btn: act, done: false });
      }
      if (allBtn && piPendingUpgrades.length > 0) {
        allBtn.hidden = false;
        allBtn.removeAttribute('hidden');
        allBtn.disabled = false;
        allBtn.textContent = `Atualizar todos (${piPendingUpgrades.length})`;
      }
    } catch (err) {
      setText('pi-upg-feedback', `Erro ao consultar WinGet: ${err}`);
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  async function handleUpgradeAllApps() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.upgrade_winget_app !== 'function') return;
    const allBtn = byId('pi-upg-all');
    const checkBtn = byId('pi-upg-check');
    const targets = piPendingUpgrades.filter((x) => !x.done);
    if (!targets.length) {
      setText('pi-upg-feedback', 'Todos os aplicativos listados já foram atualizados.');
      return;
    }
    if (allBtn) {
      allBtn.disabled = true;
      allBtn.textContent = 'Atualizando...';
    }
    if (checkBtn) checkBtn.disabled = true;
    let okCount = 0;
    let failCount = 0;
    for (let i = 0; i < targets.length; i += 1) {
      const entry = targets[i];
      entry.btn.disabled = true;
      entry.btn.textContent = 'Atualizando...';
      setText('pi-upg-feedback', `Atualizando ${i + 1}/${targets.length}: ${entry.upg.name}...`);
      try {
        const res = await api.upgrade_winget_app(entry.upg.id);
        if (res && res.ok) {
          entry.done = true;
          entry.btn.textContent = 'Atualizado';
          okCount += 1;
        } else {
          entry.btn.disabled = false;
          entry.btn.textContent = 'Tentar novamente';
          failCount += 1;
        }
      } catch (_) {
        entry.btn.disabled = false;
        entry.btn.textContent = 'Tentar novamente';
        failCount += 1;
      }
    }
    if (checkBtn) checkBtn.disabled = false;
    const remaining = piPendingUpgrades.filter((x) => !x.done).length;
    if (allBtn) {
      if (remaining > 0) {
        allBtn.disabled = false;
        allBtn.textContent = `Atualizar todos (${remaining})`;
      } else {
        allBtn.hidden = true;
      }
    }
    setText('pi-upg-feedback', `Concluído: ${okCount} atualizado(s) • ${failCount} falha(s).`);
  }

  async function handleUpgradeSingleApp(upg, btn) {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.upgrade_winget_app !== 'function') return;
    btn.disabled = true;
    btn.textContent = 'Atualizando...';
    try {
      const res = await api.upgrade_winget_app(upg.id);
      if (res && res.ok) {
        btn.textContent = 'Atualizado';
        setText('pi-upg-feedback', `${upg.name}: ${res.message || 'Atualização concluída!'}`);
      } else {
        btn.disabled = false;
        btn.textContent = 'Tentar novamente';
        setText('pi-upg-feedback', `${upg.name}: ${(res && res.error) || 'Falha ao atualizar.'}`);
      }
    } catch (err) {
      btn.disabled = false;
      btn.textContent = 'Tentar novamente';
      setText('pi-upg-feedback', `Erro em ${upg.name}: ${err}`);
    }
  }

  function updatePiFeedback() {
    setText('pi-feedback', `${piSelectedIds.size} selecionado(s)`);
    setText('pi-install-open', `Instalar (${piSelectedIds.size})`);
  }

  const PI_STATE_LABELS = {
    waiting: 'Aguardando',
    validating: 'Validando',
    queued: 'Na fila',
    installing: 'Instalando...',
    completed: 'Concluído',
    failed: 'Falhou',
    skipped: 'Ignorado',
    cancelled: 'Cancelado',
    requires_reboot: 'Reinício pendente',
  };

  function stopPiQueuePolling() {
    if (piQueueTimer) {
      window.clearInterval(piQueueTimer);
      piQueueTimer = null;
    }
  }

  function renderPiQueueStatus(status) {
    if (!status) return;
    const progWrap = byId('pi-queue-progress-wrap');
    const progFill = byId('pi-queue-progress-fill');
    const btnStart = byId('pi-queue-start');
    const btnCancel = byId('pi-queue-cancel');
    const btnRetry = byId('pi-queue-retry');
    const rpRow = byId('pi-queue-rp-row');

    const total = Number(status.total) || 0;
    const done = Number(status.done) || 0;
    const pct = Number(status.progress_pct) || 0;
    const running = Boolean(status.running);
    const sum = status.summary || {};

    if (progWrap) progWrap.hidden = total === 0;
    if (progFill) progFill.style.width = `${pct}%`;
    setText('pi-queue-progress-pct', `${pct}%`);
    setText('pi-queue-progress-label', running ? `Instalando (${done}/${total})...` : `Finalizado (${done}/${total})`);

    if (rpRow) rpRow.hidden = running || total > 0;
    if (btnStart) btnStart.hidden = running || total > 0;
    if (btnCancel) btnCancel.hidden = !running;
    if (btnRetry) btnRetry.hidden = running || !((sum.failed || 0) > 0 || (sum.cancelled || 0) > 0);

    const list = byId('pi-queue-list');
    if (list) {
      list.textContent = '';
      for (const item of (Array.isArray(status.items) ? status.items : [])) {
        const row = document.createElement('div');
        row.className = 'vh-kv';

        const left = document.createElement('span');
        left.className = 'vh-kv-key';
        left.textContent = item.name;
        left.title = item.message || '';

        const right = document.createElement('span');
        right.className = 'pi-q-state';
        right.dataset.state = item.state;
        right.textContent = PI_STATE_LABELS[item.state] || item.state;
        right.title = item.message || '';

        row.appendChild(left);
        row.appendChild(right);
        list.appendChild(row);
      }
    }

    const parts = [];
    if (status.restore_point && status.restore_point.requested && status.restore_point.message) {
      parts.push(status.restore_point.message);
    }
    if (!running && total > 0) {
      parts.push(`OK: ${sum.completed || 0} • Falhas: ${sum.failed || 0} • Ignorados: ${sum.skipped || 0} • Cancelados: ${sum.cancelled || 0}`);
      if (status.requires_reboot) parts.push('Reinicialização recomendada.');
    }
    if (!running && piPendingOfficialItems.length > 0 && piOfficialOpened) {
      parts.push(`Página oficial aberta: ${piPendingOfficialItems.map((i) => i.name).join(', ')}.`);
    }
    setText('pi-queue-feedback', parts.join(' | '));
  }

  async function openPendingOfficialItems() {
    if (piOfficialOpened || !piPendingOfficialItems.length) return;
    piOfficialOpened = true;
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.open_official_url !== 'function') return;
    for (const item of piPendingOfficialItems) {
      if (item.official_url) {
        await api.open_official_url(item.official_url);
      }
    }
  }

  async function pollPiQueue() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.get_post_install_queue_status !== 'function') return;
    try {
      const st = await api.get_post_install_queue_status();
      if (!st || !st.running) {
        stopPiQueuePolling();
        await openPendingOfficialItems();
        refreshPiInstalledIds();
      }
      renderPiQueueStatus(st);
    } catch (_) {
      // Silencioso durante fechamento
    }
  }

  function startPiQueuePolling() {
    stopPiQueuePolling();
    pollPiQueue();
    piQueueTimer = window.setInterval(pollPiQueue, 700);
  }

  function openPiQueueModal() {
    const modal = byId('pi-queue-modal');
    if (!modal) return;
    if (!piSelectedIds.size) {
      setText('pi-feedback', 'Marque ao menos 1 app');
      return;
    }
    const list = byId('pi-queue-list');
    if (list) {
      list.textContent = '';
      const byMap = new Map(piCatalog.items.map((i) => [i.id, i]));
      for (const id of piSelectedIds) {
        const item = byMap.get(id);
        if (!item) continue;
        const row = document.createElement('div');
        row.className = 'vh-kv';
        const k = document.createElement('span');
        k.className = 'vh-kv-key';
        k.textContent = item.name;
        const v = document.createElement('span');
        v.className = 'pi-q-state';
        v.textContent = item.install_method === 'official_url'
          ? 'Site oficial (após WinGet)'
          : (item.winget_id_candidate || 'winget');
        row.appendChild(k);
        row.appendChild(v);
        list.appendChild(row);
      }
    }
    const progWrap = byId('pi-queue-progress-wrap');
    if (progWrap) progWrap.hidden = true;
    const rpRow = byId('pi-queue-rp-row');
    if (rpRow) rpRow.hidden = false;
    const btnStart = byId('pi-queue-start');
    if (btnStart) btnStart.hidden = false;
    const btnCancel = byId('pi-queue-cancel');
    if (btnCancel) btnCancel.hidden = true;
    const btnRetry = byId('pi-queue-retry');
    if (btnRetry) btnRetry.hidden = true;
    setText('pi-queue-subtitle', `${piSelectedIds.size} aplicativo(s) prontos para instalação silenciosa via WinGet.`);
    setText('pi-queue-feedback', '');
    modal.hidden = false;
  }

  function closePiQueueModal() {
    const modal = byId('pi-queue-modal');
    if (modal) modal.hidden = true;
    stopPiQueuePolling();
  }

  async function handlePiQueueStart() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.start_post_install_queue !== 'function') return;
    const byMap = new Map(piCatalog.items.map((i) => [i.id, i]));
    const wingetIds = [];
    piPendingOfficialItems = [];
    piOfficialOpened = false;
    for (const id of piSelectedIds) {
      const item = byMap.get(id);
      if (!item) continue;
      if (item.install_method === 'official_url') {
        piPendingOfficialItems.push(item);
      } else {
        wingetIds.push(id);
      }
    }

    if (!wingetIds.length && piPendingOfficialItems.length > 0) {
      await openPendingOfficialItems();
      setText(
        'pi-queue-feedback',
        `Página oficial aberta para baixar: ${piPendingOfficialItems.map((i) => i.name).join(', ')}.`,
      );
      return;
    }

    const createRp = Boolean(byId('pi-queue-rp') && byId('pi-queue-rp').checked);
    const res = await api.start_post_install_queue(wingetIds, createRp);
    if (res && res.ok) {
      renderPiQueueStatus(res.status);
      startPiQueuePolling();
    } else {
      setText('pi-queue-feedback', (res && res.error) || 'Não foi possível iniciar a fila.');
    }
  }

  async function handlePiQueueCancel() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.cancel_post_install_queue !== 'function') return;
    const res = await api.cancel_post_install_queue();
    setText('pi-queue-feedback', (res && (res.message || res.error)) || '');
  }

  async function handlePiQueueRetry() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.retry_failed_post_install_queue !== 'function') return;
    const res = await api.retry_failed_post_install_queue();
    if (res && res.ok) {
      renderPiQueueStatus(res.status);
      startPiQueuePolling();
    } else {
      setText('pi-queue-feedback', (res && res.error) || 'Não foi possível repetir as falhas.');
    }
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

  const PI_RECOMMENDED_IDS = new Set([
    'vcredist_2015_x86',
    'vcredist_2015_x64',
    'directx_runtime',
    'dotnet_desktop_8',
    'webview2_runtime',
    'sevenzip',
    'sumatrapdf',
    'everything',
    'wiztree',
    'vlc',
    'discord',
    'steam',
    'powertoys',
    'obs_studio',
    'notepadpp',
    'amd_software',
    'nvidia_app',
    'intel_graphics_app',
  ]);

  function getFilteredPiItems() {
    const q = piSearchQuery.trim().toLowerCase();
    const list = piCatalog.items.filter((item) => {
      if (piActiveCategory === 'installed') {
        if (!piInstalledIds.has(item.id)) return false;
      } else if (piActiveCategory === 'recommended') {
        if (!PI_RECOMMENDED_IDS.has(item.id)) return false;
      } else if (piActiveCategory !== 'all' && item.category !== piActiveCategory) {
        return false;
      }
      if (!q) return true;
      return (
        String(item.name || '').toLowerCase().includes(q)
        || String(item.description || '').toLowerCase().includes(q)
        || String(item.source || '').toLowerCase().includes(q)
      );
    });
    if (piSortMode === 'az') {
      list.sort((a, b) => String(a.name || '').localeCompare(String(b.name || ''), 'pt-BR', { sensitivity: 'base' }));
    } else if (piSortMode === 'za') {
      list.sort((a, b) => String(b.name || '').localeCompare(String(a.name || ''), 'pt-BR', { sensitivity: 'base' }));
    }
    return list;
  }

  function renderPiCategories() {
    const tabs = byId('pi-category-tabs');
    if (!tabs) return;
    tabs.textContent = '';
    const recCount = piCatalog.items.filter((i) => PI_RECOMMENDED_IDS.has(i.id)).length;
    const allTabs = [
      { id: 'all', label: `Todos (${piCatalog.items.length})` },
      { id: 'installed', label: `Instalados (${piInstalledIds.size})` },
      { id: 'recommended', label: `Recomendados (${recCount})` },
      ...piCatalog.categories,
    ];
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
      const isInstalled = piInstalledIds.has(item.id);
      const card = document.createElement('label');
      card.className = 'pi-app-card';
      card.dataset.selected = String(piSelectedIds.has(item.id));
      card.dataset.installed = String(isInstalled);
      card.title = isInstalled
        ? `${item.name} — Já instalado neste PC`
        : (item.description || item.name);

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
      meta.className = isInstalled ? 'pi-app-meta pi-app-installed' : 'pi-app-meta';
      meta.textContent = isInstalled
        ? 'Instalado'
        : (item.install_method === 'winget' ? 'winget' : 'Baixar oficial');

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

  async function refreshPiInstalledIds() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.get_post_install_installed_ids !== 'function') return;
    try {
      const ids = await api.get_post_install_installed_ids();
      piInstalledIds = new Set(Array.isArray(ids) ? ids : []);
      renderPiCategories();
      renderPiCatalog();
    } catch (_) {
      // Silencioso se indisponível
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
      setText('pi-env-status', parts.join(' • '));

      piCatalog = data.catalog || { categories: [], items: [] };
      piFavoritesData = data.favorites || { favorites: [], last_selection: [], lists: {}, list_names: [] };

      // Pré-seleciona automaticamente apenas o app oficial da GPU detectada (AMD / NVIDIA / Intel)
      if (typeof api.get_drivers_overview === 'function') {
        try {
          const drv = await api.get_drivers_overview(false);
          const gpuEntry = Array.isArray(drv && drv.entries)
            ? drv.entries.find((e) => e && e.group && String(e.group).startsWith('Placa de Vídeo'))
            : null;
          const v = gpuEntry ? String(gpuEntry.vendor_theme || '').toLowerCase() : '';
          const mapVendor = { amd: 'amd_software', nvidia: 'nvidia_app', intel: 'intel_graphics_app' };
          if (mapVendor[v]) {
            piSelectedIds.add(mapVendor[v]);
          }
        } catch (_) {
          // Silencioso
        }
      }

      renderPiCategories();
      renderPiSavedLists();
      renderPiCatalog();
      refreshPiInstalledIds();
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
    const navMusic = byId('btn-nav-music');
    const btnMusicSpotify = byId('btn-music-open-spotify');
    const btnMusicYoutube = byId('btn-music-open-youtube');
    const btnMusicDeezer = byId('btn-music-open-deezer');
    const btnMusicAmazon = byId('btn-music-open-amazon');
    const btnMusicApple = byId('btn-music-open-apple');
    const btnCleanScan = byId('btn-cleanup-scan');
    const btnCleanDry = byId('btn-cleanup-dryrun');
    const btnCleanRun = byId('btn-cleanup-run');
    const btnScanLarge = byId('btn-scan-large');
    const btnScanDups = byId('btn-scan-dups');
    const btnStartRefresh = byId('btn-startup-refresh');
    const piSearch = byId('pi-search');
    const piSort = byId('pi-sort');
    const piSubApps = byId('pi-subtab-apps');
    const piSubDrivers = byId('pi-subtab-drivers');
    const piSubUninstall = byId('pi-subtab-uninstall');
    const piSubUsb = byId('pi-subtab-usb');
    const piUninstSearchInput = byId('pi-uninst-search');
    const piUninstRefresh = byId('pi-uninst-refresh');
    const piLoDelete = byId('pi-lo-delete');
    const piLoClose = byId('pi-lo-close');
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
    const piInstallOpen = byId('pi-install-open');
    const piQueueStart = byId('pi-queue-start');
    const piQueueCancel = byId('pi-queue-cancel');
    const piQueueRetry = byId('pi-queue-retry');
    const piQueueClose = byId('pi-queue-close');
    const piDrvRefresh = byId('pi-drv-refresh');
    const piWuCheck = byId('pi-wu-check');
    const piWuOpen = byId('pi-wu-open');
    const piUpgCheck = byId('pi-upg-check');
    const piUpgAll = byId('pi-upg-all');

    if (btnOpt) btnOpt.addEventListener('click', handleOpenOptimizer);
    if (btnNavOpt) btnNavOpt.addEventListener('click', handleOpenOptimizer);
    if (btnRescan) btnRescan.addEventListener('click', handleRescanPc);
    if (navHome) navHome.addEventListener('click', () => switchView('home'));
    if (navCleanup) navCleanup.addEventListener('click', () => switchView('cleanup'));
    if (navStartup) navStartup.addEventListener('click', () => switchView('startup'));
    if (navPostInstall) navPostInstall.addEventListener('click', () => switchView('postinstall'));
    if (navMusic) navMusic.addEventListener('click', () => switchView('music'));
    if (btnMusicSpotify) btnMusicSpotify.addEventListener('click', () => handleOpenMusicProvider('spotify', 'Spotify'));
    if (btnMusicYoutube) btnMusicYoutube.addEventListener('click', () => handleOpenMusicProvider('youtube', 'YouTube Music'));
    if (btnMusicDeezer) btnMusicDeezer.addEventListener('click', () => handleOpenMusicProvider('deezer', 'Deezer'));
    if (btnMusicAmazon) btnMusicAmazon.addEventListener('click', () => handleOpenMusicProvider('amazon', 'Amazon Music'));
    if (btnMusicApple) btnMusicApple.addEventListener('click', () => handleOpenMusicProvider('apple', 'Apple Music'));
    if (btnCleanScan) btnCleanScan.addEventListener('click', handleCleanupScan);
    if (btnCleanDry) btnCleanDry.addEventListener('click', () => handleCleanupRun(true));
    if (btnCleanRun) btnCleanRun.addEventListener('click', () => handleCleanupRun(false));
    if (btnScanLarge) btnScanLarge.addEventListener('click', handleScanLargeFiles);
    if (btnScanDups) btnScanDups.addEventListener('click', handleScanDuplicates);
    if (btnStartRefresh) btnStartRefresh.addEventListener('click', handleStartupRefresh);
    if (piSubApps) piSubApps.addEventListener('click', () => switchPiSubtab('apps'));
    if (piSubDrivers) piSubDrivers.addEventListener('click', () => switchPiSubtab('drivers'));
    if (piSubUninstall) piSubUninstall.addEventListener('click', () => switchPiSubtab('uninstall'));
    if (piSubUsb) piSubUsb.addEventListener('click', () => switchPiSubtab('usb'));
    if (piUninstSearchInput) {
      piUninstSearchInput.addEventListener('input', () => {
        piUninstSearch = piUninstSearchInput.value || '';
        renderInstalledPrograms();
      });
    }
    if (piUninstRefresh) piUninstRefresh.addEventListener('click', loadInstalledPrograms);
    if (piLoDelete) piLoDelete.addEventListener('click', handleDeleteLeftovers);
    if (piLoClose) piLoClose.addEventListener('click', closeLeftoversModal);
    if (piSearch) {
      piSearch.addEventListener('input', () => {
        piSearchQuery = piSearch.value || '';
        renderPiCatalog();
      });
    }
    if (piSort) {
      piSort.addEventListener('change', () => {
        piSortMode = piSort.value || 'default';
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
    if (piInstallOpen) piInstallOpen.addEventListener('click', openPiQueueModal);
    if (piQueueStart) piQueueStart.addEventListener('click', handlePiQueueStart);
    if (piQueueCancel) piQueueCancel.addEventListener('click', handlePiQueueCancel);
    if (piQueueRetry) piQueueRetry.addEventListener('click', handlePiQueueRetry);
    if (piQueueClose) piQueueClose.addEventListener('click', closePiQueueModal);
    if (piDrvRefresh) piDrvRefresh.addEventListener('click', () => loadDriversOverview(true));
    if (piWuCheck) piWuCheck.addEventListener('click', handleCheckWuDrivers);
    if (piWuOpen) piWuOpen.addEventListener('click', handleOpenWuSettings);
    if (piUpgCheck) piUpgCheck.addEventListener('click', handleCheckAppUpgrades);
    if (piUpgAll) piUpgAll.addEventListener('click', handleUpgradeAllApps);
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
