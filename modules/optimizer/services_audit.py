"""Auditoria Completa de Serviços do Windows (Categorias A–F).

Enumera TODOS os serviços em HKLM\\SYSTEM\\CurrentControlSet\\Services, separa
serviços Win32 de drivers de kernel, detecta gatilhos (TriggerInfo), dependências
e classifica cada serviço individualmente em:
  A — Essencial (nunca desativar automaticamente)
  B — Importante (preservar por padrão)
  C — Opcional (depende de recurso/uso)
  D — Dispensável no perfil atual
  E — Terceiros (fora de \\Windows\\System32 ou SysWOW64)
  F — Desconhecido (nunca desativar automaticamente)
"""

from __future__ import annotations

import logging
import sys
from typing import Any

if sys.platform == "win32":
    import winreg

logger = logging.getLogger("vhub.optimizer.services_audit")

_BASE_KEY = r"SYSTEM\CurrentControlSet\Services"

_START_LABELS: dict[int, str] = {
    0: "Boot",
    1: "System",
    2: "Automático",
    3: "Manual",
    4: "Desativado",
}

_CAT_A_ESSENTIAL = {
    "rpcss", "rpceptmapper", "dcomlaunch", "lsm", "samss", "gpsvc", "plugplay",
    "power", "profsvc", "staterepository", "coremessagingregistrar", "systemeventsbroker",
    "brokerinfrastructure", "timebrokersvc", "eventlog", "cryptsvc", "wscsvc",
    "windefend", "mpssvc", "bfe", "dhcp", "dnscache", "nsi", "netman",
    "audiosrv", "audioendpointbuilder", "mmcss", "themes", "usermanager", "schedule",
    "keyiso", "vaultsvc", "ngcsvc", "ngcctnrsvc", "winmgmt", "appinfo",
}

_CAT_B_IMPORTANT = {
    "wuauserv", "usosvc", "waasmedicsvc", "bits", "dosvc", "trustedinstaller",
    "msiserver", "wsearch", "sysmain", "shellhwdetection", "wlansvc", "wcmsvc",
    "netprofm", "nlasvc", "hidserv", "devquerybroker", "deviceassociationservice",
    "deviceinstall", "appreadiness", "appxsvc", "clipsvc", "licensemanager",
    "storageservice", "sens", "lanmanworkstation", "lanmanserver",
}

_CAT_C_OPTIONAL = {
    "spooler", "bthserv", "btagservice", "bluetoothuserservice", "xboxgipsvc",
    "xblauthmanager", "xblgamesave", "xboxnetapisvc", "gamingservices", "gamingservicesnet",
    "wersvc", "dps", "wdiservicehost", "wdisystemhost", "pcasvc", "fax",
    "wpnservice", "cdpusersvc", "phonesvc", "sensorservice", "lfsvc",
    "frameserver", "wbiosrvc", "hvhost", "vmms", "vmcompute", "lxssmanager",
    "termservice", "icssvc",
}

_CAT_D_DISPENSABLE = {
    "diagtrack", "dmwappushservice", "retaildemo", "mapsbroker", "trkwks",
    "remoteregistry", "walletservice", "wisvc", "diagnosticshub.standardcollector.service",
}


def _classify_service(name: str, image_path: str) -> str:
    low = name.lower()
    if low in _CAT_A_ESSENTIAL:
        return "A"
    if low in _CAT_B_IMPORTANT:
        return "B"
    if low in _CAT_C_OPTIONAL:
        return "C"
    if low in _CAT_D_DISPENSABLE:
        return "D"

    img_low = image_path.lower().replace("%systemroot%", r"c:\windows")
    if img_low and (r"\windows\system32" not in img_low and r"\windows\syswow64" not in img_low and r"\windows\\" not in img_low):
        return "E"
    return "F"


def _has_trigger_info(sub_key: Any) -> bool:
    try:
        with winreg.OpenKey(sub_key, "TriggerInfo", 0, winreg.KEY_READ):
            return True
    except OSError:
        return False


def run_full_services_audit(include_drivers: bool = False) -> dict[str, Any]:
    """Audita todos os serviços Win32 presentes na máquina e gera estatísticas A–F."""
    if sys.platform != "win32":
        return {"ok": False, "services": [], "summary": {}}

    services: list[dict[str, Any]] = []
    drivers_skipped = 0
    counts = {c: 0 for c in ("A", "B", "C", "D", "E", "F")}
    with_triggers = 0
    with_deps = 0
    manual_candidates = 0

    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, _BASE_KEY, 0, winreg.KEY_READ) as base:
            idx = 0
            while True:
                try:
                    svc_name = winreg.EnumKey(base, idx)
                    idx += 1
                except OSError:
                    break
                try:
                    with winreg.OpenKey(base, svc_name, 0, winreg.KEY_READ) as sk:
                        svc_type = None
                        try:
                            tv, _ = winreg.QueryValueEx(sk, "Type")
                            if isinstance(tv, int):
                                svc_type = tv
                        except OSError:
                            continue

                        # Win32 own/share process = 0x10 / 0x20. Drivers = 0x01 / 0x02.
                        is_win32 = bool(svc_type is not None and (svc_type & 0x30))
                        if not is_win32:
                            drivers_skipped += 1
                            if not include_drivers:
                                continue

                        start_type = None
                        try:
                            sv, _ = winreg.QueryValueEx(sk, "Start")
                            if isinstance(sv, int):
                                start_type = sv
                        except OSError:
                            pass

                        display_name = svc_name
                        try:
                            dn, _ = winreg.QueryValueEx(sk, "DisplayName")
                            raw_dn = str(dn or "").strip()
                            if raw_dn and not raw_dn.startswith("@"):
                                display_name = raw_dn
                        except OSError:
                            pass

                        image_path = ""
                        try:
                            ip, _ = winreg.QueryValueEx(sk, "ImagePath")
                            image_path = str(ip or "").strip()
                        except OSError:
                            pass

                        delayed = False
                        try:
                            dv, _ = winreg.QueryValueEx(sk, "DelayedAutostart")
                            delayed = bool(dv)
                        except OSError:
                            pass

                        depends: list[str] = []
                        try:
                            dp, _ = winreg.QueryValueEx(sk, "DependOnService")
                            if isinstance(dp, list):
                                depends = [str(d) for d in dp if d]
                        except OSError:
                            pass

                        has_trigger = _has_trigger_info(sk)
                        category = _classify_service(svc_name, image_path)

                        counts[category] += 1
                        if has_trigger:
                            with_triggers += 1
                        if depends:
                            with_deps += 1
                        if category == "C" and start_type == 2:
                            manual_candidates += 1

                        services.append(
                            {
                                "name": svc_name,
                                "display_name": display_name,
                                "category": category,
                                "is_driver": not is_win32,
                                "start_type": start_type,
                                "start_label": _START_LABELS.get(start_type, "Desconhecido") if isinstance(start_type, int) else "Indefinido",
                                "delayed_auto": delayed,
                                "trigger_start": has_trigger,
                                "depend_on": depends,
                                "image_path": image_path,
                            }
                        )
                except OSError:
                    continue
    except OSError as exc:
        logger.warning("Erro na auditoria de serviços: %s", exc)
        return {"ok": False, "error": str(exc), "services": [], "summary": {}}

    services.sort(key=lambda s: (s["category"], s["name"].lower()))
    return {
        "ok": True,
        "summary": {
            "total_services": len(services),
            "drivers_skipped": drivers_skipped,
            "categories": {
                "A_essential": counts["A"],
                "B_important": counts["B"],
                "C_optional": counts["C"],
                "D_dispensable": counts["D"],
                "E_third_party": counts["E"],
                "F_unknown": counts["F"],
            },
            "with_trigger_start": with_triggers,
            "with_dependencies": with_deps,
            "manual_candidates": manual_candidates,
        },
        "services": services,
    }
