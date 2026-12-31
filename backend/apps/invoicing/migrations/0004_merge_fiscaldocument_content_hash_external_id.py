# Merge migration: resolve dual leaf nodes on FiscalDocument
from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("invoicing", "0003_fiscaldocument_content_hash"),
        ("invoicing", "0003_fiscaldocument_external_id"),
    ]

    operations = []
