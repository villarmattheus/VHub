"""Limpeza profunda do Windows (Appx Provisionados, Features/Capabilities DISM e WinSxS).

Executa 100% nativo e silencioso dentro do VHub (sem AME Wizard e sem shell=True),
protegendo sempre Microsoft Store, WebView2 Runtime, Frameworks, Gaming Services e Security.
"""

from __future__ import annotations

import json
import logging
import sys
from typing import Any

from core.privileges import is_admin
from modules.system_actions import run_powershell_silent, run_silent

logger = logging.getLogger("vhub.optimizer.deep_cleanup")

_PROTECTED_SUBSTRINGS = (
    "windowsstore",
    "storepurchaseapp",
    "desktopappinstaller",
    "webview2",
    "windowsappruntime",
    "vclibs",
    "net.native",
    "ui.xaml",
    "sechealthui",
    "windowsdefender",
    "gamingservices",
    "identityprovider",
    "aad.brokerplugin",
    "shellexperiencehost",
    "startmenuexperiencehost",
)

_BLOAT_CANDIDATES = (
    "clipchamp",
    "microsoftsolitairecollection",
    "bingnews",
    "bingweather",
    "feedbackhub",
    "gethelp",
    "getstarted",
    "people",
    "windowsmaps",
    "mixedreality",
    "powerautomate",
    "todos",
    "stickynotes",
    "yourphone",
    "officehub",
    "devhome",
    "copilot",
)

LEGACY_FEATURES_TO_DISABLE: tuple[str, ...] = (
    "Printing-XPSServices-Features",
    "WorkFolders-Client",
    "Printing-Foundation-InternetPrinting-Client",
    "FaxServicesClientPackage",
    "MicrosoftWindowsPowerShellV2Root",
)

LEGACY_CAPABILITIES_TO_REMOVE: tuple[str, ...] = (
    "App.StepsRecorder~~~~0.0.1.0",
    "Browser.InternetExplorer~~~~0.0.11.0",
    "MathRecognizer~~~~0.0.1.0",
    "Microsoft.Windows.WordPad~~~~0.0.1.0",
)


def _is_safe_bloat_candidate(display_name: str) -> bool:
    low = (display_name or "").lower()
    if not low or any(p in low for p in _PROTECTED_SUBSTRINGS):
        return False
    return any(c in low for c in _BLOAT_CANDIDATES)


def remove_provisioned_bloatware(dry_run: bool = False) -> dict[str, Any]:
    """Remove pacotes Appx provisionados (debloat para todos os usuários)."""
    if sys.platform != "win32":
        return {"ok": False, "removed": [], "skipped": 0, "error": "Disponível apenas no Windows."}
    if not dry_run and not is_admin():
        return {"ok": False, "removed": [], "skipped": 0, "error": "Exige privilégio de Administrador."}

    res = run_powershell_silent(
        "Get-AppxProvisionedPackage -Online | Select-Object DisplayName,PackageName | ConvertTo-Json -Compress",
        timeout=30.0,
    )
    if not res.ok or not res.stdout:
        return {"ok": True, "removed": [], "failed": [], "skipped": 0, "note": "Nenhum pacote listado."}

    try:
        raw = json.loads(res.stdout)
    except json.JSONDecodeError as exc:
        return {"ok": False, "removed": [], "failed": [], "error": str(exc)}

    rows = raw if isinstance(raw, list) else ([raw] if isinstance(raw, dict) else [])
    removed: list[str] = []
    failed: list[str] = []
    skipped = 0

    for row in rows:
        disp = str(row.get("DisplayName") or "").strip()
        pkg = str(row.get("PackageName") or "").strip()
        if not pkg or not _is_safe_bloat_candidate(disp):
            skipped += 1
            continue
        if dry_run:
            removed.append(disp)
            continue
        safe_pkg = pkg.replace("'", "''")
        rem = run_powershell_silent(
            f"Remove-AppxProvisionedPackage -Online -PackageName '{safe_pkg}' -ErrorAction Stop | Out-Null",
            timeout=60.0,
        )
        if rem.ok:
            removed.append(disp)
        else:
            failed.append(disp)

    return {
        "ok": len(failed) == 0,
        "dry_run": bool(dry_run),
        "removed": removed,
        "failed": failed,
        "skipped": skipped,
    }


def disable_legacy_features(dry_run: bool = False) -> dict[str, Any]:
    """Desativa recursos legados dispensáveis do Windows via DISM."""
    if sys.platform != "win32":
        return {"ok": False, "disabled": [], "error": "Disponível apenas no Windows."}
    if not dry_run and not is_admin():
        return {"ok": False, "disabled": [], "error": "Exige privilégio de Administrador."}

    disabled: list[str] = []
    skipped: list[str] = []
    failed: list[str] = []

    for feat in LEGACY_FEATURES_TO_DISABLE:
        if dry_run:
            disabled.append(feat)
            continue
        check = run_silent(["dism.exe", "/Online", "/Get-FeatureInfo", f"/FeatureName:{feat}"], timeout=30.0)
        if not check.ok or "State : Enabled" not in check.stdout and "Estado : Habilitado" not in check.stdout:
            skipped.append(feat)
            continue
        res = run_silent(
            ["dism.exe", "/Online", "/Disable-Feature", f"/FeatureName:{feat}", "/NoRestart"],
            timeout=120.0,
        )
        if res.ok or res.returncode == 3010:
            disabled.append(feat)
        else:
            failed.append(feat)

    return {
        "ok": len(failed) == 0,
        "dry_run": bool(dry_run),
        "disabled": disabled,
        "skipped": skipped,
        "failed": failed,
    }


def remove_legacy_capabilities(dry_run: bool = False) -> dict[str, Any]:
    """Remove Capabilities legadas opcionais (Steps Recorder, IE legado, MathRecognizer, WordPad)."""
    if sys.platform != "win32":
        return {"ok": False, "removed": [], "error": "Disponível apenas no Windows."}
    if not dry_run and not is_admin():
        return {"ok": False, "removed": [], "error": "Exige privilégio de Administrador."}

    removed: list[str] = []
    skipped: list[str] = []
    failed: list[str] = []

    for cap in LEGACY_CAPABILITIES_TO_REMOVE:
        if dry_run:
            removed.append(cap)
            continue
        info = run_silent(["dism.exe", "/Online", "/Get-CapabilityInfo", f"/CapabilityName:{cap}"], timeout=30.0)
        if not info.ok or ("Installed" not in info.stdout and "Instalado" not in info.stdout):
            skipped.append(cap)
            continue
        res = run_silent(
            ["dism.exe", "/Online", "/Remove-Capability", f"/CapabilityName:{cap}"],
            timeout=180.0,
        )
        if res.ok or res.returncode == 3010:
            removed.append(cap)
        else:
            failed.append(cap)

    return {
        "ok": len(failed) == 0,
        "dry_run": bool(dry_run),
        "removed": removed,
        "skipped": skipped,
        "failed": failed,
    }


def run_component_cleanup(dry_run: bool = False) -> dict[str, Any]:
    """Executa DISM StartComponentCleanup para limpar componentes antigos do WinSxS."""
    if sys.platform != "win32":
        return {"ok": False, "error": "Disponível apenas no Windows."}
    if dry_run:
        return {"ok": True, "dry_run": True, "message": "Simulação: DISM StartComponentCleanup"}
    if not is_admin():
        return {"ok": False, "error": "Exige privilégio de Administrador."}
    res = run_silent(
        ["dism.exe", "/Online", "/Cleanup-Image", "/StartComponentCleanup"],
        timeout=600.0,
    )
    return res.to_dict()
