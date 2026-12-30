# VHub

Hub modular para Windows desenvolvido em Python + PyWebView + HTML/CSS/JS.

## Arquitetura (Fase 1 — Fundação)
- `core/`: caminhos em `%APPDATA%\VHub`, logs rotativos, configuração atômica, trava de instância única, detecção de ambiente, elevação UAC e encerramento limpo.
- `api/`: pontes separadas (`hub_api.py` sem privilégio de Administrador e `optimizer_api.py` exclusivo para a janela elevada).
- `modules/`: módulos independentes (começando pela base do banco de rollback SQLite em modo `DRY_RUN`).
- `ui/skins/`: sistema de skins 100% isolado via variáveis `:root` (`tokens.css`), sem `!important` e com pasta `ui/assets/fonts/` para fontes personalizadas.
- `ui/components/player/skins/`: temas de players (ex.: `spotify.css`) isolados do resto do aplicativo.

## Como executar
```powershell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python main.py
```
