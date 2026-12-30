(() => {
  'use strict';

  const byId = (id) => document.getElementById(id);
  let booted = false;
  let metricsTimer = null;
  let isPollingMetrics = false;
  let cachedGpuMeta = 'Detectando...';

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
      ? ` • ${live.cpu_temp_c}°C`
      : ' • --°C';
    setText('hw-cpu-pct', `${cpuPct}%${cpuTemp}`);

    const gpuPct = live.gpu_percent !== null && live.gpu_percent !== undefined
      ? `${live.gpu_percent}%`
      : '--%';
    const gpuTemp = live.gpu_temp_c !== null && live.gpu_temp_c !== undefined
      ? ` • ${live.gpu_temp_c}°C`
      : ' • --°C';
    setText('hw-gpu-pct', `${gpuPct}${gpuTemp}`);
    if (cachedGpuMeta) setText('hw-gpu-name', cachedGpuMeta);

    const ramUsed = typeof live.ram_used_gb === 'number' ? live.ram_used_gb.toFixed(2) : (live.ram_used_gb ?? '--');
    const ramTotal = typeof live.ram_total_gb === 'number' ? live.ram_total_gb.toFixed(2) : (live.ram_total_gb ?? '--');
    setText('hw-ram-pct', `${live.ram_percent ?? '--'}%`);
    setText('hw-ram-meta', `${ramUsed} / ${ramTotal} GB`);

    const disks = Array.isArray(live.disks) ? live.disks : [];
    const primary = disks.find((d) => String(d.mountpoint || '').toUpperCase().startsWith('C:')) || disks[0];
    if (primary) {
      setText('hw-ssd-pct', `${primary.percent ?? '--'}%`);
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
        const profile = await api.get_pc_profile(false);
        applyProfile(profile);
      }
      await refreshDiagnostics();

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

  function handleTogglePlayerSkin() {
    const dock = byId('media-dock');
    if (!dock) return;
    const next = dock.dataset.provider === 'spotify' ? 'default' : 'spotify';
    dock.dataset.provider = next;
    setText('player-skin-label', `Skin ativa: ${next}`);
  }

  function bindEvents() {
    const btnOpt = byId('btn-open-optimizer');
    const btnNavOpt = byId('btn-nav-optimizer');
    const btnSkin = byId('btn-test-player-skin');
    const btnRescan = byId('btn-rescan-pc');
    if (btnOpt) btnOpt.addEventListener('click', handleOpenOptimizer);
    if (btnNavOpt) btnNavOpt.addEventListener('click', handleOpenOptimizer);
    if (btnSkin) btnSkin.addEventListener('click', handleTogglePlayerSkin);
    if (btnRescan) btnRescan.addEventListener('click', handleRescanPc);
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
