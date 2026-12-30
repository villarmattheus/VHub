(() => {
  'use strict';

  const byId = (id) => document.getElementById(id);
  let booted = false;

  function setText(id, value) {
    const el = byId(id);
    if (el) el.textContent = String(value ?? '');
  }

  async function loadOptimizerBootstrap() {
    if (booted) return;
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.get_bootstrap_info !== 'function') return;
    booted = true;

    try {
      const info = await api.get_bootstrap_info();
      const env = info.environment || {};
      const rb = info.rollback || {};

      setText('opt-os', `${env.os_label || 'Windows'} (Build ${env.build || '--'})`);
      setText('opt-dryrun', info.dry_run ? 'ATIVADO (Seguro)' : 'Desativado');
      setText('opt-entries', String(rb.total_entries ?? 0));

      const badge = byId('opt-admin-badge');
      if (badge) {
        badge.textContent = info.is_admin ? 'Administrador Ativo' : 'Sem Privilégio';
        badge.dataset.status = info.is_admin ? 'ok' : 'warn';
      }
    } catch (err) {
      booted = false;
      setText('opt-feedback', `Erro ao carregar dados: ${err}`);
    }
  }

  async function handleDryRun() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.run_dry_run_check !== 'function') return;

    setText('opt-feedback', 'Executando simulação...');
    try {
      const res = await api.run_dry_run_check();
      if (res && res.ok) {
        setText('opt-entries', String(res.total_entries ?? 0));
        setText('opt-feedback', res.message || 'Simulação concluída.');
      } else {
        setText('opt-feedback', (res && res.error) || 'Falha na simulação.');
      }
    } catch (err) {
      setText('opt-feedback', `Erro: ${err}`);
    }
  }

  function bindEvents() {
    const btn = byId('btn-run-dryrun');
    if (btn) btn.addEventListener('click', handleDryRun);
  }

  if (document.readyState === 'loading') {
    window.addEventListener('DOMContentLoaded', bindEvents, { once: true });
  } else {
    bindEvents();
  }

  if (window.pywebview && window.pywebview.api) {
    loadOptimizerBootstrap();
  } else {
    window.addEventListener('pywebviewready', loadOptimizerBootstrap, { once: true });
  }
})();
