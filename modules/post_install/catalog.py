"""Carregador e validador estrito do catálogo da Central de Pós-Formatação."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from core.paths import get_post_install_catalog_path
from modules.post_install.contracts import (
    ALLOWED_INSTALL_METHODS,
    ALLOWED_SOURCES,
    CATEGORY_IDS,
    PROFILE_IDS,
)

logger = logging.getLogger("vhub.post_install.catalog")

DEFAULT_CATALOG_PATH = Path(__file__).resolve().parent / "catalog.json"

_REQUIRED_ITEM_FIELDS = ("id", "name", "category", "source", "install_method", "official_url")
_FORBIDDEN_FIELDS = frozenset({"command", "cmd", "shell", "exec", "executable", "args", "script", "powershell"})


class CatalogValidationError(ValueError):
    """Erro lançado quando o catálogo JSON contém dados inválidos ou inseguros."""


def _is_valid_https_url(url: Any) -> bool:
    if not isinstance(url, str) or not url.strip():
        return False
    parsed = urlparse(url.strip())
    return parsed.scheme == "https" and bool(parsed.netloc)


def validate_catalog_item(item: Any, index: int) -> dict[str, Any]:
    if not isinstance(item, dict):
        raise CatalogValidationError(f"Item #{index} deve ser um objeto JSON.")

    forbidden_found = _FORBIDDEN_FIELDS.intersection(k.lower() for k in item.keys())
    if forbidden_found:
        raise CatalogValidationError(
            f"Item #{index} contém campo(s) proibido(s): {sorted(forbidden_found)}"
        )

    for field in _REQUIRED_ITEM_FIELDS:
        val = item.get(field)
        if not isinstance(val, str) or not val.strip():
            raise CatalogValidationError(f"Item #{index} sem campo obrigatório válido: '{field}'.")

    cat = item["category"].strip()
    if cat not in CATEGORY_IDS:
        raise CatalogValidationError(f"Item '{item['id']}' possui categoria inválida: '{cat}'.")

    source = item["source"].strip()
    if source not in ALLOWED_SOURCES:
        raise CatalogValidationError(f"Item '{item['id']}' possui fonte inválida: '{source}'.")

    method = item["install_method"].strip()
    if method not in ALLOWED_INSTALL_METHODS:
        raise CatalogValidationError(f"Item '{item['id']}' possui método inválido: '{method}'.")

    if not _is_valid_https_url(item["official_url"]):
        raise CatalogValidationError(f"Item '{item['id']}' possui URL oficial inválida (exige https://).")

    profiles = item.get("profiles", [])
    if not isinstance(profiles, list) or any(p not in PROFILE_IDS for p in profiles):
        raise CatalogValidationError(f"Item '{item['id']}' possui lista de perfis inválida.")

    for bool_field in ("winget_validated", "requires_admin", "requires_reboot"):
        if bool_field in item and not isinstance(item[bool_field], bool):
            raise CatalogValidationError(f"Item '{item['id']}' campo '{bool_field}' deve ser booleano.")

    return {
        "id": item["id"].strip(),
        "name": item["name"].strip(),
        "category": cat,
        "description": str(item.get("description") or "").strip(),
        "icon": str(item.get("icon") or "").strip(),
        "winget_id_candidate": str(item.get("winget_id_candidate") or "").strip(),
        "winget_query": str(item.get("winget_query") or "").strip(),
        "winget_validated": bool(item.get("winget_validated", False)),
        "source": source,
        "install_method": method,
        "official_url": item["official_url"].strip(),
        "os_targets": list(item.get("os_targets") or ["win10", "win11"]),
        "architectures": list(item.get("architectures") or ["x64"]),
        "profiles": list(profiles),
        "requires_admin": bool(item.get("requires_admin", False)),
        "requires_reboot": bool(item.get("requires_reboot", False)),
    }


def validate_catalog_data(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise CatalogValidationError("Catálogo deve ser um objeto JSON.")

    items_raw = raw.get("items")
    if not isinstance(items_raw, list) or len(items_raw) == 0:
        raise CatalogValidationError("Catálogo deve conter uma lista 'items' não vazia.")

    validated_items: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for idx, entry in enumerate(items_raw):
        clean = validate_catalog_item(entry, idx)
        if clean["id"] in seen_ids:
            raise CatalogValidationError(f"ID duplicado no catálogo: '{clean['id']}'.")
        seen_ids.add(clean["id"])
        validated_items.append(clean)

    categories_raw = raw.get("categories")
    categories = categories_raw if isinstance(categories_raw, list) else []

    return {
        "schema_version": int(raw.get("schema_version") or 1),
        "categories": categories,
        "items": validated_items,
    }


def load_catalog(
    default_path: Path | None = None,
    custom_path: Path | None = None,
) -> dict[str, Any]:
    """Carrega o catálogo padrão e mescla itens válidos do catálogo personalizado do usuário."""
    def_path = default_path or DEFAULT_CATALOG_PATH
    with def_path.open("r", encoding="utf-8") as fp:
        base_raw = json.load(fp)
    base = validate_catalog_data(base_raw)

    user_path = custom_path if custom_path is not None else get_post_install_catalog_path()
    if user_path.exists():
        try:
            with user_path.open("r", encoding="utf-8") as fp:
                custom_raw = json.load(fp)
            custom = validate_catalog_data(custom_raw)
            merged_by_id = {item["id"]: item for item in base["items"]}
            for entry in custom["items"]:
                merged_by_id[entry["id"]] = entry
            base["items"] = list(merged_by_id.values())
            base["custom_catalog_loaded"] = True
        except Exception as exc:
            logger.warning("Catálogo personalizado inválido ignorado (%s): %s", user_path, exc)
            base["custom_catalog_loaded"] = False
            base["custom_catalog_error"] = str(exc)
    else:
        base["custom_catalog_loaded"] = False

    return base
