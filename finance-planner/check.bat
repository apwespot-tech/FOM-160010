@echo off
setlocal

rem Runs every check of the planner in containers and stops at the first failure.
rem It stands in for CI: workflow files would have to live in the root of the shared course repository.
cd /d "%~dp0"

echo [1/7] Building the API and interface images
docker compose build api web
if errorlevel 1 goto failed

echo [2/7] Starting the database for the API checks
docker compose up -d --wait db
if errorlevel 1 goto failed

echo [3/7] Ruff
docker compose run --rm --no-deps api ruff check --no-cache .
if errorlevel 1 goto failed

echo [4/7] Migrations match the models
docker compose run --rm --no-deps api python manage.py makemigrations --check --dry-run
if errorlevel 1 goto failed

echo [5/7] pytest
rem Own database name: a parallel "docker compose exec api pytest" keeps its own test database.
docker compose run --rm --no-deps -e POSTGRES_DB=check api pytest -q
if errorlevel 1 goto failed

echo [6/7] ESLint and Vitest
docker compose run --rm --no-deps web sh -c "npm run lint && npm run test"
if errorlevel 1 goto failed

echo [7/7] Type check and build of the interface
docker compose run --rm --no-deps web npm run build
if errorlevel 1 goto failed

echo All checks passed
exit /b 0

:failed
echo Check failed, see the output above
exit /b 1
