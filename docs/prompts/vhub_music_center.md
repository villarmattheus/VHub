# PROMPT MESTRE — DESENVOLVIMENTO DO VHUB MUSIC CENTER

> Salvo integralmente conforme a Seção 5 de `GEMINI.md`.
> **Observação de conflito de regra visual:** este texto veio de outra IA e cita "Liquid Glass / iOS 26", mas a regra permanente vigente em `GEMINI.md` determina **visual minimalista, técnico e profissional (SEM iOS 26 e SEM Liquid Glass)**. Aguarda confirmação explícita do usuário caso deseje alterar o padrão visual global.

## 1. CONTEXTO DO PROJETO

Você está trabalhando no desenvolvimento do **VHub**, um aplicativo multifuncional para Windows, construído com arquitetura modular e identidade visual premium inspirada no Liquid Glass do iOS 26.

Dentro do VHub existe uma seção chamada **Música**, que deverá evoluir para uma central completa de entretenimento musical, denominada:

# VHUB MUSIC CENTER

O objetivo é transformar a seção atual de Música em uma central musical avançada, robusta, moderna, intuitiva e diferenciada, integrando diversos serviços de streaming, rádios online, biblioteca musical local, descoberta musical, podcasts, estatísticas e recursos exclusivos.

A proposta não é desenvolver outro Spotify, Deezer ou YouTube Music.

A proposta é criar um ambiente que centralize e organize a experiência musical do usuário no Windows, utilizando serviços existentes e acrescentando funcionalidades próprias do VHub.

O resultado deverá parecer um produto profissional, e não simplesmente uma página com vários botões que abrem sites.

---

## 2. REGRA FUNDAMENTAL: PRESERVAR O QUE JÁ EXISTE

A seção Música já possui funcionalidades implementadas.

Atualmente, existem integrações com:

- Spotify.
- YouTube Music.
- Deezer.
- Amazon Music.
- Apple Music planejado para uma etapa futura.

Esses serviços já possuem players próprios integrados à aplicação.

**É EXPRESSAMENTE PROIBIDO substituir, remover, quebrar ou reimplementar desnecessariamente essas integrações.**

O desenvolvimento deverá partir do código existente.

Antes de modificar qualquer coisa:

1. Analise a implementação atual da seção Música.
2. Identifique como funcionam os players incorporados.
3. Identifique como funciona o player inferior compartilhado atualmente.
4. Identifique como os serviços são inicializados e alternados.
5. Analise o sistema de navegação.
6. Identifique os componentes visuais reutilizáveis.
7. Verifique a arquitetura e as dependências existentes.

A implementação deverá preservar as funcionalidades atuais e acrescentar as novas funcionalidades de maneira incremental.

Não reescreva todo o módulo sem necessidade.

Não modifique módulos não relacionados à Central de Música.

---

## 3. IDENTIDADE VISUAL E EXPERIÊNCIA

O VHub utiliza uma identidade visual global inspirada no Liquid Glass do iOS 26.

A Central de Música deverá respeitar rigorosamente essa identidade.

Características esperadas:

- Interface escura e elegante.
- Efeitos de transparência e desfoque.
- Superfícies com aparência de vidro.
- Cards modernos.
- Bordas discretas.
- Cantos arredondados.
- Animações suaves.
- Transições naturais.
- Ícones consistentes.
- Tipografia moderna.
- Hierarquia visual bem definida.
- Excelente aproveitamento do espaço disponível.

A interface precisa transmitir qualidade de um aplicativo comercial profissional.

Evite:
- Telas vazias.
- Cards excessivamente grandes.
- Informações desorganizadas.
- Muitos botões sem hierarquia.
- Repetição desnecessária de funcionalidades.
- Elementos visuais exagerados.
- Barras laterais adicionais desnecessárias.
- Interfaces que pareçam páginas web improvisadas.

A navegação da Central de Música deve ser organizada internamente, sem transformar cada funcionalidade em uma nova aba da barra lateral principal do VHub.

O design deve ser consistente em todas as páginas.

---

# 4. ESTRUTURA PRINCIPAL DO VHUB MUSIC CENTER

Criar uma navegação interna com as seguintes áreas:

1. Visão geral.
2. Streaming.
3. Rádio.
4. Biblioteca musical.
5. Descobrir.
6. Letras e artistas.
7. Fila de reprodução.
8. Estatísticas.
9. Podcasts e audiobooks.
10. Configurações.

Essas áreas deverão pertencer à seção Música do VHub.

Não criar módulos independentes na barra lateral principal.

## 4.1. VISÃO GERAL

Criar uma página inicial que funcione como painel principal da Central de Música.

Ela deverá apresentar:

- Música atualmente em reprodução, quando disponível.
- Serviço utilizado.
- Histórico de reprodução recente.
- Serviços conectados.
- Acesso rápido aos favoritos.
- Playlists.
- Rádios favoritas.
- Recomendações musicais.
- Novos lançamentos.
- Acesso à biblioteca local.
- Acesso à fila de reprodução.
- Conteúdos recentemente adicionados.

A organização deverá ser dinâmica e aproveitar bem o espaço da janela.

O usuário deverá conseguir acessar rapidamente os principais recursos sem precisar navegar por diversas páginas.

## 4.2. STREAMING — SERVIÇOS MUSICAIS

Manter os serviços atualmente integrados.

### Serviços existentes

- Spotify.
- YouTube Music.
- Deezer.
- Amazon Music.

### Serviços planejados

- Apple Music.
- SoundCloud.
- TIDAL.
- Qobuz.
- Bandcamp.

Cada serviço deverá possuir um card próprio, com:

- Logotipo.
- Nome.
- Estado da conexão.
- Estado de disponibilidade.
- Botão para abrir.
- Identificação do tipo de integração.

Criar uma área chamada **Gerenciar Serviços**, na qual o usuário poderá visualizar e administrar suas plataformas.

### Tipos de integração

Cada serviço deverá ser classificado de acordo com suas possibilidades reais:

**Integração por API/SDK:** permite utilizar os recursos oficialmente disponibilizados, conforme autorização.

**Player incorporado:** utiliza o player oficial disponibilizado pelo serviço.

**Integração externa:** abre o aplicativo ou site oficial.

Não presumir que todos os serviços oferecem os mesmos recursos.

Antes de desenvolver integrações novas, verificar a documentação oficial, os requisitos de autenticação, as permissões, os limites de uso e as condições de reprodução.

Não utilizar mecanismos não autorizados para contornar limitações das plataformas.

---

# 5. VHUB RADIO — RÁDIOS ONLINE

Criar uma área completa de rádios pela internet.

O usuário deverá encontrar estações de rádio do Brasil e de outros países.

### Recursos

- Pesquisa por nome.
- Pesquisa por país.
- Pesquisa por cidade.
- Pesquisa por idioma.
- Pesquisa por gênero musical.
- Rádios populares.
- Rádios internacionais.
- Rádios brasileiras.
- Rádios favoritas.
- Histórico de reprodução.
- Inclusão manual de URLs de transmissão.
- Reprodução em segundo plano.
- Exibição de nome da estação.
- Exibição de logotipo ou capa, quando disponível.
- Exibição de música e artista, quando a transmissão disponibilizar metadados.

### Categorias musicais

- Pop.
- Rock.
- Eletrônica.
- House.
- Techno.
- Trance.
- Jazz.
- Clássica.
- Sertanejo.
- Funk.
- Rap.
- Trap.
- MPB.
- Lo-fi.
- Relaxamento.
- Outros gêneros.

### Integração sugerida

Avaliar a utilização do Radio Browser como catálogo de estações.

Permitir também que o usuário adicione estações personalizadas.

O sistema deverá verificar a disponibilidade das transmissões e apresentar erros de conexão de maneira compreensível.

---

# 6. BIBLIOTECA MUSICAL LOCAL

Criar uma biblioteca que permita reproduzir músicas armazenadas diretamente no computador.

Essa funcionalidade é fundamental, pois a Central de Música não deverá depender exclusivamente de serviços online.

### Formatos desejados

- MP3.
- FLAC.
- WAV.
- AAC.
- ALAC.
- OGG.
- Opus.

A implementação dependerá dos decodificadores e bibliotecas de áudio disponíveis na arquitetura do projeto.

### Organização

Permitir organizar músicas por:

- Artista.
- Álbum.
- Gênero.
- Ano.
- Pasta.
- Favoritos.
- Últimas reproduções.
- Playlists.

### Funcionalidades

- Adicionar pastas à biblioteca.
- Monitorar pastas selecionadas.
- Importar arquivos.
- Pesquisar músicas.
- Identificar capas.
- Ler metadados.
- Ler tags ID3.
- Organizar álbuns.
- Detectar arquivos duplicados utilizando hash.
- Criar playlists.
- Salvar playlists M3U.
- Adicionar músicas aos favoritos.
- Histórico de reprodução.
- Reprodução aleatória.
- Repetição de música, álbum ou playlist.

### Organização inteligente

Criar um recurso chamado **Organizar minha biblioteca**.

Ele deverá identificar possíveis problemas:

- Arquivos sem capa.
- Artistas não identificados.
- Álbuns sem informações.
- Nomes inconsistentes.
- Metadados incompletos.
- Arquivos duplicados.

O sistema poderá sugerir correções.

Nenhum arquivo original deverá ser alterado ou removido sem autorização explícita do usuário.

### Player exclusivo para músicas locais

Existe a possibilidade de criar futuramente um player expandido, visualmente diferenciado e mais completo, exclusivamente para os arquivos da biblioteca local.

Esse player NÃO deverá substituir os players dos serviços de streaming.

Também não deverá se transformar em um novo player universal para todas as plataformas.

A implementação poderá ficar para uma etapa posterior.

---

# 7. DESCOBERTA MUSICAL

Criar uma área chamada **Descobrir**.

Seu objetivo é permitir que o usuário encontre novos conteúdos musicais sem precisar acessar manualmente vários serviços.

### Lançamentos

- Novos singles.
- Novos álbuns.
- Lançamentos recentes.
- Artistas em destaque.
- Novidades brasileiras.
- Novidades internacionais.

### Explorar gêneros

Criar categorias de descoberta para:

- Pop.
- Rock.
- Sertanejo.
- Funk.
- Rap.
- Trap.
- Eletrônica.
- Jazz.
- MPB.
- Clássica.
- Lo-fi.
- Outros estilos.

### Artistas relacionados

Ao selecionar um artista, apresentar, quando houver dados disponíveis:

- Biografia.
- Álbuns.
- Discografia.
- Músicas populares.
- Artistas semelhantes.
- Gêneros musicais relacionados.

### Pesquisa universal

Criar um mecanismo de pesquisa que procure músicas entre os serviços conectados.

Exemplo:

O usuário pesquisa uma música.

O VHub apresenta as correspondências encontradas no Spotify, YouTube Music, Deezer, Apple Music e outros serviços compatíveis.

Cada resultado deverá identificar sua plataforma de origem.

Ao selecionar uma correspondência, abrir a reprodução pelo mecanismo oficial daquele serviço.

Não simular resultados inexistentes nem prometer acesso a catálogos que não estejam disponíveis por integração autorizada.

---

# 8. LETRAS E INFORMAÇÕES SOBRE MÚSICAS

Criar uma página de letras e informações musicais.

### Letras

- Exibição das letras.
- Sincronização com a reprodução, quando disponível.
- Destaque da linha atual.
- Rolagem automática.
- Modo de tela cheia.
- Navegação confortável.

### Informações musicais

Apresentar:

- Nome da música.
- Artista.
- Álbum.
- Ano.
- Gênero.
- Capa.
- Biografia.
- Outros lançamentos do artista.
- Artistas relacionados.

Utilizar fontes autorizadas e respeitar as condições de utilização dos conteúdos.

Não realizar raspagem indiscriminada de letras protegidas por direitos autorais.

---

# 9. FILA DE REPRODUÇÃO

Criar uma área chamada **Minha Fila**.

Ela deverá apresentar músicas atualmente programadas e próximas reproduções, quando os serviços disponibilizarem essas informações.

### Recursos

- Visualizar fila.
- Adicionar música à fila.
- Remover música.
- Reordenar itens por arrastar.
- Reproduzir em seguida.
- Limpar fila.
- Salvar fila como playlist, quando permitido.
- Identificar a origem de cada música.

Permitir representar músicas provenientes de diferentes serviços, biblioteca local e rádios.

Entretanto, não presumir que todos os serviços permitem controlar uma fila externa.

Quando uma plataforma não oferecer determinada operação, disponibilizar somente as ações oficialmente suportadas.

---

# 10. ESTATÍSTICAS MUSICAIS

Criar um painel chamado **Meu Universo Musical**.

O objetivo é acompanhar os hábitos musicais do usuário.

### Indicadores

- Total de horas reproduzidas.
- Número de músicas ouvidas.
- Artista mais ouvido.
- Música mais reproduzida.
- Álbum favorito.
- Gênero predominante.
- Serviço mais utilizado.
- Histórico diário.
- Histórico mensal.
- Evolução dos hábitos musicais.

### Retrospectiva mensal e anual

Criar uma retrospectiva musical semelhante à experiência de retrospectivas de plataformas de streaming.

Exibir:

- Top 10 músicas.
- Top 10 artistas.
- Gêneros favoritos.
- Álbuns mais ouvidos.
- Horas reproduzidas.
- Evolução em comparação ao período anterior.
- Descobertas musicais.

Permitir exportar a retrospectiva como imagem.

### Privacidade e precisão

Armazenar os dados localmente por padrão.

As estatísticas deverão identificar suas fontes.

Não inventar informações ou contabilizar reproduções que não possam ser verificadas.

Se determinado serviço não disponibilizar histórico suficiente, informar essa limitação.

---

# 11. PODCASTS, AUDIOBOOKS E SONS AMBIENTES

Criar uma área para diferentes tipos de conteúdo sonoro.

### Podcasts

- Pesquisa de programas.
- Pesquisa de episódios.
- Assinaturas.
- Feeds RSS.
- Histórico.
- Continuação de reprodução.
- Controle de velocidade.
- Temporizador.
- Favoritos.

### Audiobooks

- Biblioteca de audiolivros.
- Organização de arquivos.
- Marcadores de posição.
- Retomar de onde parou.
- Controle de velocidade.
- Temporizador.
- Histórico.

### Sons ambientes

Disponibilizar categorias como:

- Chuva.
- Floresta.
- Oceano.
- Lareira.
- Cafeteria.
- Natureza.
- Vento.
- Sons relaxantes.

### Sons para concentração

- White Noise.
- Pink Noise.
- Brown Noise.
- Sons para estudo.
- Sons para concentração.

Utilizar conteúdos próprios, licenciados ou fornecidos pelo usuário.

---

# 12. RECURSOS EXCLUSIVOS DO VHUB

Essas funcionalidades são importantes para diferenciar o VHub de aplicativos convencionais de música.

## 12.1. VHub Gaming Music

Integrar a Central de Música com a biblioteca e o launcher de jogos do VHub.

Possibilidades:

- Criar perfis musicais por jogo.
- Associar playlists a jogos.
- Definir uma plataforma de música preferida por jogo.
- Abrir a música ou playlist escolhida ao iniciar determinado jogo, quando a integração permitir.
- Criar perfis para jogos competitivos.
- Criar perfis para jogos de exploração.
- Criar perfis para jogos de corrida.
- Criar perfis para jogos de terror.
- Automatizar ações conforme os jogos iniciados.

Não alterar automaticamente o volume global do Windows. Esse tipo de gerenciamento pertence à Central de Áudio.

## 12.2. VHub Smart Music

Criar um sistema inteligente de recomendações.

Ele deverá utilizar informações disponíveis e autorizadas para sugerir:

- Músicas.
- Artistas.
- Álbuns.
- Playlists.
- Gêneros.
- Novas descobertas.

Criar perfis de atividade:

- Trabalhar.
- Jogar.
- Estudar.
- Relaxar.
- Treinar.
- Descansar.

As recomendações poderão evoluir conforme o histórico e as preferências do usuário.

## 12.3. VHub Jukebox

Criar um modo de reprodução compartilhada.

O usuário poderá iniciar uma sessão e gerar:

- Código de acesso.
- QR Code.
- Link local de participação, quando aplicável.

Outras pessoas na mesma rede poderão acessar a sessão e solicitar músicas.

O proprietário terá controle sobre:

- Aprovar solicitações.
- Rejeitar solicitações.
- Reorganizar a fila.
- Remover músicas.
- Encerrar a sessão.

Criar proteções para evitar acessos não autorizados.

A reprodução deverá respeitar as permissões da plataforma musical utilizada.

## 12.4. VHub Music Overlay

Criar um mini painel flutuante opcional.

Ele poderá permanecer visível sobre jogos ou outros programas.

Mostrar:

- Música atual.
- Artista.
- Capa.
- Serviço de origem.
- Pausar.
- Reproduzir.
- Próxima faixa.
- Música anterior, quando suportada.

Permitir personalização de:

- Posição.
- Tamanho.
- Transparência.
- Visibilidade.
- Ativação e desativação.

O Overlay deverá utilizar os controles disponíveis na integração ativa, sem criar outro player de streaming independente.

## 12.5. Atalhos globais

Permitir configurar atalhos de teclado para:

- Reproduzir.
- Pausar.
- Próxima música.
- Música anterior.
- Favoritar.
- Abrir a Central de Música.
- Abrir a fila.

Os atalhos deverão respeitar conflitos com outros programas.

## 12.6. Sleep Timer

Criar um temporizador para encerrar a reprodução.

Opções sugeridas:

- 15 minutos.
- 30 minutos.
- 45 minutos.
- 60 minutos.
- Tempo personalizado.

Oferecer uma opção de redução gradual do volume antes de encerrar, somente quando a operação puder ser realizada de maneira apropriada pela própria reprodução e sem assumir o controle global dos dispositivos de áudio.

## 12.7. Visualizador musical

Criar visualizadores gráficos relacionados à música:

- Espectro de frequências.
- Barras animadas.
- Ondas.
- Visualização dinâmica.
- Animações reativas à música.
- Tela cheia.
- Diferentes estilos visuais.

O visualizador deverá utilizar apenas sinais ou dados que possam ser acessados legitimamente.

Não implementar equalização, processamento de efeitos ou gerenciamento de dispositivos como parte desse recurso.

## 12.8. VHub Now Playing

Criar notificações de reprodução.

Quando uma música mudar, exibir:

- Capa.
- Nome.
- Artista.
- Serviço utilizado.

Permitir personalizar notificações e desativá-las.

---

# 13. INTEGRAÇÃO COM O WINDOWS

Integrar a Central de Música ao ambiente Windows.

Implementar, conforme compatibilidade:

- Teclas multimídia.
- Windows System Media Transport Controls (SMTC).
- Informações da faixa nos controles de mídia do Windows.
- Notificações.
- Ícone na bandeja do sistema.
- Reprodução em segundo plano.
- Inicialização automática opcional.
- Minimização para a bandeja.
- Atalhos globais.

A integração deverá respeitar as características da tecnologia utilizada pelo projeto.

Não quebrar as sessões de reprodução já implementadas.

---

# 14. CONFIGURAÇÕES DA CENTRAL DE MÚSICA

Criar uma página de configurações própria.

Ela deverá permitir gerenciar:

**Serviços**
- Conexões.
- Autenticações.
- Preferências de plataformas.
- Disponibilidade.

**Biblioteca**
- Pastas monitoradas.
- Importação.
- Organização.
- Metadados.
- Preferências de reprodução local.

**Experiência**
- Aparência específica da seção.
- Notificações.
- Atalhos.
- Overlay.
- Sleep Timer.

**Privacidade**
- Histórico.
- Estatísticas.
- Limpeza dos dados locais.
- Exportação de informações.

**Automação**
- Perfis musicais.
- Integração com jogos.
- Horários.
- Regras de reprodução.

---

# 15. ARQUITETURA INTERNA — VHUB MUSIC ENGINE

Criar uma estrutura interna modular chamada **VHub Music Engine**.

Ela deverá centralizar a organização das funcionalidades musicais sem criar dependências desnecessárias entre serviços.

Estrutura conceitual:

- Music Core: mecanismo central.
- Streaming Manager: gerenciamento dos provedores.
- Provider Adapters: adaptadores específicos.
- Local Library Manager: biblioteca local.
- Radio Manager: rádios online.
- Playlist Manager: playlists.
- Queue Manager: fila de reprodução.
- Music History: histórico.
- Discovery Engine: descoberta musical.
- Lyrics Manager: letras.
- Statistics Engine: estatísticas.
- Podcast Manager: podcasts.
- Audiobook Manager: audiobooks.
- Notification Manager: notificações.
- Gaming Music Integration: integração com jogos.
- Music Overlay Manager: painel flutuante.
- Automation Manager: automações.

Cada provedor deverá possuir suas próprias capacidades.

Criar um sistema que permita identificar quais operações são suportadas por cada serviço.

Não exigir que todos os serviços ofereçam as mesmas funcionalidades.

A arquitetura precisa permitir adicionar novos serviços futuramente sem reescrever todo o mecanismo.

---

# 16. REGRA ABSOLUTA: NÃO MISTURAR MÚSICA COM A CENTRAL DE ÁUDIO

Este é um dos requisitos mais importantes de todo o projeto.

O VHub possuirá uma Central de Áudio separada da Central de Música.

A Central de Música será responsável por conteúdo, reprodução, streaming, biblioteca, rádio, descoberta e entretenimento.

A Central de Áudio será responsável por configurações técnicas do áudio do Windows e dos dispositivos conectados.

### FUNCIONALIDADES PROIBIDAS NA CENTRAL DE MÚSICA

Não implementar dentro da Central de Música:

- Equalizador gráfico de áudio.
- Bass Boost.
- Vocal Boost.
- Loudness Equalization.
- Efeitos de áudio.
- Limiter.
- Processamento global do som.
- Gerenciamento de dispositivos de saída.
- Gerenciamento de microfones.
- Seleção de dispositivos de entrada.
- Formatos de áudio do Windows.
- Taxa de amostragem.
- Profundidade de bits.
- Balanço esquerdo/direito.
- Áudio espacial.
- Modo exclusivo.
- Configurações de drivers.
- Configurações gerais de som do Windows.

Tudo isso deverá pertencer exclusivamente à Central de Áudio.

A Central de Música poderá futuramente se comunicar com a Central de Áudio quando necessário, mas seus módulos deverão permanecer separados.

Não duplicar funcionalidades.

### DIFERENÇA IMPORTANTE

O visualizador musical está aprovado.

Ele é um recurso visual de entretenimento, não um estúdio de áudio.

A biblioteca local e seu mecanismo de reprodução também estão aprovados.

---

# 17. SEGUNDA REGRA ABSOLUTA: NÃO SUBSTITUIR OS PLAYERS EXISTENTES

O VHub já possui players próprios integrados às plataformas musicais.

O trabalho para desenvolver essas integrações foi considerável.

Portanto:

- Preservar os players existentes.
- Preservar o funcionamento dos serviços.
- Preservar a integração atual.
- Preservar o player inferior e suas dimensões atuais.
- Não criar outro player grande que substitua o atual.
- Não duplicar desnecessariamente controles de reprodução.
- Não modificar a experiência de navegação dos serviços sem necessidade.

O player inferior poderá continuar apresentando os controles que já existem.

Um player diferenciado e expandido poderá ser criado exclusivamente para a reprodução dos arquivos da biblioteca local, em uma etapa posterior.

Essa possibilidade não autoriza substituir os players de streaming.

---

# 18. SEGURANÇA, PRIVACIDADE E ESTABILIDADE

A Central de Música deverá seguir os padrões de qualidade do restante do VHub.

Requisitos:

- Armazenamento seguro de credenciais.
- Gerenciamento seguro de tokens.
- Não salvar senhas em texto puro.
- Não acessar contas sem autorização.
- Respeitar os termos dos serviços.
- Respeitar direitos autorais.
- Não contornar DRM.
- Não utilizar scraping não autorizado.
- Não excluir arquivos originais automaticamente.
- Não alterar configurações globais do Windows.
- Não executar tarefas pesadas continuamente.
- Não prejudicar o desempenho do computador.
- Tratar erros de conexão.
- Tratar falhas de autenticação.
- Permitir recuperar conexões.
- Preservar a biblioteca local.
- Minimizar consumo de memória e CPU.

A aplicação deverá continuar funcionando mesmo quando determinados serviços estiverem indisponíveis.

---

# 19. ORDEM DE DESENVOLVIMENTO

Executar a implementação em etapas.

### FASE 1 — ESTRUTURA E EXPERIÊNCIA

- Analisar o módulo atual.
- Melhorar a organização da tela.
- Criar navegação interna.
- Criar Visão Geral.
- Criar página de Streaming.
- Criar Gerenciador de Serviços.
- Preservar todas as integrações existentes.

### FASE 2 — CONTEÚDO MUSICAL

- Biblioteca local.
- VHub Radio.
- Playlists.
- Fila de reprodução.
- Histórico.

### FASE 3 — DESCOBERTA

- Pesquisa universal.
- Descoberta musical.
- Artistas.
- Álbuns.
- Lançamentos.
- Letras.

### FASE 4 — EXPERIÊNCIA PERSONALIZADA

- Estatísticas.
- Retrospectivas.
- Podcasts.
- Audiobooks.
- Sons ambientes.
- Visualizador musical.

### FASE 5 — RECURSOS EXCLUSIVOS

- VHub Gaming Music.
- VHub Smart Music.
- VHub Jukebox.
- VHub Music Overlay.
- Atalhos globais.
- Sleep Timer.
- VHub Now Playing.

### FASE 6 — EXPANSÃO

- Novos serviços.
- Melhorias de integração.
- Novas fontes de rádio.
- Melhorias de pesquisa.
- Novas formas de descoberta.
- Aprimoramentos de desempenho.

As etapas poderão ser ajustadas conforme a arquitetura e as dependências reais do projeto, mas nenhuma funcionalidade existente deverá ser sacrificada para adicionar novas.

---

# 20. CRITÉRIOS DE ACEITAÇÃO

A implementação só deverá ser considerada satisfatória quando:

1. Todos os serviços existentes continuarem funcionando.
2. Nenhuma integração anterior tiver sido quebrada.
3. A interface estiver consistente com o Liquid Glass do VHub.
4. A navegação estiver organizada.
5. A Biblioteca Local funcionar.
6. O VHub Radio funcionar.
7. Os recursos de descoberta utilizarem dados reais disponíveis.
8. As funcionalidades incompatíveis com determinados serviços forem tratadas corretamente.
9. As estatísticas não inventarem dados.
10. O sistema funcionar sem depender de todos os provedores estarem online.
11. As novas integrações respeitarem as APIs oficiais.
12. O desempenho continuar adequado.
13. A Central de Música não possuir funcionalidades de configuração técnica da Central de Áudio.
14. Os players existentes permanecerem preservados.
15. O projeto continuar modular e preparado para expansão.

---

# 21. INSTRUÇÕES FINAIS PARA A IA DE DESENVOLVIMENTO

Não trate esta solicitação como a criação de uma página visual isolada.

O objetivo é desenvolver uma Central de Música funcional, integrada ao VHub, com arquitetura consistente, boa experiência de utilização e possibilidade de expansão.

Antes de começar, analise profundamente o projeto existente.

Identifique os componentes, os serviços, os mecanismos de reprodução e as dependências.

Depois, organize a implementação em etapas, preservando as funcionalidades atuais.

Não invente APIs, permissões ou capacidades de serviços.

Quando uma integração não for tecnicamente possível ou não for autorizada, explique a limitação e implemente uma alternativa compatível.

Não simule funcionalidades que não funcionam.

Não implemente botões decorativos que não executem suas ações.

Não remova funcionalidades existentes.

Não reescreva módulos inteiros desnecessariamente.

Não misture a Central de Música com a Central de Áudio.

Não crie um novo player universal grande para substituir os players já integrados.

O projeto deverá resultar em uma experiência premium, funcional, intuitiva e verdadeiramente útil.

**VISÃO FINAL:**

O VHub Music Center deverá ser o centro de comando da experiência musical do computador, reunindo serviços de streaming, músicas locais, rádios, descoberta musical, letras, estatísticas, podcasts, automações e recursos exclusivos em um único ambiente.

A intenção é criar algo que vá além de um simples agregador de plataformas musicais e ofereça funcionalidades próprias que diferenciem o VHub de outros aplicativos multifuncionais para Windows.

Desenvolva pensando em qualidade de produto, estabilidade, desempenho, modularidade, facilidade de utilização e expansão futura.
