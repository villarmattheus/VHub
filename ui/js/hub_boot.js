(() => {
  'use strict';

  const byId = (id) => document.getElementById(id);
  let booted = false;

  function setText(id, value) {
    const el = byId(id);
    if (el) el.textContent = String(value ?? '');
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
    if (btnOpt) btnOpt.addEventListener('click', handleOpenOptimizer);
    if (btnNavOpt) btnNavOpt.addEventListener('click', handleOpenOptimizer);
    if (btnSkin) btnSkin.addEventListener('click', handleTogglePlayerSkin);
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
