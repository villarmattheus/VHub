@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion
title VHub - Salvar no GitHub
cd /d "%~dp0"

echo ==================================================
echo           VHub - Enviar para o GitHub
echo ==================================================
echo.

where git >nul 2>&1
if errorlevel 1 (
    echo [ERRO] O Git nao foi encontrado neste computador.
    goto :fim
)

git rev-parse --is-inside-work-tree >nul 2>&1
if errorlevel 1 (
    echo [ERRO] Coloque este arquivo dentro da pasta Downloads\VHub.
    goto :fim
)

set "TEM_ARQUIVOS=0"
for /f "delims=" %%i in ('git status --porcelain -uall') do (
    set "TEM_ARQUIVOS=1"
)

set "TEM_COMMITS=0"
for /f "delims=" %%i in ('git log @{u}..HEAD --oneline 2^>nul') do (
    set "TEM_COMMITS=1"
)

if "!TEM_ARQUIVOS!"=="0" if "!TEM_COMMITS!"=="0" (
    echo Nenhuma alteracao nova encontrada.
    echo Seu GitHub ja esta 100%% atualizado.
    goto :fim
)

if "!TEM_ARQUIVOS!"=="1" (
    echo Arquivos novos ou alterados que vao subir:
    echo Legenda: [??] Novo   [M] Alterado   [A] Adicionado   [D] Apagado
    echo --------------------------------------------------
    git -c "core.quotepath=false" status --short -uall
    echo --------------------------------------------------
    echo.
)

if "!TEM_COMMITS!"=="1" (
    echo Versoes ja salvas aguardando envio:
    echo --------------------------------------------------
    git log @{u}..HEAD --oneline
    echo --------------------------------------------------
    echo.
)

set "CONFIRMA="
set /p "CONFIRMA=Deseja enviar tudo isso para o GitHub agora? (S/N): "
if defined CONFIRMA set "CONFIRMA=!CONFIRMA: =!"
if /i not "!CONFIRMA!"=="S" (
    echo.
    echo Envio cancelado. Nada foi enviado para o GitHub.
    goto :fim
)

echo.
if "!TEM_ARQUIVOS!"=="1" (
    set "DATA_ATUAL=%date%"
    set "HORA_ATUAL=%time:~0,5%"
    set "HORA_ATUAL=!HORA_ATUAL: =0!"

    echo [1/3] Preparando arquivos...
    git add .
    if errorlevel 1 goto :erro

    git diff --cached --quiet
    if errorlevel 1 (
        echo [2/3] Salvando versao...
        git commit -m "Atualizacao VHub - !DATA_ATUAL! !HORA_ATUAL!"
        if errorlevel 1 goto :erro
    )
)

echo [3/3] Enviando para o GitHub...
git push
if errorlevel 1 goto :erro

echo.
echo ==================================================
echo   SUCESSO - Tudo salvo e enviado para o GitHub.
echo ==================================================
goto :fim

:erro
echo.
echo ==================================================
echo   [ERRO] Nao foi possivel concluir o envio.
echo   Verifique a mensagem acima e tente novamente.
echo ==================================================

:fim
echo.
pause
endlocal
