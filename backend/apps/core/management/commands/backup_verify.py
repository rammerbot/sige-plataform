"""
Verifica integridad de un respaldo (gzip + cabecera SQL).

  python manage.py backup_verify scripts/backups/sige_db_XXX.sql.gz
"""
from __future__ import annotations

import gzip
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Verifica que un archivo de backup sea legible"

    def add_arguments(self, parser):
        parser.add_argument("file", type=str)

    def handle(self, *args, **options):
        path = Path(options["file"])
        if not path.is_file():
            raise CommandError(f"No existe: {path}")

        size = path.stat().st_size
        if size < 100:
            raise CommandError(f"Archivo demasiado pequeño ({size} bytes)")

        try:
            if path.name.endswith(".gz"):
                with gzip.open(path, "rb") as f:
                    head = f.read(2048)
            else:
                head = path.read_bytes()[:2048]
        except OSError as e:
            raise CommandError(f"No se pudo leer/descomprimir: {e}") from e

        text = head.decode("utf-8", errors="replace")
        markers = ("PostgreSQL", "pg_dump", "CREATE", "SET", "--")
        if not any(m in text for m in markers):
            raise CommandError("El contenido no parece un dump SQL de PostgreSQL")

        self.stdout.write(self.style.SUCCESS(
            f"OK {path.name}: {size} bytes, cabecera SQL válida"
        ))
