"""
Respaldo de base de datos PostgreSQL (Bloque A – CA-17).

Uso:
  python manage.py backup_db
  python manage.py backup_db --output /backups/manual.sql.gz
  python manage.py backup_db --retention-days 14

Dentro de Docker:
  docker compose exec backend python manage.py backup_db
"""
from __future__ import annotations

import gzip
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Crea un respaldo gzip de PostgreSQL"

    def add_arguments(self, parser):
        parser.add_argument(
            "--output",
            default="",
            help="Ruta del archivo .sql.gz (default: BACKUP_DIR/sige_db_<stamp>.sql.gz)",
        )
        parser.add_argument(
            "--dir",
            default=os.environ.get("BACKUP_DIR", str(Path(settings.BASE_DIR).parent / "scripts" / "backups")),
            help="Directorio de respaldos",
        )
        parser.add_argument(
            "--retention-days",
            type=int,
            default=int(os.environ.get("RETENTION_DAYS", "14")),
        )
        parser.add_argument(
            "--no-gzip",
            action="store_true",
            help="Salida .sql sin comprimir",
        )

    def handle(self, *args, **options):
        db = settings.DATABASES["default"]
        engine = db.get("ENGINE", "")
        if "postgresql" not in engine and "postgres" not in engine:
            raise CommandError("backup_db solo soporta PostgreSQL")

        backup_dir = Path(options["dir"])
        backup_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        out = options["output"]
        if not out:
            ext = ".sql" if options["no_gzip"] else ".sql.gz"
            out = str(backup_dir / f"sige_db_{stamp}{ext}")
        out_path = Path(out)
        out_path.parent.mkdir(parents=True, exist_ok=True)

        env = os.environ.copy()
        if db.get("PASSWORD"):
            env["PGPASSWORD"] = str(db["PASSWORD"])

        cmd = [
            "pg_dump",
            "-h", str(db.get("HOST") or "localhost"),
            "-p", str(db.get("PORT") or "5432"),
            "-U", str(db.get("USER") or "postgres"),
            "-d", str(db.get("NAME") or "sige"),
            "--no-owner",
            "--no-acl",
            "--clean",
            "--if-exists",
        ]

        self.stdout.write(f"==> pg_dump → {out_path}")
        try:
            proc = subprocess.run(
                cmd,
                env=env,
                capture_output=True,
                check=False,
            )
        except FileNotFoundError as e:
            raise CommandError(
                "pg_dump no está en PATH. En Docker use la imagen con client "
                "o ejecute scripts/backup_db.sh desde el host."
            ) from e

        if proc.returncode != 0:
            raise CommandError(f"pg_dump falló: {proc.stderr.decode(errors='replace')}")

        data = proc.stdout
        if options["no_gzip"]:
            out_path.write_bytes(data)
        else:
            with gzip.open(out_path, "wb") as f:
                f.write(data)

        size = out_path.stat().st_size
        self.stdout.write(self.style.SUCCESS(f"OK {out_path} ({size} bytes)"))

        # Manifest
        manifest = backup_dir / f"sige_db_{stamp}.manifest.txt"
        manifest.write_text(
            f"created_at={stamp}\n"
            f"file={out_path.name}\n"
            f"db={db.get('NAME')}\n"
            f"host={db.get('HOST')}\n"
            f"bytes={size}\n"
            f"django={sys.version.split()[0]}\n",
            encoding="utf-8",
        )

        # Retention
        days = options["retention_days"]
        if days > 0:
            import time
            cutoff = time.time() - days * 86400
            for p in backup_dir.glob("sige_db_*.sql*"):
                if p.stat().st_mtime < cutoff:
                    p.unlink(missing_ok=True)
                    self.stdout.write(f"retención: eliminado {p.name}")
            for p in backup_dir.glob("sige_db_*.manifest.txt"):
                if p.stat().st_mtime < cutoff:
                    p.unlink(missing_ok=True)

        self.stdout.write(f"MANIFEST={manifest}")
