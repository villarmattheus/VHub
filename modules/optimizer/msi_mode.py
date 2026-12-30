"""Central de inspeção MSI / MSI-X (PCI) — somente leitura segura por padrão.

Lê diretamente HKLM\\SYSTEM\\CurrentControlSet\\Enum\\PCI sem forçar MSI em
dispositivos não verificados, em conformidade com a diretriz de engenharia.
"""

from __future__ import annotations

import logging
import sys
import uuid
from typing import Any

from core.privileges import is_admin
from modules.optimizer_db import RollbackStore
from modules.system_actions import RollbackEngine

if sys.platform == "win32":
    import winreg

logger = logging.getLogger("vhub.optimizer.msi")

_PCI_BASE = r"SYSTEM\CurrentControlSet\Enum\PCI"
_RELEVANT_CLASSES = {"display", "net", "usb", "hdc", "scsiadapter", "media"}


def _clean_device_desc(raw: str) -> str:
    txt = str(raw or "").strip()
    if ";" in txt:
        txt = txt.split(";", 1)[-1].strip()
    return txt or "Dispositivo PCI"


def list_msi_devices() -> list[dict[str, Any]]:
    """Lista dispositivos PCI relevantes e seu estado atual de MSISupported."""
    if sys.platform != "win32":
        return []

    devices: list[dict[str, Any]] = []
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, _PCI_BASE, 0, winreg.KEY_READ) as pci_key:
            dev_idx = 0
            while True:
                try:
                    hw_id = winreg.EnumKey(pci_key, dev_idx)
                    dev_idx += 1
                except OSError:
                    break
                try:
                    with winreg.OpenKey(pci_key, hw_id, 0, winreg.KEY_READ) as hw_key:
                        inst_idx = 0
                        while True:
                            try:
                                inst_id = winreg.EnumKey(hw_key, inst_idx)
                                inst_idx += 1
                            except OSError:
                                break
                            inst_path = f"{_PCI_BASE}\\{hw_id}\\{inst_id}"
                            try:
                                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, inst_path, 0, winreg.KEY_READ) as ik:
                                    dev_class = ""
                                    try:
                                        dc, _ = winreg.QueryValueEx(ik, "Class")
                                        dev_class = str(dc or "").strip().lower()
                                    except OSError:
                                        pass
                                    if dev_class not in _RELEVANT_CLASSES:
                                        continue
                                    desc = hw_id
                                    try:
                                        raw_desc, _ = winreg.QueryValueEx(ik, "DeviceDesc")
                                        desc = _clean_device_desc(raw_desc)
                                    except OSError:
                                        pass

                                    msi_val: int | None = None
                                    msi_path = f"{inst_path}\\Device Parameters\\Interrupt Management\\MessageSignaledInterruptProperties"
                                    try:
                                        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, msi_path, 0, winreg.KEY_READ) as mk:
                                            v, _ = winreg.QueryValueEx(mk, "MSISupported")
                                            if isinstance(v, int):
                                                msi_val = v
                                    except OSError:
                                        msi_val = None

                                    devices.append(
                                        {
                                            "name": desc,
                                            "device_class": dev_class,
                                            "hw_id": hw_id,
                                            "instance_id": inst_id,
                                            "msi_property_present": msi_val is not None,
                                            "msi_enabled": (msi_val == 1) if msi_val is not None else None,
                                        }
                                    )
                            except OSError:
                                continue
                except OSError:
                    continue
    except OSError as exc:
        logger.debug("Falha ao enumerar dispositivos PCI: %s", exc)

    devices.sort(key=lambda d: (d["device_class"], d["name"].lower()))
    return devices


def set_msi_supported(
    hw_id: str,
    instance_id: str,
    enabled: bool,
    rollback_store: RollbackStore | None = None,
) -> dict[str, Any]:
    """Altera individualmente MSISupported de um dispositivo PCI elegível (com rollback)."""
    if sys.platform != "win32":
        return {"ok": False, "error": "Disponível apenas no Windows."}
    if not is_admin():
        return {"ok": False, "error": "Alterar MSI Mode exige privilégio de Administrador."}

    clean_hw = (hw_id or "").strip()
    clean_inst = (instance_id or "").strip()
    if not clean_hw or not clean_inst or "\\" in clean_hw or "\\" in clean_inst:
        return {"ok": False, "error": "Identificador de dispositivo PCI inválido."}

    # Confirma que o dispositivo está na lista elegível auditada
    matches = [d for d in list_msi_devices() if d["hw_id"] == clean_hw and d["instance_id"] == clean_inst]
    if not matches:
        return {"ok": False, "error": "Dispositivo PCI não elegível ou não encontrado."}
    if not matches[0]["msi_property_present"]:
        return {"ok": False, "error": "Dispositivo não possui suporte MSI declarado pelo driver."}

    subkey = rf"{_PCI_BASE}\{clean_hw}\{clean_inst}\Device Parameters\Interrupt Management\MessageSignaledInterruptProperties"
    if rollback_store is None:
        return {"ok": False, "error": "Banco de rollback indisponível."}

    engine = RollbackEngine(store=rollback_store)
    session_id = f"msi-{uuid.uuid4().hex[:8]}"
    res = engine.apply_registry_change(
        session_id=session_id,
        root="HKLM",
        subkey=subkey,
        name="MSISupported",
        new_value=1 if enabled else 0,
        reg_type="REG_DWORD",
        dry_run=False,
    )
    res["requires_reboot"] = True
    return res
