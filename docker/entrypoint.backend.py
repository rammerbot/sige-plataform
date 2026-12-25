#!/usr/bin/env python
"""Entrypoint SIGE: espera Postgres, migrate con candado, arranca comando."""
import os
import socket
import subprocess
import sys
import time


def wait_for_postgres(host: str, port: int, attempts: int = 90) -> None:
    print(f"==> Esperando Postgres en {host}:{port}...", flush=True)
    for i in range(attempts):
        try:
            with socket.create_connection((host, port), timeout=2):
                print("==> Postgres disponible", flush=True)
                return
        except OSError:
            time.sleep(1)
            if i % 10 == 9:
                print(f"==> Aún esperando Postgres... ({i+1}/{attempts})", flush=True)
    print("ERROR: Postgres no respondió a tiempo", flush=True)
    sys.exit(1)


def run_migrate() -> None:
    print("==> Aplicando migraciones (con candado)...", flush=True)
    script = r"""
import os, sys, time
os.environ.setdefault(
    "DJANGO_SETTINGS_MODULE",
    os.environ.get("DJANGO_SETTINGS_MODULE", "config.settings.development"),
)
import django
django.setup()
from django.db import connection
from django.core.management import call_command

LOCK_ID = 87451203

def acquire():
    with connection.cursor() as c:
        while True:
            c.execute("SELECT pg_try_advisory_lock(%s)", [LOCK_ID])
            if c.fetchone()[0]:
                return
            print("==> Otro proceso está migrando, esperando...", flush=True)
            time.sleep(2)

def release():
    with connection.cursor() as c:
        c.execute("SELECT pg_advisory_unlock(%s)", [LOCK_ID])

acquire()
try:
    # makemigrations best-effort (no tumba el arranque si una app falla)
    for app in ("production", "marketing", "data_imports", "integrations", "notifications", "security"):
        try:
            call_command("makemigrations", app, interactive=False, verbosity=0)
        except Exception as e:
            print(f"==> makemigrations {app} omitido: {e}", flush=True)
    call_command("migrate", interactive=False, verbosity=1)
    settings_mod = os.environ.get("DJANGO_SETTINGS_MODULE", "")
    if "production" in settings_mod and "development" not in settings_mod:
        call_command("collectstatic", interactive=False, verbosity=0, clear=False)
        print("==> collectstatic OK", flush=True)
    print("==> Migraciones OK", flush=True)
finally:
    release()
"""
    result = subprocess.run([sys.executable, "-c", script], check=False)
    if result.returncode != 0:
        print("ERROR: migrate falló", flush=True)
        sys.exit(result.returncode)


def main() -> None:
    print("==> SIGE backend entrypoint", flush=True)
    host = os.environ.get("POSTGRES_HOST", "db")
    port = int(os.environ.get("POSTGRES_PORT", "5432"))
    wait_for_postgres(host, port)
    if os.environ.get("RUN_MIGRATE", "1") == "1":
        run_migrate()
    else:
        print("==> RUN_MIGRATE=0, se omite migrate", flush=True)
    if not sys.argv[1:]:
        print("ERROR: no se indicó comando", flush=True)
        sys.exit(1)
    print(f"==> Arrancando: {' '.join(sys.argv[1:])}", flush=True)
    os.execvp(sys.argv[1], sys.argv[1:])


if __name__ == "__main__":
    main()
