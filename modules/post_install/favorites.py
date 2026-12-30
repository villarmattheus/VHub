"""Favoritos e listas personalizadas da Central de Pós-Formatação (JSON validado)."""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any

from core.paths import get_app_data_dir, get_post_install_favorites_path
from modules.post_install.catalog import load_catalog

logger = logging.getLogger("vhub.post_install.favorites")

SCHEMA_VERSION = 1
MAX_LIST_NAME_LEN = 64


class FavoritesValidationError(ValueError):
    """Erro lançado quando uma lista importada ou nome de lista é inválido."""


def _sanitize_name(raw_name: Any) -> str:
    name = str(raw_name or "").strip()
    if not name:
        raise FavoritesValidationError("Informe um nome válido para a lista.")
    if len(name) > MAX_LIST_NAME_LEN:
        raise FavoritesValidationError(f"Nome da lista excede {MAX_LIST_NAME_LEN} caracteres.")
    return name


def _get_valid_catalog_ids(catalog: dict[str, Any] | None = None) -> set[str]:
    cat = catalog if catalog is not None else load_catalog()
    return {str(item["id"]) for item in cat.get("items", []) if isinstance(item, dict) and item.get("id")}


def _filter_item_ids(item_ids: Any, valid_ids: set[str]) -> tuple[list[str], list[str]]:
    if not isinstance(item_ids, list):
        raise FavoritesValidationError("A lista de itens deve ser um array JSON de IDs.")
    seen: set[str] = set()
    kept: list[str] = []
    ignored: list[str] = []
    for raw in item_ids:
        if not isinstance(raw, str):
            ignored.append(str(raw))
            continue
        item_id = raw.strip()
        if not item_id or item_id in seen:
            continue
        seen.add(item_id)
        if item_id in valid_ids:
            kept.append(item_id)
        else:
            ignored.append(item_id)
    return kept, ignored


def _empty_store() -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "favorites": [],
        "last_selection": [],
        "lists": {},
    }


def _atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def load_favorites_store(store_path: Path | None = None) -> dict[str, Any]:
    """Carrega favoritos, última seleção e listas personalizadas."""
    path = store_path if store_path is not None else get_post_install_favorites_path()
    if not path.exists():
        return _empty_store()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            return _empty_store()
        lists_raw = raw.get("lists")
        clean_lists: dict[str, list[str]] = {}
        if isinstance(lists_raw, dict):
            for k, v in lists_raw.items():
                if isinstance(k, str) and k.strip() and isinstance(v, list):
                    clean_lists[k.strip()] = [str(x).strip() for x in v if isinstance(x, str) and x.strip()]
        favs = raw.get("favorites") if isinstance(raw.get("favorites"), list) else []
        last_sel = raw.get("last_selection") if isinstance(raw.get("last_selection"), list) else []
        return {
            "schema_version": int(raw.get("schema_version") or SCHEMA_VERSION),
            "favorites": [str(x).strip() for x in favs if isinstance(x, str) and x.strip()],
            "last_selection": [str(x).strip() for x in last_sel if isinstance(x, str) and x.strip()],
            "lists": clean_lists,
        }
    except Exception as exc:
        logger.warning("Arquivo de favoritos inválido ignorado (%s): %s", path, exc)
        return _empty_store()


def get_favorites_summary(store_path: Path | None = None) -> dict[str, Any]:
    """Retorna visão resumida para a interface (sem dados arbitrários)."""
    store = load_favorites_store(store_path=store_path)
    return {
        "ok": True,
        "favorites": store["favorites"],
        "last_selection": store["last_selection"],
        "lists": store["lists"],
        "list_names": sorted(store["lists"].keys(), key=str.lower),
    }


def save_favorites(
    item_ids: list[str],
    store_path: Path | None = None,
    catalog: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Salva a lista de favoritos contendo apenas IDs válidos do catálogo."""
    valid_ids = _get_valid_catalog_ids(catalog)
    kept, ignored = _filter_item_ids(item_ids, valid_ids)
    path = store_path if store_path is not None else get_post_install_favorites_path()
    store = load_favorites_store(store_path=path)
    store["favorites"] = kept
    _atomic_write_json(path, store)
    return {"ok": True, "count": len(kept), "ignored": ignored, "favorites": kept}


def save_last_selection(
    item_ids: list[str],
    store_path: Path | None = None,
    catalog: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Registra a última seleção do usuário."""
    valid_ids = _get_valid_catalog_ids(catalog)
    kept, ignored = _filter_item_ids(item_ids, valid_ids)
    path = store_path if store_path is not None else get_post_install_favorites_path()
    store = load_favorites_store(store_path=path)
    store["last_selection"] = kept
    _atomic_write_json(path, store)
    return {"ok": True, "count": len(kept), "ignored": ignored}


def save_named_list(
    name: str,
    item_ids: list[str],
    overwrite: bool = False,
    store_path: Path | None = None,
    catalog: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Salva uma lista personalizada nomeada (nunca sobrescreve sem overwrite=True)."""
    clean_name = _sanitize_name(name)
    valid_ids = _get_valid_catalog_ids(catalog)
    kept, ignored = _filter_item_ids(item_ids, valid_ids)
    if not kept:
        return {"ok": False, "error": "Selecione ao menos um aplicativo válido antes de salvar a lista."}

    path = store_path if store_path is not None else get_post_install_favorites_path()
    store = load_favorites_store(store_path=path)
    if clean_name in store["lists"] and not overwrite:
        return {
            "ok": False,
            "exists": True,
            "error": f"Já existe uma lista chamada '{clean_name}'. Escolha outro nome ou confirme sobrescrever.",
        }
    store["lists"][clean_name] = kept
    _atomic_write_json(path, store)
    return {
        "ok": True,
        "name": clean_name,
        "count": len(kept),
        "ignored": ignored,
        "list_names": sorted(store["lists"].keys(), key=str.lower),
    }


def delete_named_list(name: str, store_path: Path | None = None) -> dict[str, Any]:
    """Remove uma lista personalizada existente."""
    clean_name = _sanitize_name(name)
    path = store_path if store_path is not None else get_post_install_favorites_path()
    store = load_favorites_store(store_path=path)
    if clean_name not in store["lists"]:
        return {"ok": False, "error": f"Lista '{clean_name}' não encontrada."}
    del store["lists"][clean_name]
    _atomic_write_json(path, store)
    return {
        "ok": True,
        "deleted": clean_name,
        "list_names": sorted(store["lists"].keys(), key=str.lower),
    }


def export_list_json(
    name: str,
    item_ids: list[str],
    dest_path: Path | None = None,
    catalog: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Exporta uma seleção validada para JSON em %APPDATA%\\VHub\\post_install_list_export.json."""
    clean_name = _sanitize_name(name)
    valid_ids = _get_valid_catalog_ids(catalog)
    kept, ignored = _filter_item_ids(item_ids, valid_ids)
    if not kept:
        return {"ok": False, "error": "Nenhum item válido para exportar."}

    out_path = dest_path if dest_path is not None else (get_app_data_dir() / "post_install_list_export.json")
    payload = {
        "schema_version": SCHEMA_VERSION,
        "name": clean_name,
        "item_ids": kept,
    }
    _atomic_write_json(out_path, payload)
    return {"ok": True, "path": str(out_path), "name": clean_name, "count": len(kept), "ignored": ignored}


def import_list_json(
    src_path: Path | None = None,
    catalog: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Importa e valida uma lista JSON contendo apenas IDs internos do catálogo."""
    in_path = src_path if src_path is not None else (get_app_data_dir() / "post_install_list_export.json")
    if not in_path.exists():
        return {"ok": False, "error": "Nenhum arquivo post_install_list_export.json encontrado."}
    try:
        raw = json.loads(in_path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            return {"ok": False, "error": "Arquivo JSON inválido (esperado um objeto)."}
        raw_ids = raw.get("item_ids")
        valid_ids = _get_valid_catalog_ids(catalog)
        kept, ignored = _filter_item_ids(raw_ids, valid_ids)
        clean_name = str(raw.get("name") or "Importada").strip()[:MAX_LIST_NAME_LEN] or "Importada"
        return {
            "ok": True,
            "name": clean_name,
            "item_ids": kept,
            "ignored": ignored,
            "path": str(in_path),
        }
    except Exception as exc:
        return {"ok": False, "error": f"Falha ao importar JSON: {exc}"}
