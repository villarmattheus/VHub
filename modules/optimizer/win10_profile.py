"""Catálogo independente — VHub Optimization Engine (Windows 10).

Contém apenas ajustes documentados, verificáveis, seguros e 100% reversíveis.
Sem placebos (sem NetworkThrottlingIndex, sem SystemResponsiveness=0, sem SysMain forçado).
"""

from __future__ import annotations

from typing import Any

WIN10_TWEAKS: list[dict[str, Any]] = [
    {
        "id": "w10_disable_telemetry_basic",
        "name": "Reduzir telemetria básica (Win 10)",
        "description": "Reduz coleta opcional de diagnóstico. Respeita limites da edição Home/Pro.",
        "category": "Privacidade",
        "os_targets": ["win10"],
        "min_build": 10240,
        "profiles": ["balanced", "gamer", "competitive", "productivity"],
        "risk": "low",
        "evidence": "documented",
        "requires_reboot": False,
        "source": "Microsoft Policy — AllowTelemetry",
        "changes": [
            {"root": "HKLM", "subkey": r"SOFTWARE\Policies\Microsoft\Windows\DataCollection", "name": "AllowTelemetry", "value": 0, "reg_type": "REG_DWORD"}
        ],
    },
    {
        "id": "w10_disable_advertising_id",
        "name": "Desativar ID de publicidade",
        "description": "Impede uso do identificador de publicidade por aplicativos.",
        "category": "Privacidade",
        "os_targets": ["win10"],
        "min_build": 10240,
        "profiles": ["balanced", "gamer", "competitive", "productivity"],
        "risk": "low",
        "evidence": "documented",
        "requires_reboot": False,
        "source": "Microsoft Privacy Settings",
        "changes": [
            {"root": "HKCU", "subkey": r"SOFTWARE\Microsoft\Windows\CurrentVersion\AdvertisingInfo", "name": "Enabled", "value": 0, "reg_type": "REG_DWORD"}
        ],
    },
    {
        "id": "w10_disable_tailored_experiences",
        "name": "Desativar experiências personalizadas",
        "description": "Impede sugestões e dicas baseadas em dados de diagnóstico.",
        "category": "Privacidade",
        "os_targets": ["win10"],
        "min_build": 10240,
        "profiles": ["balanced", "gamer", "competitive", "productivity"],
        "risk": "low",
        "evidence": "documented",
        "requires_reboot": False,
        "source": "Microsoft Privacy Settings",
        "changes": [
            {"root": "HKCU", "subkey": r"SOFTWARE\Microsoft\Windows\CurrentVersion\Privacy", "name": "TailoredExperiencesWithDiagnosticDataEnabled", "value": 0, "reg_type": "REG_DWORD"}
        ],
    },
    {
        "id": "w10_disable_feedback_prompts",
        "name": "Desativar pedidos de feedback",
        "description": "Silencia solicitações periódicas de avaliação do Windows.",
        "category": "Privacidade",
        "os_targets": ["win10"],
        "min_build": 10240,
        "profiles": ["balanced", "gamer", "competitive", "productivity"],
        "risk": "low",
        "evidence": "open_source",
        "requires_reboot": False,
        "source": "WinUtil / ShutUp10++",
        "changes": [
            {"root": "HKCU", "subkey": r"SOFTWARE\Microsoft\Siuf\Rules", "name": "NumberOfSIUFInPeriod", "value": 0, "reg_type": "REG_DWORD"}
        ],
    },
    {
        "id": "w10_disable_activity_history",
        "name": "Desativar histórico de atividades",
        "description": "Evita registro e envio da linha do tempo de atividades.",
        "category": "Privacidade",
        "os_targets": ["win10"],
        "min_build": 17134,
        "profiles": ["balanced", "gamer", "competitive", "productivity"],
        "risk": "low",
        "evidence": "documented",
        "requires_reboot": False,
        "source": "Microsoft Group Policy",
        "changes": [
            {"root": "HKLM", "subkey": r"SOFTWARE\Policies\Microsoft\Windows\System", "name": "EnableActivityFeed", "value": 0, "reg_type": "REG_DWORD"},
            {"root": "HKLM", "subkey": r"SOFTWARE\Policies\Microsoft\Windows\System", "name": "PublishUserActivities", "value": 0, "reg_type": "REG_DWORD"},
            {"root": "HKLM", "subkey": r"SOFTWARE\Policies\Microsoft\Windows\System", "name": "UploadUserActivities", "value": 0, "reg_type": "REG_DWORD"},
        ],
    },
    {
        "id": "w10_disable_content_delivery",
        "name": "Bloquear sugestões e apps promocionais",
        "description": "Evita sugestões no Menu Iniciar e instalação silenciosa de apps patrocinados.",
        "category": "Sistema e Debloat",
        "os_targets": ["win10"],
        "min_build": 10240,
        "profiles": ["balanced", "gamer", "competitive", "productivity"],
        "risk": "low",
        "evidence": "documented",
        "requires_reboot": False,
        "source": "Microsoft CloudContent Policy",
        "changes": [
            {"root": "HKCU", "subkey": r"SOFTWARE\Microsoft\Windows\CurrentVersion\ContentDeliveryManager", "name": "SystemPaneSuggestionsEnabled", "value": 0, "reg_type": "REG_DWORD"},
            {"root": "HKCU", "subkey": r"SOFTWARE\Microsoft\Windows\CurrentVersion\ContentDeliveryManager", "name": "SilentInstalledAppsEnabled", "value": 0, "reg_type": "REG_DWORD"},
            {"root": "HKLM", "subkey": r"SOFTWARE\Policies\Microsoft\Windows\CloudContent", "name": "DisableWindowsConsumerFeatures", "value": 1, "reg_type": "REG_DWORD"},
        ],
    },
    {
        "id": "w10_disable_bing_search",
        "name": "Remover busca da web no Menu Iniciar",
        "description": "Mantém a busca do Iniciar focada apenas em arquivos e apps locais.",
        "category": "Sistema e Debloat",
        "os_targets": ["win10"],
        "min_build": 18362,
        "profiles": ["balanced", "gamer", "competitive", "productivity"],
        "risk": "low",
        "evidence": "documented",
        "requires_reboot": False,
        "source": "Microsoft Explorer Policy",
        "changes": [
            {"root": "HKCU", "subkey": r"SOFTWARE\Policies\Microsoft\Windows\Explorer", "name": "DisableSearchBoxSuggestions", "value": 1, "reg_type": "REG_DWORD"}
        ],
    },
    {
        "id": "w10_disable_cortana",
        "name": "Desativar Cortana",
        "description": "Desativa política de assistente legado Cortana no Windows 10.",
        "category": "Sistema e Debloat",
        "os_targets": ["win10"],
        "min_build": 10240,
        "profiles": ["gamer", "competitive"],
        "risk": "low",
        "evidence": "documented",
        "requires_reboot": True,
        "source": "Microsoft Policy — AllowCortana",
        "changes": [
            {"root": "HKLM", "subkey": r"SOFTWARE\Policies\Microsoft\Windows\Windows Search", "name": "AllowCortana", "value": 0, "reg_type": "REG_DWORD"}
        ],
    },
    {
        "id": "w10_enable_game_mode",
        "name": "Ativar Game Mode do Windows",
        "description": "Prioriza recursos do sistema para o jogo em foco.",
        "category": "CPU e GPU",
        "os_targets": ["win10"],
        "min_build": 17763,
        "profiles": ["balanced", "gamer", "competitive"],
        "risk": "low",
        "evidence": "documented",
        "requires_reboot": False,
        "source": "Microsoft Gaming Docs",
        "changes": [
            {"root": "HKCU", "subkey": r"Software\Microsoft\GameBar", "name": "AllowAutoGameMode", "value": 1, "reg_type": "REG_DWORD"},
            {"root": "HKCU", "subkey": r"Software\Microsoft\GameBar", "name": "AutoGameModeEnabled", "value": 1, "reg_type": "REG_DWORD"},
        ],
    },
    {
        "id": "w10_disable_game_dvr",
        "name": "Desativar gravação oculta Game DVR",
        "description": "Evita captura contínua em segundo plano durante jogos.",
        "category": "CPU e GPU",
        "os_targets": ["win10"],
        "min_build": 14393,
        "profiles": ["gamer", "competitive"],
        "risk": "low",
        "evidence": "documented",
        "requires_reboot": False,
        "source": "Microsoft GameConfigStore",
        "changes": [
            {"root": "HKCU", "subkey": r"System\GameConfigStore", "name": "GameDVR_Enabled", "value": 0, "reg_type": "REG_DWORD"}
        ],
    },
    {
        "id": "w10_disable_mouse_accel",
        "name": "Desativar aceleração do mouse (Enhance Pointer Precision)",
        "description": "Resposta linear 1:1 do cursor para jogos e precisão.",
        "category": "Periféricos",
        "os_targets": ["win10"],
        "min_build": 10240,
        "profiles": ["gamer", "competitive"],
        "risk": "low",
        "evidence": "documented",
        "requires_reboot": False,
        "source": "Windows Mouse Control Panel",
        "changes": [
            {"root": "HKCU", "subkey": r"Control Panel\Mouse", "name": "MouseSpeed", "value": "0", "reg_type": "REG_SZ"},
            {"root": "HKCU", "subkey": r"Control Panel\Mouse", "name": "MouseThreshold1", "value": "0", "reg_type": "REG_SZ"},
            {"root": "HKCU", "subkey": r"Control Panel\Mouse", "name": "MouseThreshold2", "value": "0", "reg_type": "REG_SZ"},
        ],
    },
    {
        "id": "w10_show_file_extensions",
        "name": "Mostrar extensões de arquivos",
        "description": "Exibe extensões reais (.exe, .bat, .zip) no Explorador.",
        "category": "Sistema e Debloat",
        "os_targets": ["win10"],
        "min_build": 10240,
        "profiles": ["balanced", "gamer", "competitive", "productivity"],
        "risk": "low",
        "evidence": "documented",
        "requires_reboot": False,
        "source": "Windows Explorer Settings",
        "changes": [
            {"root": "HKCU", "subkey": r"Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced", "name": "HideFileExt", "value": 0, "reg_type": "REG_DWORD"}
        ],
    },
    {
        "id": "w10_reduce_menu_delay",
        "name": "Acelerar abertura de menus (0 ms)",
        "description": "Remove o atraso artificial de exibição de menus contextuais.",
        "category": "Sistema e Debloat",
        "os_targets": ["win10"],
        "min_build": 10240,
        "profiles": ["balanced", "gamer", "competitive", "productivity", "low_end"],
        "risk": "low",
        "evidence": "documented",
        "requires_reboot": False,
        "source": "Windows Desktop MenuShowDelay",
        "changes": [
            {"root": "HKCU", "subkey": r"Control Panel\Desktop", "name": "MenuShowDelay", "value": "0", "reg_type": "REG_SZ"}
        ],
    },
    {
        "id": "w10_disable_visual_animations",
        "name": "Desativar animações de janelas (PC Fraco)",
        "description": "Minimizar/maximizar instantâneo para reduzir uso de CPU/GPU na interface.",
        "category": "PC Fraco",
        "os_targets": ["win10"],
        "min_build": 10240,
        "profiles": ["low_end"],
        "risk": "low",
        "evidence": "documented",
        "requires_reboot": False,
        "source": "Windows Desktop WindowMetrics",
        "changes": [
            {"root": "HKCU", "subkey": r"Control Panel\Desktop\WindowMetrics", "name": "MinAnimate", "value": "0", "reg_type": "REG_SZ"}
        ],
    },
    {
        "id": "w10_disable_edge_background",
        "name": "Desativar Microsoft Edge em segundo plano e Startup Boost",
        "description": "Impede o Edge de rodar oculto e iniciar sozinho. Mantém o WebView2 intacto (necessário para o VHub).",
        "category": "Sistema e Debloat",
        "os_targets": ["win10"],
        "min_build": 10240,
        "profiles": ["balanced", "gamer", "competitive", "productivity", "low_end"],
        "risk": "low",
        "evidence": "documented",
        "requires_reboot": False,
        "source": "Microsoft Edge Enterprise Policy",
        "changes": [
            {"root": "HKLM", "subkey": r"SOFTWARE\Policies\Microsoft\Edge", "name": "StartupBoostEnabled", "value": 0, "reg_type": "REG_DWORD"},
            {"root": "HKLM", "subkey": r"SOFTWARE\Policies\Microsoft\Edge", "name": "BackgroundModeEnabled", "value": 0, "reg_type": "REG_DWORD"},
        ],
    },
    {
        "id": "w10_disable_transparency",
        "name": "Desativar efeitos de transparência (PC Fraco)",
        "description": "Remove transparência da interface para aliviar GPUs fracas ou integradas.",
        "category": "PC Fraco",
        "os_targets": ["win10"],
        "min_build": 10240,
        "profiles": ["low_end"],
        "risk": "low",
        "evidence": "documented",
        "requires_reboot": False,
        "source": "Windows Personalize Settings",
        "changes": [
            {"root": "HKCU", "subkey": r"SOFTWARE\Microsoft\Windows\CurrentVersion\Themes\Personalize", "name": "EnableTransparency", "value": 0, "reg_type": "REG_DWORD"}
        ],
    },
]
