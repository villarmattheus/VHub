# VHub / Villar Hub — Planejamento & Pendências Oficiais

Arquivo salvo no repositório para garantir que **nenhuma ideia ou pendência se perca** entre conversas.
**Diretriz visual oficial:** minimalista, bonito, técnico e profissional *(sem iOS 26 / sem Liquid Glass — aguardando confirmação se quiser mudar)*.
**Stack atual:** Python 3.12 + PyWebView + HTML/CSS/JS puro.

---

## Fase 6 — Central Windows (concluída funcionalmente)
- [ ] Ícones/logos reais dos 127 apps em `Aplicativos (WinGet)` *(passada visual final; usar assets locais em `ui/assets/icons/`)*
- [ ] Cores temáticas por fabricante em `Drivers e Atualizações` *(passada visual final; `data-vendor` já pronto)*
- [ ] Tutorial separado de BIOS *(detecção pronta em `environment_check.py`, oculta da UI)*
- [ ] Comparação automática de nova versão de GPU *(limite externo das fabricantes)*
- [ ] Extensão futura da Central de Drivers *(backup de drivers + histórico de alterações)*
- [ ] Extensão futura do Desinstalador Limpo: **Cemitério de programas** *(apps sem uso há meses e espaço ocupado)*

---

## Bloco A — Diagnóstico, Detetive do PC & Utilidades Essenciais (ALTA PRIORIDADE)
- [x] **Fase 7 — Players ancorados (5/5 aprovados):** `Spotify`, `YouTube Music`, `Deezer`, `Amazon Music` e `Apple Music` (ancoragem nativa Win32 via `dock_embed.py`, cor dinâmica da capa no Apple Music via `MusicKit`)
- [ ] **Fase 7 — VHub Music Center (Etapa 1 pronta para teste visual):**
  - [x] Prompt mestre salvo integralmente em `docs/prompts/vhub_music_center.md` e indexado em `GEMINI.md`
  - [x] Etapa 1 — Estrutura e Experiência: `VHub Music Engine` (`modules/music/engine.py`), histórico local real (`%APPDATA%\VHub\music_history.json`), navegação interna com as 10 áreas, `Visão geral`, `Streaming`, `Gerenciar Serviços` (matriz real de capacidades) e `Configurações` (`Limpar histórico local`)
  - [x] Validação visual/funcional em runtime da Etapa 1 aprovada pelo usuário (`commit 30bb070`)
  - [x] Etapa 2 — Conteúdo Musical: `VHub Radio` (`radio.py`, testado e aprovado pelo usuário), Biblioteca local (`local_library.py`, servidor loopback `127.0.0.1` + Range, duplicados por SHA-256, `Organizar minha biblioteca`, playlists + M3U), `Minha Fila` (`queue_manager.py`) — *concluída; teste prático de arquivos locais pendente para quando houver faixas no PC*
  - [ ] Etapa 3 — Descoberta: Pesquisa universal, Descobrir, Letras e artistas
  - [ ] Etapa 4 — Experiência Personalizada: `Meu Universo Musical` (estatísticas/retrospectiva exportável), Podcasts (RSS), Audiobooks, Sons ambientes, Visualizador musical
  - [ ] Etapa 5 — Recursos Exclusivos: `VHub Gaming Music`, `VHub Smart Music`, `VHub Jukebox`, `VHub Music Overlay`, atalhos globais, Sleep Timer, `VHub Now Playing`
  - [ ] Etapa 6 — Expansão: SoundCloud, TIDAL, Qobuz, Bandcamp (avaliando suporte oficial)
- [ ] **Fase 8:** Clima Dinâmico *(widget inferior esquerdo já posicionado)*
- [ ] **Fase 9:** Área de Transferência + Expansor *(histórico pesquisável, favoritos, modelos/snippets, categorias e atalhos)*
- [ ] **Fase 10:** Central de Rede e Internet *(Speedtest manual em Mbps, **histórico de velocidade**, ping, Wi-Fi, troca rápida de DNS, Resetar Rede / Limpar DNS, consumo por app)*
- [ ] **Fase 11:** Buscador Instantâneo & Launcher Universal (`Alt + Espaço`) + **Villar Quick Actions** *(painel flutuante de ações rápidas)*
- [ ] **Detetive do PC (novo bloco de alto valor):**
  - [ ] **“Por que travou?”** *(grava histórico leve de CPU, RAM, disco e temperaturas em segundo plano)*
  - [ ] **Alerta de desperdício** *(ex.: monitor 144 Hz rodando em 60 Hz, RAM abaixo da velocidade anunciada)*
  - [ ] **Diário de mudanças** *(anota programas, drivers e atualizações instalados para saber quando um problema começou)*
  - [ ] **Tradutor de erros** *(explica telas azuis/BSOD e códigos do Windows em português simples)*
  - [ ] **“Quem acordou meu PC?”** *(mostra o que tirou o Windows da suspensão)*
  - [ ] **Relatório Técnico do PC** *(exportação em PDF e HTML)*
  - [ ] **Detector de poeira** *(compara temperaturas atuais com meses atrás no mesmo tipo de uso)*
- [ ] **Central de Saúde dos Discos** *(SMART, temperatura, horas ligado, desgaste de SSD, alertas preventivos)*
- [ ] **Central de Energia e Bateria** *(perfis, notebook na tomada vs. bateria, saúde/histórico da bateria, **timer de desligamento**, **desligar ao terminar download/render** e **custo estimado na conta de luz em R$**)*

---

## Bloco B — Tela, Periféricos, Privacidade & Backup
- [ ] **Central de Monitores e Tela** *(resolução, Hz, múltiplos monitores, HDR, escala/orientação, perfis ICC, luz noturna, diagnóstico, **teste de pixel morto** e **resgate de janelas fora da tela**)*
- [ ] **Central de Periféricos + Testador Visual** *(identificar mouse/teclado/headset/controle, DPI quando suportado, bateria sem fio, **testar teclas, clique duplo, microfone, webcam, som e controles/dead zones**)*
- [ ] **Central Bluetooth** *(pareados, status, bateria quando disponível, histórico, atalhos nativos)*
- [ ] **Central de Privacidade e Segurança** *(permissões de câmera/microfone/localização, **aviso de qual app está usando câmera/mic**, **alerta quando algo novo inicia com o Windows**, status Defender/Firewall e **Botão de Privacidade** que muta mic, minimiza tudo e bloqueia a tela)*
- [ ] **Central de Backup e Restauração + Perfil Completo do PC** *(pastas, configs do VHub, **Villar App Config** de programas compatíveis, **saves de jogos**, agendamento, **contador de dias sem backup com teste de integridade** e receita pós-formatação completa)*
- [ ] **Prontuário do PC** *(peças, garantias, notas fiscais e data da última limpeza)*
- [ ] **Central de Impressoras e Scanners** *(status, fila, cancelar impressões, diagnóstico)*
- [ ] **Central de Ambiente Seguro** *(verificar/facilitar Windows Sandbox e virtualização com explicação de requisitos/limites)*
- [ ] **Central de Compatibilidade do PC** *(requisitos de jogos/apps, DirectX, HDR, virtualização e **detector de gargalo**)*

---

## Bloco C — Mídia, Jogos, Produtividade & Performance
- [ ] **Fase 12:** Canivete Suíço de Arquivos e Mídia *(FFmpeg, Pillow, PDF, **OCR/copiar texto da tela**, rembg, **Desbloqueador "Quem está usando esse arquivo?"**, **renomear em lote, organizar pastas, compactar/extrair com pré-visualização**)*
- [ ] **Fase 13:** Baixador Universal de Vídeos *(`yt-dlp` + FFmpeg)*
- [ ] **Fase 14:** Gravação, Replay & Print *(1440p 60fps — AMF/NVENC/QSV + FFmpeg)*
- [ ] **Fase 15:** Central de Jogos & Emulação + **Modo Jogo / Foco** + **Gerenciador de Saves** + **Overlay de Desempenho em Jogos** *(estilo MSI Afterburner/RTSS usando `PresentMon` Intel sem injeção + sensores LHM/PawnIO)*
- [ ] **Central de Benchmark ("Antes e Depois")** *(medir FPS/frametime/CPU/GPU/RAM/°C, histórico e relatório comparando antes e depois de ajustes)*
- [ ] **Fase 16:** Central de Áudio *(mixer, MIDI/VST, remoção de ruído, Equalizer APO/PEACE)*
- [ ] **Fase 17:** Futebol / Jogos ao Vivo *(widget inferior direito já pronto, estilo 365Scores)*
- [ ] **Espaços de Trabalho & Salvar Sessão** *(reabrir conjuntos de programas nas mesmas posições)*
- [ ] **Central de Foco** *(sessões de concentração, silenciar notificações, bloqueio temporário de apps, histórico)*
- [ ] **Central RGB** *(integração por APIs oficiais quando disponíveis)*
- [ ] **Retrospectiva do Mês** *(horas ligado, app mais usado, temperatura máxima)*

---

## Bloco D — Automação, IA, Celular & Controle Remoto
- [ ] **Villar Smart Profiles (Perfis Inteligentes)** *(Gamer, Estudo, Filme, Reunião, Criativo, Trabalho — mudam energia, volume, áudio, tela, notificações e apps)*
- [ ] **Villar Automation (Central de Automações)** *(construtor visual de regras: gatilhos → condições → ações, com histórico e confirmação para ações sensíveis)*
- [ ] **Fase 18:** Controle por Voz Offline *(wake word + Vosk/Faster-Whisper + `thefuzz`)*
- [ ] **Villar AI Assistant** *(usa os dados reais dos módulos para responder em português simples; diferencia diagnóstico, sugestão e ação executável — nunca altera nada sem autorização)*
- [ ] **Fase 19:** Controle Remoto Mobile / Stream Deck via QR Code *(FastAPI/WebSocket + PIN, **envio de arquivos Wi-Fi por QR Code** e **aviso no celular quando tarefa demorada acabar**)*
- [ ] **Central de Controle Remoto (Rede/LAN)** *(Wake-on-LAN, suspensão/desligamento autorizado entre PCs cadastrados)*

---

## Final — Instalador & Acabamento
- [ ] `VHub-Setup.exe` único *(pede Admin 1 vez, instala `PawnIO`, `FFmpeg`, `yt-dlp`, `PresentMon` e dependências em 1 barra de progresso)*
- [ ] 1ª abertura com tela de boas-vindas polida + varredura completa de hardware e sensores *(sem ficar pedindo UAC toda hora depois)*
- [ ] Estratégia final de UAC no `VHub-Setup.exe`
- [ ] Auto-Update do próprio VHub
- [ ] Passada visual final *(logos, ícones, cores temáticas e acabamento)*
