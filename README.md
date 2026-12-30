# VHub

Hub modular para Windows desenvolvido em Python + PyWebView + HTML/CSS/JS.

## Arquitetura (Fase 2 — Fundação e Central de Música)
- `core/`: caminhos em `%APPDATA%\VHub`, logs rotativos, configuração atômica com lock entre processos, trava de instância única (fail-safe), detecção de ambiente, elevação UAC (dev e `.exe`) e encerramento limpo.
- `api/`: pontes separadas (`hub_api.py` sem privilégio de Administrador e `optimizer_api.py` exclusivo para a janela elevada).
- `modules/`: módulos independentes — Central de Música (`modules/music/`) e base do banco de rollback SQLite (`modules/optimizer_db.py`) em modo `DRY_RUN` com motor LIFO pronto para handlers reais.
- `ui/skins/`: sistema de skins 100% isolado via variáveis `:root` (`tokens.css`), sem `!important` e com pasta `ui/assets/fonts/` para fontes personalizadas.
- `ui/components/player/skins/`: temas de players (ex.: `spotify.css`) isolados do resto do aplicativo.

## Como executar
```powershell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python main.py
```
