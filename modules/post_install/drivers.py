"""Central de Drivers e Atualizações (Fase 6 — Etapa 7).

Regras absolutas:
- Nunca inventa versões disponíveis de drivers. Quando não há confirmação oficial
  confiável, retorna 'Verificar no site oficial' (UpdateStatus.CHECK_OFFICIAL_SITE).
- Nunca atualiza BIOS automaticamente (apenas identifica e avisa).
- Separa claramente atualizações de programas (WinGet) de drivers de hardware.
- Já inclui `vendor_theme` ('amd', 'intel', 'nvidia', etc.) para a futura passada visual.
"""

from __future__ import annotations

import json
import logging
import os
import re
import subprocess
from typing import Any
from urllib.parse import quote_plus

from core.environment import check_winget_available
from core.privileges import is_admin
from modules.post_install.contracts import UpdateStatus
from modules.post_install.environment_check import (
    detect_hardware_drivers_summary,
    detect_motherboard_and_bios,
)
from modules.post_install.winget_client import CREATE_NO_WINDOW, is_valid_winget_id
from modules.scanner import get_or_scan_pc_profile

logger = logging.getLogger("vhub.post_install.drivers")

_VENDOR_URLS: dict[str, str] = {
    "amd": "https://www.amd.com/en/support/download/drivers.html",
    "nvidia": "https://www.nvidia.com/pt-br/drivers/",
    "intel": "https://www.intel.com/content/www/us/en/support/detect.html",
    "gigabyte": "https://www.gigabyte.com/Support",
    "asus": "https://www.asus.com/support/",
    "msi": "https://www.msi.com/support",
    "asrock": "https://www.asrock.com/support/",
    "dell": "https://www.dell.com/support/home/",
    "lenovo": "https://pcsupport.lenovo.com/",
    "hp": "https://support.hp.com/",
    "acer": "https://www.acer.com/support",
    "realtek": "https://www.realtek.com/Download/Index?cate_id=193",
}


def _detect_vendor(text: str) -> str:
    low = (text or "").lower()
    if "amd" in low or "radeon" in low or "ryzen" in low:
        return "amd"
    if "nvidia" in low or "geforce" in low or "rtx" in low or "gtx" in low:
        return "nvidia"
    if "intel" in low or "core(" in low or "arc " in low:
        return "intel"
    for key in ("gigabyte", "asus", "msi", "asrock", "dell", "lenovo", "hp", "acer", "realtek"):
        if key in low:
            return key
    return "generic"


def _get_gpu_friendly_version(gpu_name: str, fallback: str) -> str:
    """Lê a versão amigável do driver (ex.: AMD Adrenalin 26.12.1) no Registro."""
    try:
        import winreg

        base = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
        target = (gpu_name or "").strip().lower()
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base) as root:
            idx = 0
            while True:
                try:
                    sub = winreg.EnumKey(root, idx)
                    idx += 1
                except OSError:
                    break
                if not sub.isdigit():
                    continue
                try:
                    with winreg.OpenKey(root, sub) as k:
                        desc, _ = winreg.QueryValueEx(k, "DriverDesc")
                        if target and target not in str(desc).lower():
                            continue
                        for key_name in ("RadeonSoftwareVersion",):
                            try:
                                ver, _ = winreg.QueryValueEx(k, key_name)
                                if isinstance(ver, str) and ver.strip():
                                    return ver.strip()
                            except OSError:
                                pass
                except OSError:
                    continue
    except Exception:
        pass
    return fallback


def _get_amd_update_metadata() -> dict[str, Any]:
    """Lê metadados reais locais do AMD Software: Adrenalin Edition (somente leitura)."""
    info: dict[str, Any] = {
        "last_check": "",
        "auto_update": None,
    }
    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE,
            r"SOFTWARE\AMD\AMDInstallManager\CheckForUpdates",
        ) as k:
            try:
                raw, _ = winreg.QueryValueEx(k, "LastUpdateCheck")
                if isinstance(raw, str) and raw.strip():
                    # Formata ISO '2026-12-30T09:32:40' → '30/12/2026 09:32'
                    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})", raw.strip())
                    if m:
                        info["last_check"] = f"{m.group(3)}/{m.group(2)}/{m.group(1)} {m.group(4)}:{m.group(5)}"
                    else:
                        info["last_check"] = raw.strip()
            except OSError:
                pass
        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE,
            r"SOFTWARE\AMD\AMDInstallManager\AutoUpdate",
        ) as k:
            try:
                keep, _ = winreg.QueryValueEx(k, "KeepUpToDate")
                info["auto_update"] = bool(int(keep))
            except (OSError, ValueError, TypeError):
                pass
    except Exception:
        pass
    return info


_GPU_APP_CANDIDATES: dict[str, tuple[str, list[str]]] = {
    "amd": (
        "AMD Software",
        [
            r"C:\Program Files\AMD\CNext\CNext\RadeonSoftware.exe",
            r"C:\Program Files\AMD\CIM\Bin64\RadeonSoftware.exe",
        ],
    ),
    "nvidia": (
        "NVIDIA App",
        [
            r"C:\Program Files\NVIDIA Corporation\NVIDIA app\CEF\NVIDIA app.exe",
            r"C:\Program Files\NVIDIA Corporation\NVIDIA GeForce Experience\NVIDIA GeForce Experience.exe",
        ],
    ),
    "intel": (
        "Intel Software",
        [
            r"C:\Program Files\Intel\Intel Graphics Software\IntelGraphicsSoftware.exe",
            r"C:\Program Files (x86)\Intel\Driver and Support Assistant\DSATray.exe",
        ],
    ),
}


def _find_gpu_vendor_app(vendor: str) -> tuple[str, str]:
    """Retorna (label_do_botao, caminho_executavel) se o app oficial existir."""
    entry = _GPU_APP_CANDIDATES.get(vendor)
    if not entry:
        return "", ""
    label, paths = entry
    for exe in paths:
        if os.path.isfile(exe):
            return label, exe
    return label, ""


def open_gpu_vendor_app(vendor: str) -> dict[str, Any]:
    """Abre o aplicativo oficial da GPU instalada (AMD Software, NVIDIA App ou Intel)."""
    clean_vendor = (vendor or "").strip().lower()
    label, exe_path = _find_gpu_vendor_app(clean_vendor)
    if not exe_path:
        return {
            "ok": False,
            "error": f"Aplicativo oficial ({clean_vendor.upper()}) não encontrado neste computador. Use o botão 'Site oficial'.",
        }
    try:
        subprocess.Popen([exe_path], creationflags=CREATE_NO_WINDOW)
        return {"ok": True, "app": label, "path": exe_path}
    except Exception as exc:
        return {"ok": False, "error": f"Não foi possível abrir {label}: {exc}"}


def _build_gpu_guide_line(vendor: str, gpu_name: str, amd_meta: dict[str, Any] | None = None) -> str:
    """Gera dica curta em português para ajudar usuários leigos no site oficial."""
    parts: list[str] = []
    if vendor == "amd":
        if amd_meta and amd_meta.get("last_check"):
            parts.append(f"Última verificação: {amd_meta['last_check']}")
        if amd_meta and amd_meta.get("auto_update") is True:
            parts.append("Auto-Update ativo")
        elif amd_meta and amd_meta.get("auto_update") is False:
            parts.append("Auto-Update desativado")
        m = re.search(r"RX\s*(\d)\d{3}(?:\s*(?:XT|XTX|GRE|M))?", gpu_name or "", flags=re.IGNORECASE)
        if m:
            series = f"RX {m.group(1)}000"
            model = re.sub(r"\s+", " ", m.group(0)).upper()
            parts.append(f"No site: Auto-Detect ou Graphics → Radeon RX → {series} → {model}")
        else:
            parts.append("No site: use o instalador Auto-Detect and Install")
    elif vendor == "nvidia":
        parts.append("Dica: use o NVIDIA App oficial para atualizar automaticamente")
    elif vendor == "intel":
        parts.append("Dica: use o Intel Driver & Support Assistant (detecção automática)")
    return " • ".join(parts)


def _build_model_support_url(vendor: str, model: str, kind: str) -> str:
    """Retorna a página oficial permanente de Downloads e Drivers (sem URLs quebradas 404)."""
    if kind in ("gpu", "cpu"):
        if vendor == "amd":
            if kind == "gpu":
                m = re.search(r"RX\s*(\d)\d{3}(?:\s*(?:XT|XTX|GRE))?", model or "", flags=re.IGNORECASE)
                if m:
                    series = f"radeon-rx-{m.group(1)}000-series"
                    slug = "amd-radeon-" + re.sub(r"\s+", "-", m.group(0).strip().lower())
                    return f"https://www.amd.com/en/support/downloads/drivers.html/graphics/radeon-rx/{series}/{slug}.html"
            return "https://www.amd.com/en/support/download/drivers.html"
        if vendor == "nvidia":
            return "https://www.nvidia.com/pt-br/drivers/"
        if vendor == "intel":
            if kind == "gpu":
                return "https://www.intel.com.br/content/www/br/pt/download/785597/intel-arc-graphics-windows.html"
            return "https://www.intel.com.br/content/www/br/pt/download-center/home.html"
        return _VENDOR_URLS.get(vendor, "https://support.microsoft.com/windows")

    if kind == "motherboard":
        clean_model = re.sub(r"\s+", " ", (model or "")).strip()
        q = quote_plus(clean_model) if clean_model else ""
        if vendor == "gigabyte" and q:
            return f"https://www.gigabyte.com/Search?kw={q}"
        if vendor == "asus":
            return "https://www.asus.com/support/download-center/"
        if vendor == "msi":
            return "https://www.msi.com/support"
        if vendor == "asrock":
            return "https://www.asrock.com/support/index.asp"

    return _VENDOR_URLS.get(vendor, "https://support.microsoft.com/windows")


def get_drivers_overview(force_rescan: bool = False) -> dict[str, Any]:
    """Reúne hardware detectado e links oficiais (sem inventar versões novas)."""
    profile = get_or_scan_pc_profile(force_rescan=bool(force_rescan))
    mobo = detect_motherboard_and_bios()
    hw_summary = detect_hardware_drivers_summary()

    entries: list[dict[str, Any]] = []

    # 1. GPU(s) — prioridade máxima
    gpus = profile.get("gpus") if isinstance(profile.get("gpus"), list) else []
    if gpus:
        for idx, gpu in enumerate(gpus):
            if not isinstance(gpu, dict):
                continue
            g_name = str(gpu.get("name") or f"GPU #{idx + 1}")
            g_vendor = _detect_vendor(f"{gpu.get('vendor') or ''} {g_name}")
            raw_ver = str(gpu.get("driver_version") or "Versão não informada")
            g_ver = _get_gpu_friendly_version(g_name, raw_ver)
            app_label, app_exe = _find_gpu_vendor_app(g_vendor)
            amd_meta = _get_amd_update_metadata() if g_vendor == "amd" else None
            extra_note = _build_gpu_guide_line(g_vendor, g_name, amd_meta=amd_meta)
            entries.append(
                {
                    "id": f"gpu_{idx}",
                    "group": "Placa de Vídeo (GPU)",
                    "name": g_name,
                    "vendor_theme": g_vendor,
                    "current_version": g_ver,
                    "meta_line": extra_note,
                    "available_version": "—",
                    "status": UpdateStatus.CHECK_OFFICIAL_SITE.value,
                    "official_url": _build_model_support_url(g_vendor, g_name, "gpu"),
                    "vendor_app_label": app_label if app_exe else "",
                    "warning": "",
                }
            )
    else:
        entries.append(
            {
                "id": "gpu_none",
                "group": "Placa de Vídeo (GPU)",
                "name": "GPU não identificada",
                "vendor_theme": "generic",
                "current_version": "—",
                "meta_line": "",
                "available_version": "—",
                "status": UpdateStatus.DEVICE_NOT_IDENTIFIED.value,
                "official_url": "",
                "vendor_app_label": "",
                "warning": "",
            }
        )

    # 2. CPU / Chipset
    cpu = profile.get("cpu") or {}
    cpu_name = str(cpu.get("name") or "Processador não identificado")
    cpu_vendor = _detect_vendor(cpu_name)
    entries.append(
        {
            "id": "cpu_chipset",
            "group": "CPU / Chipset",
            "name": cpu_name,
            "vendor_theme": cpu_vendor,
            "current_version": "Chipset / sistema",
            "meta_line": "Drivers oficiais de chipset e processador",
            "available_version": "—",
            "status": UpdateStatus.CHECK_OFFICIAL_SITE.value,
            "official_url": _build_model_support_url(cpu_vendor, cpu_name, "cpu"),
            "vendor_app_label": "",
            "warning": "",
        }
    )

    # 3. Placa-mãe unificada (agrupa Rede, Áudio e Bluetooth; BIOS oculta da UI)
    mobo_man = str(mobo.get("manufacturer") or "").strip()
    mobo_prod = str(mobo.get("product") or "").strip()
    mobo_name = f"{mobo_man} {mobo_prod}".strip() or "Placa-mãe não identificada"
    mobo_vendor = _detect_vendor(mobo_name)
    net_raw = hw_summary.get("network")
    aud_raw = hw_summary.get("audio")
    bt_raw = hw_summary.get("bluetooth")
    net_count = len(net_raw) if isinstance(net_raw, list) else int((net_raw or {}).get("count") or 0)
    aud_count = len(aud_raw) if isinstance(aud_raw, list) else int((aud_raw or {}).get("count") or 0)
    bt_count = len(bt_raw) if isinstance(bt_raw, list) else int((bt_raw or {}).get("count") or 0)
    entries.append(
        {
            "id": "motherboard_support",
            "group": "Placa-mãe (Rede, Áudio e BT)",
            "name": mobo_name,
            "vendor_theme": mobo_vendor,
            "current_version": f"{net_count} rede • {aud_count} áudio • {bt_count} Bluetooth",
            "meta_line": "Atualizações de rede, áudio, Bluetooth e chipset da placa",
            "available_version": "—",
            "status": UpdateStatus.CHECK_OFFICIAL_SITE.value,
            "official_url": _build_model_support_url(mobo_vendor, mobo_prod or mobo_name, "motherboard"),
            "vendor_app_label": "",
            "warning": "",
        }
    )

    return {
        "ok": True,
        "windows_update_note": "Links oficiais direcionados para o modelo exato do seu hardware.",
        "entries": entries,
    }


def check_winget_upgrades(timeout: int = 35) -> dict[str, Any]:
    """Consulta atualizações disponíveis para aplicativos instalados via WinGet."""
    if not check_winget_available():
        return {
            "ok": False,
            "status": UpdateStatus.QUERY_UNAVAILABLE.value,
            "error": "WinGet não está disponível neste computador.",
            "upgrades": [],
        }

    try:
        proc = subprocess.run(
            [
                "winget",
                "upgrade",
                "--source",
                "winget",
                "--accept-source-agreements",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            creationflags=CREATE_NO_WINDOW,
        )
    except Exception as exc:
        return {
            "ok": False,
            "status": UpdateStatus.QUERY_UNAVAILABLE.value,
            "error": f"Falha ao consultar WinGet: {exc}",
            "upgrades": [],
        }

    lines = (proc.stdout or "").splitlines()
    sep_idx = -1
    for i, line in enumerate(lines):
        if line.strip().startswith("---") and len(line.strip()) >= 10:
            sep_idx = i
            break

    if sep_idx == -1:
        return {
            "ok": True,
            "status": UpdateStatus.UP_TO_DATE.value,
            "upgrades": [],
        }

    header = lines[sep_idx - 1] if sep_idx > 0 else ""

    def _find_col(text: str, candidates: tuple[str, ...]) -> int:
        low = text.lower()
        for c in candidates:
            pos = low.find(c.lower())
            if pos >= 0:
                return pos
        return -1

    id_pos = _find_col(header, ("Id", "ID"))
    ver_pos = _find_col(header, ("Version", "Versão", "Versao"))
    avail_pos = _find_col(header, ("Available", "Disponível", "Disponivel"))
    if id_pos < 0 or ver_pos < 0 or avail_pos < 0:
        upgrades: list[dict[str, str]] = []
        for line in lines[sep_idx + 1 :]:
            s = line.strip()
            if not s or "upgrades available" in s.lower() or "atualiza" in s.lower() or "include-unknown" in s.lower():
                continue
            parts = re.split(r"\s{2,}", s)
            if len(parts) >= 4 and is_valid_winget_id(parts[1]):
                upgrades.append(
                    {
                        "name": parts[0].strip(),
                        "id": parts[1].strip(),
                        "current_version": parts[2].strip(),
                        "available_version": parts[3].strip(),
                        "source": "winget",
                    }
                )
        return {"ok": True, "status": UpdateStatus.UPDATE_AVAILABLE.value if upgrades else UpdateStatus.UP_TO_DATE.value, "upgrades": upgrades}

    upgrades = []
    for line in lines[sep_idx + 1 :]:
        s = line.strip()
        low = s.lower()
        if (
            not s
            or len(line) < avail_pos
            or "upgrades available" in low
            or "atualizações disponíveis" in low
            or "atualizacoes disponiveis" in low
            or "include-unknown" in low
            or "números de versão" in low
        ):
            continue
        name = line[:id_pos].strip()
        pkg_id = line[id_pos:ver_pos].strip().split()[0] if line[id_pos:ver_pos].strip() else ""
        cur_ver = line[ver_pos:avail_pos].strip()
        rest = line[avail_pos:].strip().split()
        avail_ver = rest[0] if rest else ""
        if pkg_id and "." in pkg_id and is_valid_winget_id(pkg_id):
            upgrades.append(
                {
                    "name": name or pkg_id,
                    "id": pkg_id,
                    "current_version": cur_ver or "—",
                    "available_version": avail_ver or "—",
                    "source": "winget",
                }
            )

    return {
        "ok": True,
        "status": UpdateStatus.UPDATE_AVAILABLE.value if upgrades else UpdateStatus.UP_TO_DATE.value,
        "upgrades": upgrades,
    }


def check_windows_update_drivers(timeout: int = 90) -> dict[str, Any]:
    """Consulta somente leitura por TODOS os itens pendentes do Windows Update (Drivers + Sistema/Segurança)."""
    ps_script = (
        "$ErrorActionPreference = 'Stop'; "
        "$session = New-Object -ComObject Microsoft.Update.Session; "
        "$searcher = $session.CreateUpdateSearcher(); "
        "$res = $searcher.Search(\"IsInstalled=0 and IsHidden=0\"); "
        "$out = @(); "
        "foreach ($u in $res.Updates) { "
        "$typeLabel = if ($u.Type -eq 2) { 'Driver' } else { 'Sistema / App' }; "
        "$sizeMb = [math]::Round(($u.MaxDownloadSize / 1MB), 1); "
        "$out += [PSCustomObject]@{ "
        "update_id = [string]$u.Identity.UpdateID; "
        "title = [string]$u.Title; "
        "update_type = $typeLabel; "
        "size_mb = $sizeMb; "
        "driver_class = [string]$u.DriverClass; "
        "manufacturer = [string]$u.DriverManufacturer; "
        "model = [string]$u.DriverModel; "
        "ver_date = if ($u.DriverVerDate) { $u.DriverVerDate.ToString('yyyy-MM-dd') } else { '' }; "
        "is_downloaded = [bool]$u.IsDownloaded; "
        "reboot_required = [bool]$u.RebootRequired "
        "} }; "
        "ConvertTo-Json -InputObject $out -Compress"
    )
    try:
        proc = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", ps_script],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            creationflags=CREATE_NO_WINDOW,
        )
    except subprocess.TimeoutExpired:
        return {
            "ok": False,
            "status": UpdateStatus.QUERY_UNAVAILABLE.value,
            "error": "A consulta ao Windows Update excedeu o tempo limite. Verifique sua conexão e tente novamente.",
            "drivers": [],
        }
    except Exception as exc:
        return {
            "ok": False,
            "status": UpdateStatus.QUERY_UNAVAILABLE.value,
            "error": f"Falha ao consultar o Windows Update: {exc}",
            "drivers": [],
        }

    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "").strip()
        return {
            "ok": False,
            "status": UpdateStatus.QUERY_UNAVAILABLE.value,
            "error": err or "Windows Update indisponível (verifique se o serviço wuauserv está ativo e se há internet).",
            "drivers": [],
        }

    raw = (proc.stdout or "").strip()
    if not raw or raw == "null":
        return {
            "ok": True,
            "status": UpdateStatus.UP_TO_DATE.value,
            "count": 0,
            "is_admin": is_admin(),
            "drivers": [],
        }

    try:
        parsed = json.loads(raw)
        if isinstance(parsed, dict):
            items = [parsed]
        elif isinstance(parsed, list):
            items = [x for x in parsed if isinstance(x, dict)]
        else:
            items = []
    except json.JSONDecodeError as exc:
        return {
            "ok": False,
            "status": UpdateStatus.QUERY_UNAVAILABLE.value,
            "error": f"Resposta inesperada do Windows Update: {exc}",
            "drivers": [],
        }

    return {
        "ok": True,
        "status": UpdateStatus.WINDOWS_UPDATE_AVAILABLE.value if items else UpdateStatus.UP_TO_DATE.value,
        "count": len(items),
        "is_admin": is_admin(),
        "drivers": items,
    }


def install_windows_update_item(update_id: str, timeout: int = 300) -> dict[str, Any]:
    """Baixa e instala um item específico do Windows Update via API oficial (requer Admin)."""
    clean_id = str(update_id or "").strip()
    if not re.match(r"^[0-9a-fA-F-]{32,40}$", clean_id):
        return {"ok": False, "error": "Identificador de atualização inválido."}
    if not is_admin():
        return {
            "ok": False,
            "requires_admin": True,
            "error": "Para instalar direto pelo VHub é necessário abrir como Administrador (use Abrir_VHub_Admin.bat ou clique em 'Abrir Windows Update').",
        }

    ps_script = (
        "$ErrorActionPreference = 'Stop'; "
        f"$targetId = '{clean_id}'; "
        "$session = New-Object -ComObject Microsoft.Update.Session; "
        "$searcher = $session.CreateUpdateSearcher(); "
        "$res = $searcher.Search(\"IsInstalled=0 and IsHidden=0\"); "
        "$col = New-Object -ComObject Microsoft.Update.UpdateColl; "
        "foreach ($u in $res.Updates) { if ($u.Identity.UpdateID -eq $targetId) { [void]$col.Add($u); break } }; "
        "if ($col.Count -eq 0) { Write-Output 'NOT_FOUND'; exit 2 }; "
        "$u = $col.Item(0); "
        "if (-not $u.EulaAccepted) { $u.AcceptEula() }; "
        "if (-not $u.IsDownloaded) { "
        "$dl = $session.CreateUpdateDownloader(); $dl.Updates = $col; $dlRes = $dl.Download(); "
        "if ($dlRes.ResultCode -notin 2,3) { Write-Output ('DL_FAIL:' + $dlRes.ResultCode); exit 3 } }; "
        "$inst = $session.CreateUpdateInstaller(); $inst.Updates = $col; $instRes = $inst.Install(); "
        "$rb = [bool]$instRes.RebootRequired; "
        "Write-Output ('OK:' + $instRes.ResultCode + ':' + $rb)"
    )
    try:
        proc = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", ps_script],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            creationflags=CREATE_NO_WINDOW,
        )
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "Tempo limite excedido ao baixar/instalar atualização."}
    except Exception as exc:
        return {"ok": False, "error": f"Falha ao instalar atualização: {exc}"}

    out = (proc.stdout or "").strip()
    if proc.returncode == 0 and out.startswith("OK:"):
        parts = out.split(":")
        code = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else -1
        reboot = len(parts) > 2 and parts[2].lower() == "true"
        if code in (2, 3):
            return {
                "ok": True,
                "requires_reboot": reboot,
                "message": "Instalado (reinicialização recomendada)." if reboot else "Atualização instalada com sucesso!",
            }
        return {"ok": False, "error": f"Windows Update retornou código {code}."}
    if "NOT_FOUND" in out:
        return {"ok": False, "error": "Atualização não está mais pendente (talvez já tenha sido instalada)."}
    err = (proc.stderr or out or "").strip()
    return {"ok": False, "error": err or "Falha ao instalar via Windows Update."}


def open_windows_update_settings() -> dict[str, Any]:
    """Abre a página oficial do Windows Update nas Configurações do Windows."""
    try:
        os.startfile("ms-settings:windowsupdate")  # type: ignore[attr-defined]
        return {"ok": True}
    except Exception as exc:
        return {"ok": False, "error": f"Não foi possível abrir o Windows Update: {exc}"}
