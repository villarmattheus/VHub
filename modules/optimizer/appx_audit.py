"""Auditoria de aplicativos UWP / Appx instalados (protegendo componentes essenciais)."""

from __future__ import annotations

import json
import logging
import sys
from typing import Any

from modules.system_actions import run_powershell_silent

logger = logging.getLogger("vhub.optimizer.appx_audit")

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

_DEBLOAT_CANDIDATES = (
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


def _classify_appx(name: str, is_framework: bool) -> str:
    if is_framework:
        return "protected_framework"
    low = name.lower()
    if any(p in low for p in _PROTECTED_SUBSTRINGS):
        return "protected"
    if any(c in low for c in _DEBLOAT_CANDIDATES):
        return "candidate"
    return "keep"


def list_appx_packages() -> dict[str, Any]:
    """Inventaria pacotes Appx do usuário atual (somente leitura)."""
    if sys.platform != "win32":
        return {"ok": False, "packages": [], "summary": {}}

    script = (
        "Get-AppxPackage | Select-Object Name,PackageFullName,Publisher,IsFramework,NonRemovable "
        "| ConvertTo-Json -Compress"
    )
    res = run_powershell_silent(script, timeout=20.0)
    if not res.ok or not res.stdout:
        return {"ok": False, "error": res.error or res.stderr, "packages": [], "summary": {}}

    try:
        raw = json.loads(res.stdout)
    except json.JSONDecodeError as exc:
        return {"ok": False, "error": str(exc), "packages": [], "summary": {}}

    rows = raw if isinstance(raw, list) else ([raw] if isinstance(raw, dict) else [])
    packages: list[dict[str, Any]] = []
    for row in rows:
        name = str(row.get("Name") or "").strip()
        if not name:
            continue
        is_fw = bool(row.get("IsFramework"))
        non_rem = bool(row.get("NonRemovable"))
        cls = "protected" if non_rem else _classify_appx(name, is_fw)
        packages.append(
            {
                "name": name,
                "package_full_name": str(row.get("PackageFullName") or ""),
                "is_framework": is_fw,
                "non_removable": non_rem,
                "classification": cls,
                "removable": cls == "candidate",
                "reinstallable_via_store": cls == "candidate",
            }
        )

    packages.sort(key=lambda p: (p["classification"] != "candidate", p["name"].lower()))
    return {
        "ok": True,
        "summary": {
            "total": len(packages),
            "candidates": sum(1 for p in packages if p["classification"] == "candidate"),
            "protected": sum(1 for p in packages if p["classification"].startswith("protected")),
        },
        "packages": packages,
    }
