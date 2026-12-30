(() => {
  'use strict';

  const byId = (id) => document.getElementById(id);
  let booted = false;
  let loadedTweaks = [];
  let selectedBrowserId = 'none';
  let progressTimer = null;
  let progressStartedAt = 0;

  function startProgressTimer() {
    stopProgressTimer();
    progressStartedAt = Date.now();
    progressTimer = window.setInterval(() => {
      const secs = Math.floor((Date.now() - progressStartedAt) / 1000);
      const mm = String(Math.floor(secs / 60)).padStart(2, '0');
      const ss = String(secs % 60).padStart(2, '0');
      const pctText = (byId('opt-progress-pct') && byId('opt-progress-pct').textContent) || '0%';
      const pct = Math.max(1, parseInt(pctText, 10) || 1);
      const eta = pct > 5 && pct < 100 ? Math.max(1, Math.round((secs * (100 - pct)) / pct)) : null;
      const etaTxt = eta !== null
        ? ` • est. ${String(Math.floor(eta / 60)).padStart(2, '0')}:${String(eta % 60).padStart(2, '0')}`
        : '';
      const lbl = byId('opt-progress-label');
      if (lbl) {
        const base = lbl.dataset.baseLabel || 'Executando...';
        lbl.textContent = `${base} (${mm}:${ss}${etaTxt})`;
      }
    }, 500);
  }

  function stopProgressTimer() {
    if (progressTimer) {
      window.clearInterval(progressTimer);
      progressTimer = null;
    }
  }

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
      await loadFullServicesAudit();
      await loadScheduledTasks();
      await loadAppxPackages();
      await loadPowerAndStorage();
      await loadMsiDevices();
      await loadWindowsUpdateStatus();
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
      const reinstallBtn = byId('btn-reinstall-edge');
      if (st.browser_installed) {
        lbl.textContent = `Desinstalar navegador Microsoft Edge (${st.browser_version}) — mantém ${wvTxt}`;
        chk.disabled = false;
        if (reinstallBtn) reinstallBtn.hidden = true;
      } else {
        lbl.textContent = `Navegador Microsoft Edge já removido — ${wvTxt}`;
        chk.checked = false;
        chk.disabled = true;
        if (reinstallBtn) reinstallBtn.hidden = false;
      }
    } catch (_) {
      // Ignora erro transitório
    }
  }

  function openWizard() {
    const modal = byId('opt-wizard-modal');
    const step1 = byId('opt-wizard-step-1');
    const step2 = byId('opt-wizard-step-2');
    if (step1) step1.hidden = false;
    if (step2) step2.hidden = true;
    if (modal) modal.hidden = false;
  }

  function closeWizard() {
    const modal = byId('opt-wizard-modal');
    if (modal) modal.hidden = true;
  }

  function goWizardStep(step) {
    const step1 = byId('opt-wizard-step-1');
    const step2 = byId('opt-wizard-step-2');
    if (step1) step1.hidden = step !== 1;
    if (step2) step2.hidden = step !== 2;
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
        const row = document.createElement('div');
        row.className = 'vh-kv';
        row.dataset.browserId = b.id;

        const label = document.createElement('label');
        label.className = 'vh-check-label';

        const radio = document.createElement('input');
        radio.type = 'radio';
        radio.name = 'opt-browser-choice';
        radio.value = b.id;
        radio.checked = b.id === selectedBrowserId;
        radio.addEventListener('change', () => {
          selectedBrowserId = b.id;
        });

        const text = document.createElement('span');
        text.textContent = b.name;

        label.appendChild(radio);
        label.appendChild(text);
        row.appendChild(label);
        container.appendChild(row);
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

  function setProgress(percent, label) {
    const wrap = byId('opt-progress-wrap');
    const fill = byId('opt-progress-fill');
    if (wrap) wrap.hidden = false;
    const clamped = Math.max(0, Math.min(100, Math.round(percent)));
    if (fill) fill.style.width = `${clamped}%`;
    setText('opt-progress-pct', `${clamped}%`);
    if (label) {
      const lbl = byId('opt-progress-label');
      if (lbl) lbl.dataset.baseLabel = label;
      setText('opt-progress-label', label);
    }
  }

  async function handleApplyOptimization() {
    closeWizard();
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.apply_optimization !== 'function') return;
    const ids = getSelectedTweakIds();
    if (!ids.length) {
      setText('opt-apply-feedback', 'Nenhum ajuste compatível encontrado.');
      return;
    }
    const dryRun = false;
    const createRp = Boolean(byId('chk-opt-rp') && byId('chk-opt-rp').checked);
    const btn = byId('btn-apply-opt');
    if (btn) btn.disabled = true;
    startProgressTimer();
    setProgress(8, createRp ? 'Criando Ponto de Restauração e aplicando ajustes...' : 'Aplicando ajustes de Registro...');
    setText('opt-apply-feedback', 'Executando Otimização Máxima com backup de rollback...');
    try {
      const res = await api.apply_optimization(ids, dryRun, createRp);
      setProgress(40, 'Ajustes do sistema concluídos.');
      if (res) {
        setText('opt-entries', String(res.total_entries ?? 0));
        const rpTxt = res.restore_point && res.restore_point.attempted
          ? (res.restore_point.ok ? ' • Ponto de Restauração criado' : ` • Ponto de Restauração falhou: ${(res.restore_point.error || '').slice(0, 100)}`)
          : '';

        const failedDetails = Array.isArray(res.results)
          ? res.results
              .filter((r) => !r.ok && !r.blocked)
              .map((r) => `${r.name} (${(r.errors || []).join('; ')})`)
          : [];

        let edgeTxt = '';
        const removeEdge = Boolean(byId('chk-opt-remove-edge') && byId('chk-opt-remove-edge').checked);
        if (removeEdge && typeof api.uninstall_edge_browser === 'function') {
          setProgress(55, 'Removendo navegador Microsoft Edge (mantendo WebView2)...');
          const eRes = await api.uninstall_edge_browser(dryRun);
          edgeTxt = eRes && eRes.ok
            ? ' • Navegador Edge removido'
            : ` • Aviso Edge: ${(eRes && eRes.error) || 'falha'}`;
        }

        let browserTxt = '';
        if (selectedBrowserId && selectedBrowserId !== 'none' && typeof api.install_browser === 'function') {
          setProgress(65, 'Instalando navegador selecionado via WinGet...');
          const bRes = await api.install_browser(selectedBrowserId, dryRun);
          browserTxt = bRes && bRes.ok
            ? ` • Navegador instalado (${bRes.name})`
            : ` • Aviso navegador: ${(bRes && bRes.error) || 'falha'}`;
        }

        let svcApplied = 0;
        if (typeof api.list_managed_services === 'function' && typeof api.set_service_start_type === 'function') {
          setProgress(78, 'Otimizando serviços seguros em segundo plano...');
          const allSvcs = await api.list_managed_services();
          const safeTargets = (Array.isArray(allSvcs) ? allSvcs : []).filter(
            (s) => s.exists && s.classification === 'safe' && s.recommended_start === 4 && s.start_type !== 4,
          );
          for (const svc of safeTargets) {
            const sRes = await api.set_service_start_type(svc.name, 4, dryRun);
            if (sRes && sRes.ok) svcApplied += 1;
          }
        }
        const svcTxt = svcApplied > 0 ? ` • ${svcApplied} serviço(s) desativado(s)` : '';

        let tasksDisabled = 0;
        if (typeof api.list_scheduled_tasks === 'function' && typeof api.set_scheduled_task_enabled === 'function') {
          setProgress(88, 'Desativando tarefas agendadas de telemetria...');
          const tList = await api.list_scheduled_tasks(true);
          const telTasks = (Array.isArray(tList && tList.tasks) ? tList.tasks : []).filter(
            (t) => t.classification === 'telemetry' && t.status !== 'Disabled',
          );
          for (const task of telTasks) {
            const tRes = await api.set_scheduled_task_enabled(task.name, false, dryRun);
            if (tRes && tRes.ok) tasksDisabled += 1;
          }
        }
        const taskTxt = tasksDisabled > 0 ? ` • ${tasksDisabled} tarefa(s) desativada(s)` : '';

        let hibTxt = '';
        if (typeof api.get_power_and_storage_status === 'function' && typeof api.set_hibernation === 'function') {
          setProgress(70, 'Verificando hibernação (desktop)...');
          const ps = await api.get_power_and_storage_status();
          const isDesktop = ps && ps.power && ps.power.form_factor === 'desktop';
          const hibOn = ps && ps.hibernation && ps.hibernation.enabled === true;
          if (isDesktop && hibOn) {
            const hRes = await api.set_hibernation(false, dryRun);
            if (hRes && hRes.ok) hibTxt = ' • Hibernação desativada';
          }
        }

        let deepTxt = '';
        const runDeep = Boolean(byId('chk-opt-deep') && byId('chk-opt-deep').checked);
        if (runDeep) {
          let provCount = 0;
          let featCount = 0;
          let capCount = 0;
          if (typeof api.remove_provisioned_bloatware === 'function') {
            setProgress(76, 'Removendo pacotes Appx provisionados (bloatware)...');
            const pr = await api.remove_provisioned_bloatware(false);
            provCount = Array.isArray(pr && pr.removed) ? pr.removed.length : 0;
          }
          if (typeof api.disable_legacy_features === 'function') {
            setProgress(84, 'Desativando recursos legados via DISM...');
            const fr = await api.disable_legacy_features(false);
            featCount = Array.isArray(fr && fr.disabled) ? fr.disabled.length : 0;
          }
          if (typeof api.remove_legacy_capabilities === 'function') {
            setProgress(90, 'Removendo Capabilities legadas via DISM...');
            const cr = await api.remove_legacy_capabilities(false);
            capCount = Array.isArray(cr && cr.removed) ? cr.removed.length : 0;
          }
          if (typeof api.run_component_cleanup === 'function') {
            setProgress(94, 'Executando limpeza profunda WinSxS (pode levar alguns minutos)...');
            await api.run_component_cleanup(false);
          }
          deepTxt = ` • Profundo: ${provCount} Appx, ${featCount} feature(s), ${capCount} cap(s)`;
        }

        setProgress(100, 'Otimização Máxima concluída!');
        if (res.ok) {
          setText('opt-apply-feedback', `Otimização aplicada: ${res.applied} ajuste(s) processado(s)${svcTxt}${taskTxt}${hibTxt}${deepTxt}${rpTxt}${edgeTxt}${browserTxt}.`);
          const restartBtn = byId('btn-opt-restart');
          if (restartBtn) restartBtn.hidden = false;
        } else {
          const detailTxt = failedDetails.length ? ` | Falhas: ${failedDetails.join(' | ')}` : '';
          setText('opt-apply-feedback', `${res.error || `Concluído com avisos: ${res.applied} ok, ${res.failed} falha(s)`}${svcTxt}${taskTxt}${hibTxt}${deepTxt}${rpTxt}${edgeTxt}${browserTxt}${detailTxt}`);
          const restartBtn = byId('btn-opt-restart');
          if (restartBtn) restartBtn.hidden = false;
        }
        await loadOptimizerPlan();
        await loadEdgeStatus();
        await loadManagedServices();
        await loadScheduledTasks();
        await loadPowerAndStorage();
        await loadRollbackSessions();
        await loadRollbackSessions();
      }
    } catch (err) {
      setText('opt-apply-feedback', `Erro: ${err}`);
    } finally {
      stopProgressTimer();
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

  async function loadFullServicesAudit() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.run_full_services_audit !== 'function') return;
    const container = byId('opt-svc-audit-summary');
    if (!container) return;
    try {
      const res = await api.run_full_services_audit(false);
      const s = (res && res.summary) || {};
      const c = s.categories || {};
      container.textContent = '';
      const rows = [
        { k: 'Total Win32 / Drivers separados', v: `${s.total_services ?? 0} / ${s.drivers_skipped ?? 0}` },
        { k: 'A (Essencial) • B (Importante) • C (Opcional)', v: `${c.A_essential ?? 0} • ${c.B_important ?? 0} • ${c.C_optional ?? 0}` },
        { k: 'D (Dispensável) • E (Terceiros) • F (Desconhecido)', v: `${c.D_dispensable ?? 0} • ${c.E_third_party ?? 0} • ${c.F_unknown ?? 0}` },
        { k: 'Com gatilho (TriggerInfo) • Com dependências', v: `${s.with_trigger_start ?? 0} • ${s.with_dependencies ?? 0}` },
      ];
      for (const r of rows) {
        const row = document.createElement('div');
        row.className = 'vh-kv';
        const k = document.createElement('span');
        k.className = 'vh-kv-key';
        k.textContent = r.k;
        const v = document.createElement('span');
        v.className = 'vh-kv-val';
        v.textContent = r.v;
        row.appendChild(k);
        row.appendChild(v);
        container.appendChild(row);
      }
    } catch (_) {
      // Silencioso se indisponível
    }
  }

  async function loadScheduledTasks() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.list_scheduled_tasks !== 'function') return;
    const container = byId('opt-tasks-list');
    if (!container) return;
    try {
      const res = await api.list_scheduled_tasks(true);
      const tasks = Array.isArray(res && res.tasks) ? res.tasks : [];
      container.textContent = '';
      if (!tasks.length) {
        setText('opt-tasks-feedback', 'Nenhuma tarefa de telemetria ativa listada.');
        return;
      }
      for (const t of tasks.filter((x) => x.classification === 'telemetry')) {
        const row = document.createElement('div');
        row.className = 'vh-kv';
        const info = document.createElement('span');
        info.className = 'vh-kv-key';
        info.textContent = `${t.name} (${t.status})`;
        const actions = document.createElement('span');
        actions.className = 'vh-actions';
        for (const act of [
          { en: false, label: 'Desativar' },
          { en: true, label: 'Ativar' },
        ]) {
          const btn = document.createElement('button');
          btn.type = 'button';
          btn.className = 'vh-btn vh-btn-secondary vh-row-btn';
          btn.textContent = act.label;
          btn.addEventListener('click', () => handleSetTask(t.name, act.en));
          actions.appendChild(btn);
        }
        row.appendChild(info);
        row.appendChild(actions);
        container.appendChild(row);
      }
      const telCount = (res.summary && res.summary.telemetry) || 0;
      setText('opt-tasks-feedback', `${telCount} tarefa(s) de telemetria encontrada(s).`);
    } catch (err) {
      setText('opt-tasks-feedback', `Erro ao listar tarefas: ${err}`);
    }
  }

  async function handleSetTask(taskName, enabled) {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.set_scheduled_task_enabled !== 'function') return;
    const dryRun = Boolean(byId('chk-opt-dryrun') && byId('chk-opt-dryrun').checked);
    try {
      const res = await api.set_scheduled_task_enabled(taskName, enabled, dryRun);
      if (res && res.ok) {
        setText('opt-tasks-feedback', `${dryRun ? 'Simulação OK' : 'Alterado'}: ${taskName} → ${enabled ? 'Ativada' : 'Desativada'}.`);
        if (!dryRun) await loadScheduledTasks();
      } else {
        setText('opt-tasks-feedback', (res && res.error) || 'Não foi possível alterar a tarefa.');
      }
    } catch (err) {
      setText('opt-tasks-feedback', `Erro: ${err}`);
    }
  }

  async function loadAppxPackages() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.list_appx_packages !== 'function') return;
    const container = byId('opt-appx-list');
    if (!container) return;
    try {
      const res = await api.list_appx_packages();
      const pkgs = Array.isArray(res && res.packages) ? res.packages : [];
      const candidates = pkgs.filter((p) => p.classification === 'candidate');
      container.textContent = '';
      if (!candidates.length) {
        const s = res.summary || {};
        setText('opt-appx-feedback', `Nenhum app candidato restante (${s.protected ?? 0} protegidos mantidos).`);
        return;
      }
      for (const p of candidates) {
        const row = document.createElement('div');
        row.className = 'vh-kv';
        const info = document.createElement('span');
        info.className = 'vh-kv-key';
        info.textContent = p.name;
        info.title = p.package_full_name;
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'vh-btn vh-btn-secondary vh-row-btn';
        btn.textContent = 'Remover';
        btn.addEventListener('click', () => handleRemoveAppx(p.package_full_name, p.name));
        row.appendChild(info);
        row.appendChild(btn);
        container.appendChild(row);
      }
      setText('opt-appx-feedback', `${candidates.length} app(s) candidato(s) seguro(s) encontrado(s).`);
    } catch (err) {
      setText('opt-appx-feedback', `Erro ao listar apps: ${err}`);
    }
  }

  async function handleRemoveAppx(fullName, displayName) {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.remove_appx_package !== 'function') return;
    const dryRun = Boolean(byId('chk-opt-dryrun') && byId('chk-opt-dryrun').checked);
    try {
      const res = await api.remove_appx_package(fullName, dryRun);
      if (res && res.ok) {
        setText('opt-appx-feedback', dryRun ? `Simulação OK: removeria ${displayName}.` : `Removido: ${displayName}.`);
        if (!dryRun) await loadAppxPackages();
      } else {
        setText('opt-appx-feedback', (res && res.error) || 'Não foi possível remover este app.');
      }
    } catch (err) {
      setText('opt-appx-feedback', `Erro: ${err}`);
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
        v.className = 'vh-actions';
        const statusTxt = document.createElement('span');
        statusTxt.className = 'vh-kv-val';
        statusTxt.textContent = d.msi_enabled === true
          ? 'MSI Ativo'
          : (d.msi_enabled === false ? 'MSI Desativado' : 'Sem propriedade MSI');
        v.appendChild(statusTxt);
        if (d.msi_property_present) {
          const toggle = document.createElement('button');
          toggle.type = 'button';
          toggle.className = 'vh-btn vh-btn-secondary vh-row-btn';
          toggle.textContent = d.msi_enabled ? 'Desativar MSI' : 'Ativar MSI';
          toggle.addEventListener('click', () => handleToggleMsi(d));
          v.appendChild(toggle);
        }
        row.appendChild(k);
        row.appendChild(v);
        container.appendChild(row);
      }
    } catch (err) {
      setText('opt-ps-feedback', `Erro ao listar PCI: ${err}`);
    }
  }

  async function handleReinstallEdge() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.reinstall_edge_browser !== 'function') return;
    setText('opt-rb-feedback', 'Reinstalando navegador Microsoft Edge via WinGet...');
    try {
      const res = await api.reinstall_edge_browser(false);
      setText('opt-rb-feedback', res && res.ok ? 'Microsoft Edge reinstalado!' : ((res && res.error) || 'Falha ao reinstalar Edge.'));
      await loadEdgeStatus();
    } catch (err) {
      setText('opt-rb-feedback', `Erro: ${err}`);
    }
  }

  async function handleExportAudit() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.export_audit_report !== 'function') return;
    try {
      const res = await api.export_audit_report();
      setText('opt-rb-feedback', res && res.ok ? `Relatório salvo em: ${res.path}` : 'Não foi possível exportar o relatório.');
    } catch (err) {
      setText('opt-rb-feedback', `Erro ao exportar: ${err}`);
    }
  }

  async function handleToggleMsi(dev) {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.set_msi_supported !== 'function') return;
    try {
      const res = await api.set_msi_supported(dev.hw_id, dev.instance_id, !dev.msi_enabled);
      setText(
        'opt-ps-feedback',
        res && res.ok ? `MSI atualizado para ${dev.name} (reinicie para aplicar).` : ((res && res.error) || 'Falha ao alterar MSI.'),
      );
      await loadMsiDevices();
      await loadRollbackSessions();
    } catch (err) {
      setText('opt-ps-feedback', `Erro MSI: ${err}`);
    }
  }

  async function loadWindowsUpdateStatus() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.get_windows_update_pause_status !== 'function') return;
    try {
      const st = await api.get_windows_update_pause_status();
      setText('opt-wu-status', st && st.paused ? `Windows Update: pausado até ${st.expiry}` : 'Windows Update: ativo (padrão)');
    } catch (_) {
      // Silencioso
    }
  }

  async function handlePauseUpdates() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.pause_windows_updates !== 'function') return;
    const res = await api.pause_windows_updates(35);
    setText('opt-rb-feedback', res && res.ok ? `Updates pausados até ${res.expiry}.` : ((res && res.error) || 'Falha ao pausar updates.'));
    await loadWindowsUpdateStatus();
  }

  async function handleResumeUpdates() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.resume_windows_updates !== 'function') return;
    const res = await api.resume_windows_updates();
    setText('opt-rb-feedback', res && res.ok ? 'Windows Update retomado.' : ((res && res.error) || 'Falha ao retomar updates.'));
    await loadWindowsUpdateStatus();
  }

  async function handleExportPreset() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.export_preset_json !== 'function') return;
    const preset = {
      schema_version: 1,
      disable_edge_bg: Boolean(byId('chk-opt-edge') && byId('chk-opt-edge').checked),
      remove_edge: Boolean(byId('chk-opt-remove-edge') && byId('chk-opt-remove-edge').checked),
      deep_cleanup: Boolean(byId('chk-opt-deep') && byId('chk-opt-deep').checked),
      create_restore_point: Boolean(byId('chk-opt-rp') && byId('chk-opt-rp').checked),
      browser_id: selectedBrowserId,
    };
    const res = await api.export_preset_json(preset);
    setText('opt-rb-feedback', res && res.ok ? `Preset salvo em: ${res.path}` : 'Falha ao exportar preset.');
  }

  async function handleImportPreset() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || typeof api.import_preset_json !== 'function') return;
    const res = await api.import_preset_json();
    if (res && res.ok && res.preset) {
      const p = res.preset;
      if (byId('chk-opt-edge') && typeof p.disable_edge_bg === 'boolean') byId('chk-opt-edge').checked = p.disable_edge_bg;
      if (byId('chk-opt-remove-edge') && typeof p.remove_edge === 'boolean' && !byId('chk-opt-remove-edge').disabled) byId('chk-opt-remove-edge').checked = p.remove_edge;
      if (byId('chk-opt-deep') && typeof p.deep_cleanup === 'boolean') byId('chk-opt-deep').checked = p.deep_cleanup;
      if (byId('chk-opt-rp') && typeof p.create_restore_point === 'boolean') byId('chk-opt-rp').checked = p.create_restore_point;
      if (typeof p.browser_id === 'string') {
        selectedBrowserId = p.browser_id;
        await loadBrowserPicker();
      }
      setText('opt-rb-feedback', `Preset importado de: ${res.path}`);
    } else {
      setText('opt-rb-feedback', (res && res.error) || 'Nenhum preset encontrado.');
    }
  }

  function bindEvents() {
    const btnApply = byId('btn-apply-opt');
    const btnWizCancel = byId('btn-wiz-cancel');
    const btnWizNext = byId('btn-wiz-next');
    const btnWizBack = byId('btn-wiz-back');
    const btnWizConfirm = byId('btn-wiz-confirm');
    const btnRestart = byId('btn-opt-restart');
    const btnRp = byId('btn-create-rp');
    const btnRefreshRb = byId('btn-refresh-rb');
    const btnReinstallEdge = byId('btn-reinstall-edge');
    const btnExportAudit = byId('btn-export-audit');
    const btnExportPreset = byId('btn-export-preset');
    const btnImportPreset = byId('btn-import-preset');
    const btnWuPause = byId('btn-wu-pause');
    const btnWuResume = byId('btn-wu-resume');
    const btnRefreshSvc = byId('btn-refresh-svc');
    const btnRetrim = byId('btn-run-retrim');
    const btnRefreshPs = byId('btn-refresh-ps');

    if (btnApply) btnApply.addEventListener('click', openWizard);
    if (btnWizCancel) btnWizCancel.addEventListener('click', closeWizard);
    if (btnWizNext) btnWizNext.addEventListener('click', () => goWizardStep(2));
    if (btnWizBack) btnWizBack.addEventListener('click', () => goWizardStep(1));
    if (btnWizConfirm) btnWizConfirm.addEventListener('click', handleApplyOptimization);
    if (btnRestart) btnRestart.addEventListener('click', handleRestartComputer);
    if (btnRp) btnRp.addEventListener('click', handleCreateRestorePoint);
    if (btnRefreshRb) btnRefreshRb.addEventListener('click', loadRollbackSessions);
    if (btnReinstallEdge) btnReinstallEdge.addEventListener('click', handleReinstallEdge);
    if (btnExportAudit) btnExportAudit.addEventListener('click', handleExportAudit);
    if (btnExportPreset) btnExportPreset.addEventListener('click', handleExportPreset);
    if (btnImportPreset) btnImportPreset.addEventListener('click', handleImportPreset);
    if (btnWuPause) btnWuPause.addEventListener('click', handlePauseUpdates);
    if (btnWuResume) btnWuResume.addEventListener('click', handleResumeUpdates);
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
