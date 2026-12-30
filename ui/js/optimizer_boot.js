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

  const INTEGRITY_BUTTONS = [
    { id: 'btn-sfc-verify', check: 'sfc_verify', label: 'SFC /verifyonly' },
    { id: 'btn-sfc-scannow', check: 'sfc_scannow', label: 'SFC /scannow' },
    { id: 'btn-dism-check', check: 'dism_check', label: 'DISM CheckHealth' },
    { id: 'btn-dism-scan', check: 'dism_scan', label: 'DISM ScanHealth' },
  ];

  function setIntegrityButtonsDisabled(disabled) {
    for (const item of INTEGRITY_BUTTONS) {
      const btn = byId(item.id);
      if (btn) btn.disabled = Boolean(disabled);
    }
  }

  async function handleIntegrityCheck(checkType, label) {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.run_integrity_check !== 'function') return;

    setIntegrityButtonsDisabled(true);
    setText('opt-integrity-feedback', `Executando ${label} em segundo plano (pode levar alguns minutos)...`);
    try {
      const res = await api.run_integrity_check(checkType);
      if (res && res.ok) {
        const secs = typeof res.duration_ms === 'number' ? ` (${(res.duration_ms / 1000).toFixed(1)}s)` : '';
        const out = (res.stdout || '').replace(/\s+/g, ' ').trim();
        const snippet = out ? ` — ${out.slice(0, 260)}` : '';
        setText('opt-integrity-feedback', `${label} concluído com sucesso${secs}${snippet}`);
      } else {
        const errText = (res && (res.error || res.stderr || res.stdout)) || 'Falha desconhecida.';
        setText('opt-integrity-feedback', `Erro em ${label}: ${String(errText).trim().slice(0, 260)}`);
      }
    } catch (err) {
      setText('opt-integrity-feedback', `Erro em ${label}: ${err}`);
    } finally {
      setIntegrityButtonsDisabled(false);
    }
  }

  function bindEvents() {
    const btn = byId('btn-run-dryrun');
    if (btn) btn.addEventListener('click', handleDryRun);
    for (const item of INTEGRITY_BUTTONS) {
      const el = byId(item.id);
      if (el) el.addEventListener('click', () => handleIntegrityCheck(item.check, item.label));
    }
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
