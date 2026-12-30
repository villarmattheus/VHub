"""Contratos, constantes e tipos base da Fase 6 (Pós-Formatação, Drivers e Guia USB)."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any


class QueueItemState(str, Enum):
    WAITING = "waiting"
    VALIDATING = "validating"
    QUEUED = "queued"
    INSTALLING = "installing"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"
    CANCELLED = "cancelled"
    REQUIRES_REBOOT = "requires_reboot"


class UpdateStatus(str, Enum):
    UPDATE_AVAILABLE = "update_available"
    UP_TO_DATE = "up_to_date"
    UNKNOWN = "unknown"
    CHECK_OFFICIAL_SITE = "check_official_site"
    DEVICE_NOT_IDENTIFIED = "device_not_identified"
    QUERY_UNAVAILABLE = "query_unavailable"
    WINDOWS_UPDATE_AVAILABLE = "windows_update_available"


CATEGORY_IDS: tuple[str, ...] = (
    "essentials",
    "browsers",
    "games",
    "communication",
    "media",
    "creation",
    "utilities",
)

PROFILE_IDS: tuple[str, ...] = (
    "essential",
    "gamer",
    "complete",
)

ALLOWED_INSTALL_METHODS: tuple[str, ...] = (
    "winget",
    "official_url",
)

ALLOWED_SOURCES: tuple[str, ...] = (
    "winget",
    "microsoft_official",
    "amd_official",
    "nvidia_official",
    "intel_official",
    "vendor_official",
    "windows_update",
)


@dataclass
class QueueItemReport:
    item_id: str
    name: str
    state: QueueItemState = QueueItemState.WAITING
    source: str = ""
    message: str = ""
    returncode: int | None = None
    attempts: int = 0
    requires_reboot: bool = False
    logs: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["state"] = self.state.value
        return data
