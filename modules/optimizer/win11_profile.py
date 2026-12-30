"""Catálogo independente — VHub Optimization Engine (Windows 11).

Contém apenas ajustes documentados, verificáveis, seguros e 100% reversíveis.
Sem placebos (sem NetworkThrottlingIndex, sem SystemResponsiveness=0, sem SysMain forçado).
HAGS é marcado como condicional (`requires_capability: "hags"`).
"""

from __future__ import annotations

from typing import Any

WIN11_TWEAKS: list[dict[str, Any]] = [
    {
        "id": "w11_disable_telemetry_basic",
        "name": "Reduzir telemetria básica (Win 11)",
        "description": "Reduz coleta opcional de diagnóstico. Respeita limites da edição Home/Pro.",
        "category": "Privacidade",
        "os_targets": ["win11"],
        "min_build": 22000,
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
        "id": "w11_disable_advertising_id",
        "name": "Desativar ID de publicidade",
        "description": "Impede uso do identificador de publicidade por aplicativos.",
        "category": "Privacidade",
        "os_targets": ["win11"],
        "min_build": 22000,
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
        "id": "w11_disable_tailored_experiences",
        "name": "Desativar experiências personalizadas",
        "description": "Impede sugestões e dicas baseadas em dados de diagnóstico.",
        "category": "Privacidade",
        "os_targets": ["win11"],
        "min_build": 22000,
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
        "id": "w11_disable_feedback_prompts",
        "name": "Desativar pedidos de feedback",
        "description": "Silencia solicitações periódicas de avaliação do Windows.",
        "category": "Privacidade",
        "os_targets": ["win11"],
        "min_build": 22000,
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
        "id": "w11_disable_activity_history",
        "name": "Desativar histórico de atividades",
        "description": "Evita registro e envio da linha do tempo de atividades.",
        "category": "Privacidade",
        "os_targets": ["win11"],
        "min_build": 22000,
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
        "id": "w11_disable_content_delivery",
        "name": "Bloquear sugestões e apps promocionais",
        "description": "Evita sugestões no Menu Iniciar e instalação silenciosa de apps patrocinados.",
        "category": "Sistema e Debloat",
        "os_targets": ["win11"],
        "min_build": 22000,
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
        "id": "w11_disable_bing_search",
        "name": "Remover busca da web no Menu Iniciar",
        "description": "Mantém a busca do Iniciar focada apenas em arquivos e apps locais.",
        "category": "Sistema e Debloat",
        "os_targets": ["win11"],
        "min_build": 22000,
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
        "id": "w11_classic_context_menu",
        "name": "Menu de contexto clássico (estilo Win 10)",
        "description": "Exibe todas as opções imediatamente ao clicar com o botão direito.",
        "category": "Sistema e Debloat",
        "os_targets": ["win11"],
        "min_build": 22000,
        "profiles": ["balanced", "gamer", "competitive", "productivity"],
        "risk": "low",
        "evidence": "open_source",
        "requires_reboot": False,
        "source": "WinUtil / ReviOS (CLSID)",
        "changes": [
            {"root": "HKCU", "subkey": r"Software\Classes\CLSID\{86ca1aa0-34aa-4e8b-a509-50c905bae2a2}\InprocServer32", "name": "", "value": "", "reg_type": "REG_SZ"}
        ],
    },
    {
        "id": "w11_disable_widgets",
        "name": "Ocultar Widgets da barra de tarefas",
        "description": "Reduz processos web em segundo plano associados ao painel de Widgets.",
        "category": "Sistema e Debloat",
        "os_targets": ["win11"],
        "min_build": 22000,
        "profiles": ["balanced", "gamer", "competitive"],
        "risk": "low",
        "evidence": "documented",
        "requires_reboot": False,
        "source": "Windows 11 Taskbar Policy",
        "changes": [
            {"root": "HKCU", "subkey": r"Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced", "name": "TaskbarDa", "value": 0, "reg_type": "REG_DWORD"}
        ],
    },
    {
        "id": "w11_disable_copilot",
        "name": "Desativar integração Copilot",
        "description": "Desliga o botão e política do Copilot onde suportado na build.",
        "category": "Privacidade",
        "os_targets": ["win11"],
        "min_build": 22621,
        "profiles": ["gamer", "competitive"],
        "risk": "low",
        "evidence": "documented",
        "requires_reboot": True,
        "source": "Microsoft Policy — TurnOffWindowsCopilot",
        "changes": [
            {"root": "HKCU", "subkey": r"Software\Policies\Microsoft\Windows\WindowsCopilot", "name": "TurnOffWindowsCopilot", "value": 1, "reg_type": "REG_DWORD"}
        ],
    },
    {
        "id": "w11_enable_game_mode",
        "name": "Ativar Game Mode do Windows",
        "description": "Prioriza recursos do sistema para o jogo em foco.",
        "category": "CPU e GPU",
        "os_targets": ["win11"],
        "min_build": 22000,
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
        "id": "w11_enable_hags",
        "name": "Agendamento de GPU por hardware (HAGS)",
        "description": "Condicional: recomendado apenas quando suportado pela GPU e driver.",
        "category": "CPU e GPU",
        "os_targets": ["win11"],
        "min_build": 22000,
        "requires_capability": "hags",
        "profiles": ["gamer", "competitive"],
        "risk": "medium",
        "evidence": "documented",
        "requires_reboot": True,
        "source": "Microsoft WDDM / HAGS",
        "changes": [
            {"root": "HKLM", "subkey": r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers", "name": "HwSchMode", "value": 2, "reg_type": "REG_DWORD"}
        ],
    },
    {
        "id": "w11_disable_game_dvr",
        "name": "Desativar gravação oculta Game DVR",
        "description": "Evita captura contínua em segundo plano durante jogos.",
        "category": "CPU e GPU",
        "os_targets": ["win11"],
        "min_build": 22000,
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
        "id": "w11_disable_mouse_accel",
        "name": "Desativar aceleração do mouse (Enhance Pointer Precision)",
        "description": "Resposta linear 1:1 do cursor para jogos e precisão.",
        "category": "Periféricos",
        "os_targets": ["win11"],
        "min_build": 22000,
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
        "id": "w11_show_file_extensions",
        "name": "Mostrar extensões de arquivos",
        "description": "Exibe extensões reais (.exe, .bat, .zip) no Explorador.",
        "category": "Sistema e Debloat",
        "os_targets": ["win11"],
        "min_build": 22000,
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
        "id": "w11_reduce_menu_delay",
        "name": "Acelerar abertura de menus (0 ms)",
        "description": "Remove o atraso artificial de exibição de menus contextuais.",
        "category": "Sistema e Debloat",
        "os_targets": ["win11"],
        "min_build": 22000,
        "profiles": ["balanced", "gamer", "competitive", "productivity"],
        "risk": "low",
        "evidence": "documented",
        "requires_reboot": False,
        "source": "Windows Desktop MenuShowDelay",
        "changes": [
            {"root": "HKCU", "subkey": r"Control Panel\Desktop", "name": "MenuShowDelay", "value": "0", "reg_type": "REG_SZ"}
        ],
    },
]
