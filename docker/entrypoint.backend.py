#!/usr/bin/env python
"""Entrypoint multiplataforma: espera Postgres, migra (opcional) y ejecuta el comando."""
import os
import socket
import subprocess
import sys
import time


def wait_for_postgres(host: str, port: int, attempts: int = 90) -> None:
    print(f"==> Esperando Postgres en {host}:{port}...", flush=True)
    for _ in range(attempts):
        try:
            with socket.create_connection((host, port), timeout=2):
                print("==> Postgres disponible", flush=True)
                return
        except OSError:
            time.sleep(1)
    print("ERROR: Postgres no respondió a tiempo", flush=True)
    sys.exit(1)


def run_migrate() -> None:
    print("==> Aplicando migraciones...", flush=True)
    result = subprocess.run(
        [sys.executable, "manage.py", "migrate", "--noinput", "--verbosity", "1"],
        check=False,
    )
    if result.returncode != 0:
        print("ERROR: migrate falló", flush=True)
        sys.exit(result.returncode)
    print("==> Migraciones OK", flush=True)


def main() -> None:
    print("==> SIGE backend entrypoint", flush=True)
    host = os.environ.get("POSTGRES_HOST", "db")
    port = int(os.environ.get("POSTGRES_PORT", "5432"))
    wait_for_postgres(host, port)

    # Solo el servicio backend aplica migraciones (evita race con celery)
    if os.environ.get("RUN_MIGRATE", "0") == "1":
        run_migrate()
    else:
        print("==> RUN_MIGRATE!=1, se omite migrate", flush=True)

    if not sys.argv[1:]:
        print("ERROR: no se indicó comando a ejecutar", flush=True)
        sys.exit(1)
    print(f"==> Arrancando: {' '.join(sys.argv[1:])}", flush=True)
    os.execvp(sys.argv[1], sys.argv[1:])


if __name__ == "__main__":
    main()
