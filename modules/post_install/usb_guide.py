"""Guia seguro de criação de USB Bootável do Windows 10 e 11 (Fase 6 — Etapa 8).

Regras absolutas:
- Nunca executa diskpart, format ou qualquer comando destrutivo.
- Usa apenas links oficiais HTTPS da Microsoft (em português).
- Linguagem simples e didática para usuários leigos (30+).
"""

from __future__ import annotations

from typing import Any

from modules.post_install.environment_check import detect_motherboard_and_bios

WIN10_OFFICIAL_URL = "https://www.microsoft.com/pt-br/software-download/windows10"
WIN11_OFFICIAL_URL = "https://www.microsoft.com/pt-br/software-download/windows11"

_BOOT_KEYS: dict[str, tuple[str, str]] = {
    "gigabyte": ("Gigabyte", "F12"),
    "asus": ("ASUS", "F8"),
    "msi": ("MSI", "F11"),
    "asrock": ("ASRock", "F11"),
    "dell": ("Dell", "F12"),
    "lenovo": ("Lenovo", "F12"),
    "hp": ("HP", "F9"),
    "acer": ("Acer", "F12"),
}


def _detect_boot_key_info() -> dict[str, str]:
    mobo = detect_motherboard_and_bios()
    man = str(mobo.get("manufacturer") or "").strip()
    prod = str(mobo.get("product") or "").strip()
    combined = f"{man} {prod}".lower()
    for token, (brand, key) in _BOOT_KEYS.items():
        if token in combined:
            return {
                "brand": brand,
                "model": f"{man} {prod}".strip(),
                "boot_key": key,
                "message": f"Na sua placa-mãe {brand}, a tecla mais comum do Menu de Boot é {key}.",
            }
    return {
        "brand": man or "Genérica",
        "model": f"{man} {prod}".strip(),
        "boot_key": "F12 / F11 / F8",
        "message": "As teclas mais comuns do Menu de Boot são: Gigabyte/Dell/Lenovo/Acer = F12 • MSI/ASRock = F11 • ASUS = F8 • HP = F9.",
    }


def get_usb_boot_guide() -> dict[str, Any]:
    """Retorna guia completo e didático para criar pendrive bootável oficial."""
    boot_info = _detect_boot_key_info()

    return {
        "ok": True,
        "boot_info": boot_info,
        "downloads": [
            {
                "id": "win11",
                "label": "Baixar Windows 11 (Microsoft)",
                "url": WIN11_OFFICIAL_URL,
                "note": "Recomendado para PCs compatíveis (exige TPM 2.0 e Secure Boot ativados).",
            },
            {
                "id": "win10",
                "label": "Baixar Windows 10 (Microsoft)",
                "url": WIN10_OFFICIAL_URL,
                "note": "Opção oficial para PCs mais antigos. Atenção: o suporte convencional Home/Pro terminou em outubro de 2025.",
            },
        ],
        "checklist": [
            {
                "id": "backup",
                "text": "Salvei minhas fotos, vídeos, documentos e senhas em outro disco, HD externo ou nuvem.",
            },
            {
                "id": "usb",
                "text": "Tenho um pendrive de pelo menos 8 GB (ideal 16 GB) e sei que TUDO dentro dele será apagado.",
            },
            {
                "id": "internet",
                "text": "Tenho cabo de rede pronto (ou sei rotear internet do celular pelo cabo USB) caso o Windows novo suba sem Wi-Fi.",
            },
            {
                "id": "extra_disks",
                "text": "Se tenho mais de um HD/SSD, sei qual é o disco do Windows para não apagar o disco errado (ou vou desligar os cabos extras antes).",
            },
            {
                "id": "account",
                "text": "Tenho minha conta Microsoft (e-mail e senha) anotada para ativar o Windows depois.",
            },
        ],
        "steps": [
            {
                "step": 1,
                "title": "Baixe a ferramenta oficial da Microsoft",
                "detail": "Clique em 'Baixar Windows 11' ou 'Baixar Windows 10' acima e abra a 'Ferramenta de Criação de Mídia' (Media Creation Tool).",
            },
            {
                "step": 2,
                "title": "Crie o pendrive bootável",
                "detail": "Aceite os termos, escolha 'Criar mídia de instalação (pen drive)', selecione o idioma/edição e aponte para o seu pendrive de 8 GB ou mais.",
            },
            {
                "step": 3,
                "title": "Reinicie e entre no Menu de Boot",
                "detail": f"Com o pendrive conectado, reinicie o computador e fique apertando várias vezes a tecla do Menu de Boot ({boot_info['boot_key']}). Escolha o pendrive na lista.",
            },
            {
                "step": 4,
                "title": "Instale no disco certo",
                "detail": "Na tela de instalação, avance até escolher o local. Apague apenas as partições do disco principal do Windows — nunca apague um segundo HD/SSD com arquivos pessoais.",
            },
            {
                "step": 5,
                "title": "Depois de formatar",
                "detail": "Assim que o Windows abrir, instale o VHub e use a aba Central Windows → Aplicativos (WinGet) e Drivers para deixar tudo pronto rapidamente.",
            },
        ],
        "warnings": [
            "O VHub NÃO apaga nem formata nenhum pendrive automaticamente.",
            "Nunca use ISOs modificadas ou de sites desconhecidos — baixe apenas pelos links oficiais da Microsoft acima.",
            "Todos os arquivos existentes no pendrive selecionado serão apagados pela ferramenta da Microsoft.",
        ],
    }
