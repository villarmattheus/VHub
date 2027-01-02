# Regras Permanentes do Projeto VHub / Villar Hub

Este arquivo é carregado automaticamente como regra permanente em todas as sessões deste repositório.

## 1. Fidelidade Total às Especificações e Referências Visuais
- Tudo o que o usuário solicitar é **requisito obrigatório**, não sugestão.
- **NÃO** substituir elementos solicitados por alternativas próprias.
- **NÃO** simplificar funcionalidades sem autorização explícita.
- **NÃO** alterar cores, fontes, ícones, dimensões ou espaçamentos especificados.
- **NÃO** modificar partes do projeto fora do escopo solicitado.
- **NÃO** entregar versão aproximada quando for pedida reprodução fiel.
- **NÃO** inventar detalhes que não existam na referência nem fingir que um requisito foi cumprido.
- Quando o usuário enviar imagem/captura de tela/referência visual, seguir rigorosamente as 6 etapas:
  1. **Análise** completa da referência (layout, dimensões, cores, tipografia, bordas, ícones, estados).
  2. **Especificação** concreta dos arquivos e alterações.
  3. **Implementação** fiel e integrada à arquitetura existente.
  4. **Comparação** real com a referência.
  5. **Correção** de todas as diferenças encontradas.
  6. **Validação final** + relatório explícito de qualquer limitação técnica real.

## 2. Regras Técnicas Permanentes do VHub
- **Idioma:** sempre responder em **Português (pt-BR)**, claro e objetivo.
- **Terminologia:** sempre usar **"Fase"** (não "Passo") para etapas do roadmap.
- **Stack fixa:** Python **3.12** + **PyWebView** + **HTML / CSS / JavaScript puro** (sem frameworks JS).
- **Visual oficial:** minimalista, bonito, agradável, técnico e profissional (**SEM iOS 26 e SEM Liquid Glass**). Grade com `20px`, cantos `6px`, bordas sutis, barras de rolagem ocultas visualmente.
- **Segurança obrigatória:**
  - CSP `'self'`, zero `innerHTML`, zero `!important`, zero `shell=True`, zero janelas pretas (`CREATE_NO_WINDOW`).
  - Hub principal sem privilégio Admin; ações privilegiadas isoladas e explícitas.
  - Nunca desativar Defender, Firewall, Windows Update, HVCI/Core Isolation ou mitigações automaticamente.
  - Nunca atualizar BIOS automaticamente nem executar `diskpart` / formatação destrutiva.
  - Nunca inventar IDs do WinGet (confirmar sempre com `winget show`/`winget search`) nem versões de drivers.
  - Nunca tocar no `WebView2 Runtime` ao remover o navegador Edge.

## 3. Processo e Controle de Pendências
- Preservar todos os módulos já construídos e funcionais.
- Ao terminar **qualquer fase**, **parar** antes de avançar para a próxima, apresentar o resumo completo (o que funcionou 100% + o que ficou pendente) e **atualizar `PENDENCIAS.md`**.
- **Nunca** declarar algo como testado ou concluído se não foi realmente verificado.
- Ao encerrar qualquer fase (após o resumo e a atualização de `PENDENCIAS.md`), exibir os arquivos alterados (`git status`) e perguntar se pode enviar direto para o GitHub via `git add`, `git commit` (com o nome da fase na mensagem) e `git push`. Só executar o envio após confirmação explícita do usuário.

## 4. Integração Funcional Completa e Fidelidade Total de Web Players
- **Prioridade máxima:** funcionalidade real e sincronização bidirecional verdadeira (`VHub ↔ Web Player original`) — **proibido** entregar botões decorativos ou mudanças apenas visuais.
- **Fonte da verdade:** o estado exibido no mini player deve sempre refletir o estado verdadeiro do player original (se um comando falhar, corrigir a interface e informar a falha).
- **Arquitetura modular por adaptadores:** manter núcleo compartilhado (`modules/music/base.py`, `manager.py`) e um adaptador isolado por serviço (`spotify.py`, `youtube.py`, `deezer.py`, `amazon.py`, `apple.py`, etc.). Adicionar um novo serviço não pode quebrar os já existentes.
- **Controles reais obrigatórios (quando suportados pelo serviço):** Play/Pause, Próxima/Anterior, Shuffle (com estado real), Repeat (off/context/track conforme o serviço), Volume real (sem perder o valor anterior ao mutar), Mute real, Barra de progresso e Seek real, Curtir/Descurtir e demais controles suportados pelo provedor.
- **Detecção de capacidades:** nunca fingir que um recurso não suportado funciona.
- **Segurança e sessão:** aproveitar a sessão autenticada do WebView sem armazenar senhas/tokens inseguros; nunca usar endpoints privados, contornar DRM ou comprometer a autenticação.
- **Fidelidade visual 1:1 do provedor:** respeitar fontes, ícones, cores, proporções, espaçamentos e estados observáveis do player original sem quebrar a identidade global dos demais módulos.
- **Diagnóstico e testes obrigatórios:** sempre diagnosticar a causa raiz antes de redesenhar; testar bidirecionalmente (`VHub → Web Player` e `Web Player → VHub`) e apresentar relatório final honesto separando concluído, parcial e indisponível.

## 5. Registro Permanente de Prompts do Usuário
- Todo prompt mestre ou especificação enviada pelo usuário deve ser **registrado separadamente e referenciado aqui**.
- Prompts curtos ficam diretamente nesta seção; prompts longos são salvos integralmente em `docs/prompts/` e indexados abaixo com resumo dos requisitos obrigatórios para consulta em todas as sessões.
- Nunca descartar, simplificar ou esquecer requisitos registrados em `GEMINI.md` ou `docs/prompts/`.

### Índice de Prompts Salvos
- **[VHub Music Center](docs/prompts/vhub_music_center.md)** (salvo integralmente) — Transformar a seção `Música` no **VHub Music Center** preservando os players existentes (Spotify, YouTube Music, Deezer, Amazon Music + futuro Apple Music) e mantendo a separação absoluta da Central de Áudio (proibido EQ, Bass/Vocal Boost, Loudness, limiter, dispositivos de saída/entrada, sample rate, bit depth, balanço, áudio espacial, drivers). Navegação interna com 10 áreas (`Visão geral`, `Streaming`/`Gerenciar Serviços`, `Rádio` / VHub Radio, `Biblioteca musical` + `Organizar minha biblioteca`, `Descobrir` + Pesquisa universal, `Letras e artistas`, `Fila de reprodução` / Minha Fila, `Estatísticas` / Meu Universo Musical, `Podcasts e audiobooks` + sons ambientes/concentração, `Configurações`), recursos exclusivos (`VHub Gaming Music`, `VHub Smart Music`, `VHub Jukebox`, `VHub Music Overlay`, atalhos globais, Sleep Timer, Visualizador musical, `VHub Now Playing`), integração Windows (teclas multimídia, SMTC, bandeja) e arquitetura modular **VHub Music Engine**, em 6 fases internas (Estrutura → Conteúdo → Descoberta → Experiência Personalizada → Recursos Exclusivos → Expansão). **⚠️ Conflito pendente de confirmação:** o prompt menciona "Liquid Glass / iOS 26", mas a Seção 2 deste `GEMINI.md` proíbe ambos — manter visual oficial do VHub até decisão explícita do usuário.
