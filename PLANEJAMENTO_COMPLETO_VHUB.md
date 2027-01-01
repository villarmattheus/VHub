# VHub / Villar Hub — Planejamento Completo Consolidado (Para Análise Externa)

> **Como usar este arquivo:** cole todo o conteúdo abaixo em outra IA para que ela entenda o projeto inteiro (o que já está pronto, as regras técnicas e todas as ideias antigas + novas), sem duplicar nem inventar nada fora da realidade.

---

## 1. Visão Geral & Regras Fixas do Projeto
- **Nome:** VHub / Villar Hub
- **Objetivo:** Hub desktop completo para Windows 10 e Windows 11, útil tanto para usuários técnicos quanto para **leigos (30+)**, distribuído no final como um instalador único **`VHub-Setup.exe`**.
- **Stack real:** Python **3.12** + **PyWebView 5.3.2** + **HTML / CSS / JavaScript puro** (sem frameworks JS).
- **Visual oficial:** minimalista, bonito, agradável, técnico e profissional (**SEM iOS 26 e SEM Liquid Glass**). Grade padronizada com `20px` de espaçamento, cantos `6px`, bordas sutis, barras de rolagem ocultas visualmente.
- **Regras de segurança e código:**
  - CSP `'self'`, zero `innerHTML`, zero `!important`, zero `shell=True`, zero janelas pretas (`CREATE_NO_WINDOW`).
  - Nunca inventar IDs do WinGet nem versões de drivers.
  - Nunca desativar Defender, Firewall, Windows Update, HVCI/Core Isolation ou mitigações automaticamente.
  - Nunca atualizar BIOS automaticamente nem rodar `diskpart` / formatação destrutiva.
  - Sempre priorizar APIs oficiais e reversibilidade (rollback real).
  - Separar janelas quando necessário: Hub principal (sem Admin) vs. `Otimização (Admin)`.

## 2. O Que Já Está Construído e Validado (Fases 0 a 6)
- **Fase 0 — Núcleo:** `core/` (`paths.py`, `config.py` com lock entre processos, `environment.py`, `privileges.py`, `single_instance.py`, `logger.py`, `lifecycle.py`), rollback SQLite LIFO, player **Spotify** 1:1 com tema próprio e animação otimista (0 ms).
- **Fase 1 — Scanner (`modules/scanner/`):** Win 10/11 + edição/build/UBR, CPU, GPU (fabricante/VRAM/codec AMF/NVENC/QSV/driver), RAM, discos NVMe/SSD/HDD via Registro, sensores nativos (`LibreHardwareMonitorLib` v0.9.6 + `PawnIO` + `--sensor-helper`), tela inicial com 4 cards quadrados (CPU, GPU, RAM, SSD).
- **Fase 2 — Motor de Ações & Rollback (`modules/system_actions/`):** `run_silent()`, `create_restore_point()`, `registry_ops.py`, `RollbackEngine` LIFO real (registro, serviço, plano de energia, tarefa, hibernação).
- **Fase 3 — Diagnóstico & Sensores (`modules/diagnostics/`):** saúde, uptime, top RAM, SFC/DISM silenciosos (Admin), `CPU °C` sem Admin via `--sensor-helper`, temperatura de SSD/NVMe (`BlackSharp.Core.dll`).
- **Fase 4 — Limpeza & Inicialização (`modules/cleaner/`, `modules/startup/`):** Temp, Windows Temp, Lixeira, cache Windows Update/navegadores, arquivos grandes e duplicatas SHA-256; inicialização com todas as 6 fontes nativas (9/9 sincronizado com o Gerenciador de Tarefas) + auditoria extra `RunOnce`/`Winlogon`.
- **Fase 5 — Otimização Máxima (`modules/optimizer/`):** perfis separados Win 10 e Win 11 sem placebos, `capabilities.py`, auditoria de serviços (A–F, 293 Win32 + 418 drivers separados), tarefas agendadas, Appx provisionados, DISM, remoção do navegador Edge preservando WebView2, instalador de navegadores, energia/TRIM/Pagefile, MSI Mode individual com rollback, pausa oficial do Windows Update, presets JSON.
- **Fase 6 — Central Windows (`modules/post_install/`):**
  - `Aplicativos (WinGet)`: layout estilo Loja (Opção 2), **127 itens** (`124` WinGet validados ao vivo + `3` apps oficiais de GPU AMD/NVIDIA/Intel), categorias (`Todos`, `Instalados`, `Recomendados` + 7), detecção real de instalados, busca, ordenação compacta (`Padrão`, `A–Z`, `Z–A`), perfis, Favoritos e Listas Personalizadas em modal, exportar/importar JSON com **seletor nativo do Windows**, fila sequencial com progresso/cancelar/retry/ponto de restauração.
  - `Drivers e Atualizações`: 3 cards limpos (GPU com versão amigável real `26.12.1` + última verificação do Adrenalin + botão do app oficial; CPU/Chipset; Placa-mãe com rede/áudio/BT; BIOS oculta da UI), links oficiais (AMD RX direto no modelo, NVIDIA pt-BR, Intel Arc pt-BR), busca/instalação no **Windows Update** (tudo pendente, Admin para instalar), e atualizações **WinGet** (pt-BR/EN) com botão **`Atualizar todos`**.
  - `Desinstalador Limpo`: lista programas desktop reais, abre desinstalador oficial (trata `WinError 740` com UAC oficial), varredura segura de sobras em AppData/ProgramData com confirmação e bloqueio de pastas protegidas.
  - `Guia USB Bootável`: passo a passo para leigos (30+), tecla de boot da placa-mãe detectada automaticamente, checklist e links oficiais Microsoft (Win 10 e Win 11).

**Pendências adiadas da Fase 6 (salvas em `PENDENCIAS.md`):**
- Ícones/logos reais dos 127 apps (`ui/assets/icons/`, passada visual final).
- Cores temáticas por fabricante em Drivers (`data-vendor` já pronto: AMD vermelho, Intel azul, NVIDIA verde).
- Tutorial separado de BIOS.
- Comparação automática de nova versão de GPU (limite externo: fabricantes não expõem API pública local).
- Extensão futura: backup de drivers + histórico de alterações + **Cemitério de programas** (apps sem uso há meses).

---

## 3. Onde Estamos Agora
- **Fase 7 — Central de Música completa (em andamento):**
  - ✅ Spotify
  - ✅ YouTube Music (`modules/music/youtube.py` + `youtube.css` + botão `YT`, com exclusividade automática)
  - ⏭️ Falta: **Deezer → Amazon Music → Apple Music** (e teste real do YouTube Music).

---

## 4. Todas as Fases e Ideias Restantes (Sem Duplicatas, Por Prioridade)

### Bloco A — Utilidades Essenciais & Detetive do PC (Alta Prioridade)
1. **Fase 7 (concluir):** Central de Música (`Deezer → Amazon Music → Apple Music`).
2. **Fase 8:** Clima Dinâmico *(widget inferior esquerdo já posicionado, temas por condição climática)*.
3. **Fase 9:** Área de Transferência + Expansor *(histórico pesquisável texto/imagem, favoritos, modelos/snippets, categorias e atalhos)*.
4. **Fase 10:** Central de Rede e Internet *(Speedtest manual em Mbps, **histórico de velocidade**, ping, Wi-Fi, troca rápida de DNS, Resetar Rede / Limpar DNS, consumo por app)*.
5. **Fase 11:** Buscador Instantâneo & Launcher Universal (`Alt + Espaço`) + **Villar Quick Actions** *(painel flutuante de ações rápidas)*.
6. **Detetive do PC:**
   - **“Por que travou?”** *(grava histórico leve de CPU, RAM, disco e temperaturas em segundo plano)*.
   - **Alerta de desperdício** *(ex.: monitor 144 Hz rodando em 60 Hz, RAM abaixo da velocidade anunciada)*.
   - **Diário de mudanças** *(anota programas, drivers e atualizações instalados para descobrir quando um problema começou)*.
   - **Tradutor de erros** *(explica telas azuis/BSOD e códigos do Windows em português simples)*.
   - **“Quem acordou meu PC?”** *(mostra o que tirou o Windows da suspensão)*.
   - **Relatório Técnico do PC** *(exportação em PDF e HTML)*.
   - **Detector de poeira** *(compara temperaturas atuais com meses atrás no mesmo tipo de uso)*.
7. **Central de Saúde dos Discos** *(SMART, temperatura, horas ligado, desgaste de SSD, alertas preventivos)*.
8. **Central de Energia e Bateria** *(perfis Economia/Equilibrado/Desempenho/Personalizado, notebook na tomada vs. bateria, saúde/histórico da bateria, **timer de desligamento**, **desligar ao terminar download/render** e **custo estimado na conta de luz em R$**)*.

### Bloco B — Tela, Periféricos, Privacidade & Backup
9. **Central de Monitores e Tela** *(resolução, Hz, múltiplos monitores, HDR, escala/orientação, perfis ICC, luz noturna, diagnóstico, **teste de pixel morto** e **resgate de janelas fora da tela**)*.
10. **Central de Periféricos + Testador Visual** *(identificar mouse/teclado/headset/controle, DPI quando suportado, bateria sem fio, **testar teclas, clique duplo, microfone, webcam, som e controles/dead zones**)*.
11. **Central Bluetooth** *(pareados, status, bateria quando disponível, histórico, atalhos nativos)*.
12. **Central de Privacidade e Segurança** *(permissões câmera/mic/localização, **aviso de qual app está usando câmera/mic**, **alerta quando algo novo inicia com o Windows**, status Defender/Firewall e **Botão de Privacidade** que muta mic, minimiza tudo e bloqueia a tela)*.
13. **Central de Backup e Restauração + Perfil Completo do PC** *(pastas, configs do VHub, **Villar App Config** de programas compatíveis, **saves de jogos**, agendamento, **contador de dias sem backup com teste de integridade** e receita pós-formatação completa)*.
14. **Prontuário do PC** *(peças, garantias, notas fiscais e data da última limpeza)*.
15. **Central de Impressoras e Scanners** *(status, fila, cancelar impressões, diagnóstico)*.
16. **Central de Ambiente Seguro** *(verificar/facilitar Windows Sandbox e virtualização com explicação de requisitos/limites)*.
17. **Central de Compatibilidade do PC** *(requisitos de jogos/apps, DirectX, HDR, virtualização e **detector de gargalo**)*.

### Bloco C — Mídia, Jogos, Produtividade & Performance
18. **Fase 12:** Canivete Suíço de Arquivos e Mídia *(FFmpeg, Pillow, PDF, **OCR/copiar texto da tela**, rembg, **Desbloqueador "Quem está usando esse arquivo?"**, **renomear em lote, organizar pastas, compactar/extrair com pré-visualização**)*.
19. **Fase 13:** Baixador Universal de Vídeos *(`yt-dlp` + FFmpeg)*.
20. **Fase 14:** Gravação, Replay & Print *(1440p 60fps — AMF/NVENC/QSV + FFmpeg)*.
21. **Fase 15:** Central de Jogos & Emulação + **Modo Jogo / Foco** *(1 clique, reversível)* + **Gerenciador de Saves** + **Overlay de Desempenho em Jogos** *(estilo MSI Afterburner/RTSS usando `PresentMon` Intel sem injeção + sensores LHM/PawnIO; 3 presets visuais, cantos, escala, opacidade, atalho global `Ctrl+Shift+O`)*.
22. **Central de Benchmark ("Antes e Depois")** *(medir FPS/frametime/CPU/GPU/RAM/°C, histórico e relatório comparando antes e depois de ajustes)*.
23. **Fase 16:** Central de Áudio *(mixer, MIDI/VST, remoção de ruído, Equalizer APO/PEACE)*.
24. **Fase 17:** Futebol / Jogos ao Vivo *(widget inferior direito já pronto, estilo 365Scores)*.
25. **Espaços de Trabalho & Salvar Sessão** *(reabrir conjuntos de programas nas mesmas posições)*.
26. **Central de Foco** *(sessões de concentração, silenciar notificações, bloqueio temporário de apps, histórico)*.
27. **Central RGB** *(integração via APIs oficiais quando disponíveis)*.
28. **Retrospectiva do Mês** *(horas ligado, app mais usado, temperatura máxima)*.

### Bloco D — Automação, IA, Celular & Controle Remoto
29. **Villar Smart Profiles (Perfis Inteligentes)** *(Gamer, Estudo, Filme, Reunião, Criativo, Trabalho — mudam energia, volume, áudio, tela, notificações e apps)*.
30. **Villar Automation (Central de Automações)** *(construtor visual de regras: gatilhos → condições → ações, com histórico e confirmação para ações sensíveis)*.
31. **Fase 18:** Controle por Voz Offline *(wake word + Vosk/Faster-Whisper + `thefuzz`)*.
32. **Villar AI Assistant** *(usa os dados reais dos módulos para responder em português simples; diferencia diagnóstico, sugestão e ação executável — nunca altera nada sem autorização)*.
33. **Fase 19:** Controle Remoto Mobile / Stream Deck via QR Code *(FastAPI/WebSocket + PIN, **envio de arquivos Wi-Fi por QR Code** e **aviso no celular quando tarefa demorada acabar**)*.
34. **Central de Controle Remoto (Rede/LAN)** *(Wake-on-LAN, suspensão/desligamento autorizado entre PCs cadastrados)*.

### Final — Instalador & Acabamento
- **`VHub-Setup.exe` único** *(pede Admin 1 vez, instala `PawnIO`, `FFmpeg`, `yt-dlp`, `PresentMon` e dependências em 1 barra de progresso)*.
- **1ª abertura:** tela de boas-vindas polida + varredura completa de hardware e sensores *(sem ficar pedindo UAC toda hora depois)*.
- **Auto-Update** do próprio VHub.
- **Alertas Inteligentes silenciosos** *(SSD > 90%, temperatura alta, pendência crítica)*.
- **Passada visual final** *(logos/ícones reais dos 127 apps, cores temáticas por fabricante em Drivers e acabamento minimalista)*.

---

## 5. Pergunta para Análise
Com base em todo este planejamento, na stack (**Python 3.12 + PyWebView + HTML/CSS/JS puro**) e nas regras acima:
1. Essa ordem de fases/blocos está ideal ou você recomenda reordenar algum módulo por dependência técnica ou valor real para o usuário?
2. Algum item está redundante, inviável em Python/Windows ou merece atenção especial (segurança, anti-cheat, APIs, performance)?
3. Quais 3–5 melhorias de arquitetura você sugeriria antes de seguirmos da **Fase 7** em diante?

---

## 6. Revisão Arquitetural e Recomendações Registradas (Sem Implementação Ainda)

> **Status:** apenas documentado para orientar as próximas fases. Nenhuma alteração de código autorizada nesta etapa.

### 6.1. Sequência Revisada por Dependências Técnicas
1. Consolidação da arquitetura **Villar Core** *(aprimorando/reaproveitando o que já existe — nunca duplicando)*.
2. Conclusão da **Central de Música** *(Fase 7)*.
3. **Rede e conectividade** *(Fase 10)*.
4. **Launcher, Quick Actions e Área de Transferência** *(Fases 9 e 11)*.
5. **Telemetria e Detetive do PC** *(histórico, alertas, saúde dos discos, energia)*.
6. **Dispositivos, periféricos e privacidade**.
7. **Backup e recuperação**.
8. **Ferramentas de arquivos e mídia** *(Fases 12 e 13)*.
9. **Jogos, gravação, benchmark e desempenho** *(Fases 14 e 15 + Overlay `PresentMon`)*.
10. **Áudio e produtividade** *(Fase 16 + Espaços de Trabalho + Foco)*.
11. **Smart Profiles e Automations**.
12. **Assistente de IA e controle por voz** *(Fase 18)*.
13. **Controle remoto mobile** *(Fase 19)*.
14. **Distribuição e acabamento** *(`VHub-Setup.exe`, Auto-Update, visual final)*.

*(Fases independentes podem avançar em paralelo quando não houver dependências.)*

### 6.2. Cinco Pilares do Villar Core (Analisar Antes de Implementar)
- **Capability Registry:** expandir o `capabilities.py` existente para centralizar hardware, drivers, SO, recursos e compatibilidade.
- **Action Registry & Permission Manager:** centralizar ações executáveis, privilégios, confirmação, auditoria e rollback.
- **Event System & Telemetry Engine:** centralizar eventos e métricas para reutilização entre todos os módulos.
- **Background Job Manager:** gerenciar tarefas longas em segundo plano com progresso, cancelamento, erros e recuperação.
- **Unified Data & Transaction Manager:** ampliar o SQLite (`rollback.db` e históricos), persistência, backup, migrações, transações e reversibilidade.

### 6.3. Segurança & WebView
- Interface principal sem Admin; processos privilegiados isolados.
- Validar todas as mensagens da ponte JS ↔ Python e a origem de todo conteúdo web.
- Nunca expor APIs administrativas a páginas externas.
- IPC autenticado com ACLs restritivas.
- Preservar CSP `'self'`, nunca usar `shell=True`, nunca criar execução genérica irrestrita de comandos.

### 6.4. Dependências & Distribuição
- Avaliar atualização futura do `PyWebView 5.3.2` *(manter Python 3.12 salvo justificativa técnica documentada)*.
- Verificar dependências nativas, registrar licenças de terceiros, verificar integridade/assinaturas de executáveis externos.
- Assinar digitalmente artefatos próprios, separar componentes opcionais no instalador e implementar atualização segura com reversão.

### 6.5. Limitações Conhecidas (Nunca Apresentar Estimativa Como Medição Exata)
- Identificação automática de poeira *(estimativa por tendência térmica)*.
- Detecção de pixels mortos *(assistida visualmente pelo usuário)*.
- Velocidade anunciada (XMP/EXPO) vs. configurada da RAM *(nem sempre legível de forma universal)*.
- Identificação de apps usando câmera e microfone *(depende do que o Windows expõe via Registro/CapabilityAccessManager)*.
- Consumo de internet por processo *(requer ETW/WinPcap ou APIs restritas)*.
- Estimativa de gasto energético em R$ *(cálculo aproximado, não leitura de tomada)*.
- Desligamento automático ao terminar tarefas *(detecção por processo/rede pode variar por app)*.
- Compatibilidade de overlays com anti-cheats *(priorizar `PresentMon`/ETW sem injeção; `Borderless` recomendado)*.

### 6.6. Regras de Preservação
- Manter **Python 3.12**, **PyWebView**, **HTML/CSS/JS puro**, visual **minimalista e profissional**, compatibilidade **Windows 10 e 11**, regras de segurança/rollback e **todos os módulos já construídos**.
