@echo off
setlocal

rem Runs the OpenSpec command line tool in a throwaway Node.js container: OpenSpec needs Node.js 22.20 or newer,
rem and the planner keeps every tool in containers. The npm cache lives in a named volume, otherwise each call
rem would download the package again.
cd /d "%~dp0"

docker run --rm -e OPENSPEC_TELEMETRY=0 -e NPM_CONFIG_UPDATE_NOTIFIER=false -v "%cd%:/work" -v finance-planner-openspec-npm:/root/.npm -w /work node:24-alpine npx --yes @fission-ai/openspec@2.3.0 %*
exit /b %errorlevel%
