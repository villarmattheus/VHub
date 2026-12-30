(() => {
  'use strict';

  const byId = (id) => document.getElementById(id);
  let booted = false;
  let loadedTweaks = [];
  let selectedBrowserId = 'none';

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

      await loadOptimizerPlan();
      await loadEdgeStatus();
      await loadBrowserPicker();
      await loadRollbackSessions();
      await loadManagedServices();
      await loadPowerAndStorage();
      await loadMsiDevices();
    } catch (err) {
      booted = false;
      setText('opt-feedback', `Erro ao carregar dados: ${err}`);
    }
  }

  async function loadOptimizerPlan() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.get_optimizer_plan !== 'function') return;
    try {
      const plan = await api.get_optimizer_plan('low_end');
      const tweaks = Array.isArray(plan.tweaks) ? plan.tweaks : [];
      loadedTweaks = tweaks;
      const compatible = tweaks.filter((t) => t.compatible !== false);

      setText('opt-wizard-title', `Otimização Máxima — ${plan.os_family || 'Windows'}`);
      setText(
        'opt-plan-meta',
        `Detectado automaticamente: ${plan.os_family || 'Windows'} (${plan.full_build || '--'}). Todos os ajustes compatíveis são aplicados juntos em 1 clique, com backup de reversão.`,
      );
      setText('opt-auto-count', `${compatible.length} de ${tweaks.length} ajustes compatíveis`);

      const sec = (plan.capabilities && plan.capabilities.security) || {};
      const fmtBool = (v) => (v === true ? 'Ativo' : (v === false ? 'Desativado' : '--'));
      setText(
        'opt-security-status',
        `Defender/Update: preservados • Secure Boot: ${fmtBool(sec.secure_boot)} • VBS: ${fmtBool(sec.vbs_configured)} • HVCI: ${fmtBool(sec.hvci_enabled)}`,
      );

      const summary = byId('opt-tweaks-summary');
      if (!summary) return;
      summary.textContent = '';

      for (const tweak of tweaks) {
        if (tweak.id.endsWith('disable_edge_background')) continue;
        const row = document.createElement('div');
        row.className = 'vh-kv';
        const k = document.createElement('span');
        k.className = 'vh-kv-key';
        k.textContent = tweak.name;
        k.title = tweak.blocked_reason || tweak.description || '';
        const v = document.createElement('span');
        v.className = 'vh-kv-val';
        v.textContent = tweak.compatible === false
          ? 'Bloqueado (incompatível)'
          : (tweak.is_applied === true ? 'Já ativo' : 'Será aplicado');
        row.appendChild(k);
        row.appendChild(v);
        summary.appendChild(row);
      }
    } catch (err) {
      setText('opt-apply-feedback', `Erro ao carregar plano: ${err}`);
    }
  }

  async function loadEdgeStatus() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.get_edge_status !== 'function') return;
    try {
      const st = await api.get_edge_status();
      const lbl = byId('lbl-opt-remove-edge');
      const chk = byId('chk-opt-remove-edge');
      if (!lbl || !chk) return;
      const wvTxt = st.webview2_installed ? 'WebView2 OK' : 'WebView2 ausente';
      if (st.browser_installed) {
        lbl.textContent = `Desinstalar navegador Microsoft Edge (${st.browser_version}) — mantém ${wvTxt}`;
        chk.disabled = false;
      } else {
        lbl.textContent = `Navegador Microsoft Edge já removido — ${wvTxt}`;
        chk.checked = false;
        chk.disabled = true;
      }
    } catch (_) {
      // Ignora erro transitório
    }
  }

  async function loadBrowserPicker() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.list_browsers !== 'function') return;
    const container = byId('opt-browser-picker');
    if (!container) return;
    try {
      const browsers = await api.list_browsers();
      container.textContent = '';
      for (const b of browsers) {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = b.id === selectedBrowserId
          ? 'vh-btn vh-row-btn'
          : 'vh-btn vh-btn-secondary vh-row-btn';
        btn.textContent = b.id === 'none' ? b.name : `Instalar: ${b.name}`;
        btn.addEventListener('click', () => {
          selectedBrowserId = b.id;
          loadBrowserPicker();
        });
        container.appendChild(btn);
      }
    } catch (_) {
      // Silencioso se WinGet/lista indisponível
    }
  }

  function getSelectedTweakIds() {
    const includeEdge = Boolean(byId('chk-opt-edge') && byId('chk-opt-edge').checked);
    return loadedTweaks
      .filter((t) => {
        if (t.compatible === false) return false;
        if (t.id.endsWith('disable_edge_background') && !includeEdge) return false;
        return true;
      })
      .map((t) => t.id);
  }

  async function handleApplyOptimization() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.apply_optimization !== 'function') return;
    const ids = getSelectedTweakIds();
    if (!ids.length) {
      setText('opt-apply-feedback', 'Selecione ao menos um ajuste para iniciar.');
      return;
    }
    const dryRun = Boolean(byId('chk-opt-dryrun') && byId('chk-opt-dryrun').checked);
    const createRp = Boolean(byId('chk-opt-rp') && byId('chk-opt-rp').checked);
    const btn = byId('btn-apply-opt');
    if (btn) btn.disabled = true;
    setText('opt-apply-feedback', dryRun ? 'Simulando otimização...' : 'Aplicando otimizações com backup de rollback...');
    try {
      const res = await api.apply_optimization(ids, dryRun, createRp);
      if (res) {
        setText('opt-entries', String(res.total_entries ?? 0));
        const rpTxt = res.restore_point && res.restore_point.attempted
          ? (res.restore_point.ok ? ' • Ponto de Restauração criado' : ' • Aviso: Ponto de Restauração falhou')
          : '';
        let edgeTxt = '';
        const removeEdge = Boolean(byId('chk-opt-remove-edge') && byId('chk-opt-remove-edge').checked);
        if (removeEdge && typeof api.uninstall_edge_browser === 'function') {
          setText('opt-apply-feedback', dryRun ? 'Simulando remoção do navegador Edge...' : 'Removendo navegador Microsoft Edge (mantendo WebView2)...');
          const eRes = await api.uninstall_edge_browser(dryRun);
          edgeTxt = eRes && eRes.ok
            ? (dryRun ? ' • Remoção do Edge simulada' : ' • Navegador Edge removido')
            : ` • Aviso Edge: ${(eRes && eRes.error) || 'falha'}`;
        }

        let browserTxt = '';
        if (selectedBrowserId && selectedBrowserId !== 'none' && typeof api.install_browser === 'function') {
          setText('opt-apply-feedback', 'Processando navegador selecionado via WinGet...');
          const bRes = await api.install_browser(selectedBrowserId, dryRun);
          browserTxt = bRes && bRes.ok
            ? (dryRun ? ` • Navegador simulado (${bRes.name})` : ` • Navegador instalado (${bRes.name})`)
            : ` • Aviso navegador: ${(bRes && bRes.error) || 'falha'}`;
        }

        if (res.ok) {
          const mode = res.dry_run ? 'Simulação concluída' : 'Otimização aplicada';
          setText('opt-apply-feedback', `${mode}: ${res.applied} ajuste(s) processado(s)${rpTxt}${edgeTxt}${browserTxt}.`);
          const restartBtn = byId('btn-opt-restart');
          if (restartBtn) restartBtn.hidden = Boolean(res.dry_run);
        } else {
          setText('opt-apply-feedback', res.error || `Concluído com avisos: ${res.applied} ok, ${res.failed} falha(s)${rpTxt}${edgeTxt}${browserTxt}.`);
        }
        await loadEdgeStatus();
        await loadRollbackSessions();
      }
    } catch (err) {
      setText('opt-apply-feedback', `Erro: ${err}`);
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  async function handleCreateRestorePoint() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.create_restore_point !== 'function') return;
    setText('opt-rb-feedback', 'Criando Ponto de Restauração (pode levar alguns segundos)...');
    try {
      const res = await api.create_restore_point('VHub - Ponto manual');
      if (res && res.ok) {
        setText('opt-rb-feedback', 'Ponto de Restauração criado com sucesso!');
      } else {
        setText('opt-rb-feedback', (res && (res.error || res.stderr)) || 'Não foi possível criar o Ponto de Restauração.');
      }
    } catch (err) {
      setText('opt-rb-feedback', `Erro: ${err}`);
    }
  }

  async function loadRollbackSessions() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.list_rollback_sessions !== 'function') return;
    const container = byId('opt-rb-sessions');
    if (!container) return;
    try {
      const sessions = await api.list_rollback_sessions();
      container.textContent = '';
      if (!Array.isArray(sessions) || !sessions.length) {
        const empty = document.createElement('div');
        empty.className = 'vh-kv';
        const k = document.createElement('span');
        k.className = 'vh-kv-key';
        k.textContent = 'Sessões';
        const v = document.createElement('span');
        v.className = 'vh-kv-val';
        v.textContent = 'Nenhuma alteração real pendente.';
        empty.appendChild(k);
        empty.appendChild(v);
        container.appendChild(empty);
        return;
      }
      for (const s of sessions) {
        const row = document.createElement('div');
        row.className = 'vh-kv';
        const info = document.createElement('span');
        info.className = 'vh-kv-key';
        info.textContent = `${s.session_id} (${s.count} alteração(ões))`;
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'vh-btn vh-btn-secondary vh-row-btn';
        btn.textContent = 'Reverter';
        btn.addEventListener('click', () => handleRevertSession(s.session_id));
        row.appendChild(info);
        row.appendChild(btn);
        container.appendChild(row);
      }
    } catch (err) {
      setText('opt-rb-feedback', `Erro ao listar sessões: ${err}`);
    }
  }

  async function handleRevertSession(sessionId) {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.revert_session !== 'function') return;
    setText('opt-rb-feedback', `Revertendo sessão ${sessionId}...`);
    try {
      const res = await api.revert_session(sessionId);
      if (res && res.ok) {
        setText('opt-rb-feedback', `Sessão ${sessionId} revertida (${res.reverted} restauração(ões)).`);
      } else {
        setText('opt-rb-feedback', (res && res.error) || 'Falha ao reverter sessão.');
      }
      await loadRollbackSessions();
    } catch (err) {
      setText('opt-rb-feedback', `Erro ao reverter: ${err}`);
    }
  }

  async function handleRestartComputer() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.restart_computer !== 'function') return;
    setText('opt-apply-feedback', 'Agendando reinicialização em 5 segundos...');
    try {
      const res = await api.restart_computer();
      if (!res || !res.ok) {
        setText('opt-apply-feedback', (res && res.error) || 'Não foi possível reiniciar.');
      }
    } catch (err) {
      setText('opt-apply-feedback', `Erro ao reiniciar: ${err}`);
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

  async function loadManagedServices() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.list_managed_services !== 'function') return;
    const container = byId('opt-services-list');
    if (!container) return;
    try {
      const services = await api.list_managed_services();
      container.textContent = '';
      for (const svc of services) {
        const row = document.createElement('div');
        row.className = 'vh-kv';

        const info = document.createElement('span');
        info.className = 'vh-kv-key';
        const tag = svc.classification === 'safe' ? '[Seguro]' : '[Avançado]';
        const deps = Array.isArray(svc.depend_on) && svc.depend_on.length
          ? ` | Depende de: ${svc.depend_on.join(', ')}`
          : '';
        info.textContent = `${svc.label} (${svc.name}) ${tag} — ${svc.start_label}`;
        info.title = `${svc.warning || ''}${deps}`;

        const actions = document.createElement('span');
        actions.className = 'vh-actions';
        if (!svc.exists) {
          const na = document.createElement('span');
          na.className = 'vh-kv-val';
          na.textContent = 'Ausente nesta build';
          actions.appendChild(na);
        } else {
          for (const opt of [
            { val: 2, text: 'Auto' },
            { val: 3, text: 'Manual' },
            { val: 4, text: 'Desativar' },
          ]) {
            const btn = document.createElement('button');
            btn.type = 'button';
            btn.className = svc.start_type === opt.val
              ? 'vh-btn vh-row-btn'
              : 'vh-btn vh-btn-secondary vh-row-btn';
            btn.textContent = opt.text;
            btn.addEventListener('click', () => handleSetService(svc.name, opt.val, opt.text));
            actions.appendChild(btn);
          }
        }

        row.appendChild(info);
        row.appendChild(actions);
        container.appendChild(row);
      }
      setText('opt-svc-feedback', `${services.length} serviço(s) auditado(s).`);
    } catch (err) {
      setText('opt-svc-feedback', `Erro ao listar serviços: ${err}`);
    }
  }

  async function handleSetService(serviceName, targetStart, label) {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.set_service_start_type !== 'function') return;
    const dryRun = Boolean(byId('chk-opt-dryrun') && byId('chk-opt-dryrun').checked);
    setText('opt-svc-feedback', `${dryRun ? 'Simulando' : 'Aplicando'} ${serviceName} → ${label}...`);
    try {
      const res = await api.set_service_start_type(serviceName, targetStart, dryRun);
      if (res && res.ok) {
        const mode = dryRun ? 'Simulação OK' : 'Alterado (reinicie para aplicar)';
        setText('opt-svc-feedback', `${mode}: ${serviceName} → ${label}.`);
        await loadManagedServices();
        await loadRollbackSessions();
      } else {
        setText('opt-svc-feedback', (res && res.error) || 'Não foi possível alterar este serviço.');
      }
    } catch (err) {
      setText('opt-svc-feedback', `Erro: ${err}`);
    }
  }

  async function loadPowerAndStorage() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.get_power_and_storage_status !== 'function') return;
    const infoBox = byId('opt-power-storage-info');
    const plansBox = byId('opt-power-plans');
    if (!infoBox || !plansBox) return;
    try {
      const data = await api.get_power_and_storage_status();
      const power = data.power || {};
      const hib = data.hibernation || {};
      const trim = data.trim || {};
      const pf = data.pagefile || {};

      infoBox.textContent = '';
      const rows = [
        { k: 'Tipo de PC', v: power.form_factor === 'laptop' ? 'Notebook (bateria)' : 'Desktop' },
        { k: 'Hibernação', v: hib.enabled === true ? 'Ativada' : (hib.enabled === false ? 'Desativada' : 'Indefinido') },
        { k: 'TRIM (SSD/NVMe)', v: trim.enabled === true ? 'Ativo' : (trim.enabled === false ? 'Desativado' : 'Indefinido') },
        { k: 'Pagefile', v: pf.auto_managed ? 'Automático (Recomendado)' : (Array.isArray(pf.entries) && pf.entries.length ? pf.entries.join(' | ') : 'Indefinido') },
      ];
      for (const r of rows) {
        const div = document.createElement('div');
        div.className = 'vh-kv';
        const k = document.createElement('span');
        k.className = 'vh-kv-key';
        k.textContent = r.k;
        const v = document.createElement('span');
        v.className = 'vh-kv-val';
        v.textContent = r.v;
        div.appendChild(k);
        div.appendChild(v);
        infoBox.appendChild(div);
      }

      plansBox.textContent = '';
      const plans = Array.isArray(power.plans) ? power.plans : [];
      for (const p of plans) {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = p.active ? 'vh-btn vh-row-btn' : 'vh-btn vh-btn-secondary vh-row-btn';
        btn.textContent = p.active ? `${p.name} (Ativo)` : p.name;
        btn.addEventListener('click', () => handleSetPowerPlan(p.guid, p.name));
        plansBox.appendChild(btn);
      }
    } catch (err) {
      setText('opt-ps-feedback', `Erro ao consultar energia/disco: ${err}`);
    }
  }

  async function handleSetPowerPlan(guid, name) {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.set_active_power_plan !== 'function') return;
    const dryRun = Boolean(byId('chk-opt-dryrun') && byId('chk-opt-dryrun').checked);
    setText('opt-ps-feedback', `${dryRun ? 'Simulando' : 'Ativando'} plano "${name}"...`);
    try {
      const res = await api.set_active_power_plan(guid, dryRun);
      if (res && res.ok) {
        setText('opt-ps-feedback', `${dryRun ? 'Simulação OK' : 'Plano ativado'}: ${name}.`);
        await loadPowerAndStorage();
        await loadRollbackSessions();
      } else {
        setText('opt-ps-feedback', (res && res.error) || 'Não foi possível alterar o plano.');
      }
    } catch (err) {
      setText('opt-ps-feedback', `Erro: ${err}`);
    }
  }

  async function handleRunRetrim() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.run_drive_retrim !== 'function') return;
    const dryRun = Boolean(byId('chk-opt-dryrun') && byId('chk-opt-dryrun').checked);
    setText('opt-ps-feedback', dryRun ? 'Simulando ReTRIM em C:...' : 'Executando ReTRIM seguro em C:...');
    try {
      const res = await api.run_drive_retrim('C', dryRun);
      if (res && res.ok) {
        setText('opt-ps-feedback', res.message || 'ReTRIM concluído com sucesso.');
      } else {
        setText('opt-ps-feedback', (res && (res.error || res.stderr)) || 'Falha no ReTRIM.');
      }
    } catch (err) {
      setText('opt-ps-feedback', `Erro: ${err}`);
    }
  }

  async function loadMsiDevices() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.list_msi_devices !== 'function') return;
    const container = byId('opt-msi-list');
    if (!container) return;
    try {
      const devs = await api.list_msi_devices();
      container.textContent = '';
      if (!Array.isArray(devs) || !devs.length) {
        const empty = document.createElement('div');
        empty.className = 'vh-kv';
        const k = document.createElement('span');
        k.className = 'vh-kv-key';
        k.textContent = 'Dispositivos PCI';
        const v = document.createElement('span');
        v.className = 'vh-kv-val';
        v.textContent = 'Nenhum dispositivo listado.';
        empty.appendChild(k);
        empty.appendChild(v);
        container.appendChild(empty);
        return;
      }
      for (const d of devs) {
        const row = document.createElement('div');
        row.className = 'vh-kv';
        const k = document.createElement('span');
        k.className = 'vh-kv-key';
        k.textContent = `[${d.device_class.toUpperCase()}] ${d.name}`;
        k.title = d.hw_id || '';
        const v = document.createElement('span');
        v.className = 'vh-kv-val';
        v.textContent = d.msi_enabled === true
          ? 'MSI Ativo'
          : (d.msi_enabled === false ? 'MSI Desativado' : 'Sem propriedade MSI');
        row.appendChild(k);
        row.appendChild(v);
        container.appendChild(row);
      }
    } catch (err) {
      setText('opt-ps-feedback', `Erro ao listar PCI: ${err}`);
    }
  }

  function bindEvents() {
    const btn = byId('btn-run-dryrun');
    const btnApply = byId('btn-apply-opt');
    const btnRestart = byId('btn-opt-restart');
    const btnRp = byId('btn-create-rp');
    const btnRefreshRb = byId('btn-refresh-rb');
    const btnRefreshSvc = byId('btn-refresh-svc');
    const btnRetrim = byId('btn-run-retrim');
    const btnRefreshPs = byId('btn-refresh-ps');

    if (btn) btn.addEventListener('click', handleDryRun);
    if (btnApply) btnApply.addEventListener('click', handleApplyOptimization);
    if (btnRestart) btnRestart.addEventListener('click', handleRestartComputer);
    if (btnRp) btnRp.addEventListener('click', handleCreateRestorePoint);
    if (btnRefreshRb) btnRefreshRb.addEventListener('click', loadRollbackSessions);
    if (btnRefreshSvc) btnRefreshSvc.addEventListener('click', loadManagedServices);
    if (btnRetrim) btnRetrim.addEventListener('click', handleRunRetrim);
    if (btnRefreshPs) btnRefreshPs.addEventListener('click', loadPowerAndStorage);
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
