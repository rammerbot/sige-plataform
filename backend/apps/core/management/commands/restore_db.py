"""
Restaura un respaldo .sql o .sql.gz sobre la BD configurada.

ADVERTENCIA: sobrescribe datos.

  python manage.py restore_db /backups/sige_db_XXX.sql.gz --confirm RESTORE
"""
from __future__ import annotations

import gzip
import os
import subprocess
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Restaura PostgreSQL desde .sql / .sql.gz"

    def add_arguments(self, parser):
        parser.add_argument("file", type=str, help="Ruta al respaldo")
        parser.add_argument(
            "--confirm",
            default="",
            help="Debe ser exactamente RESTORE para ejecutar",
        )

    def handle(self, *args, **options):
        if options["confirm"] != "RESTORE":
            raise CommandError(
                "Operación destructiva. Re-ejecute con --confirm RESTORE"
            )

        path = Path(options["file"])
        if not path.is_file():
            raise CommandError(f"No existe: {path}")

        db = settings.DATABASES["default"]
        if "postgresql" not in db.get("ENGINE", ""):
            raise CommandError("Solo PostgreSQL")

        env = os.environ.copy()
        if db.get("PASSWORD"):
            env["PGPASSWORD"] = str(db["PASSWORD"])

        if path.name.endswith(".gz"):
            sql = gzip.open(path, "rb").read()
        else:
            sql = path.read_bytes()

        cmd = [
            "psql",
            "-h", str(db.get("HOST") or "localhost"),
            "-p", str(db.get("PORT") or "5432"),
            "-U", str(db.get("USER") or "postgres"),
            "-d", str(db.get("NAME") or "sige"),
            "-v", "ON_ERROR_STOP=1",
        ]
        self.stdout.write(f"==> Restaurando {path} → {db.get('NAME')}…")
        try:
            proc = subprocess.run(cmd, input=sql, env=env, capture_output=True, check=False)
        except FileNotFoundError as e:
            raise CommandError("psql no está en PATH") from e

        if proc.returncode != 0:
            raise CommandError(f"psql falló: {proc.stderr.decode(errors='replace')[:2000]}")

        self.stdout.write(self.style.SUCCESS("Restauración completada"))
