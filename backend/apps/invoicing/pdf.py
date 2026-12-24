"""Generación de PDF de documentos fiscales con WeasyPrint (spec §13)."""
from decimal import Decimal


def render_fiscal_document_html(doc) -> str:
    lines_html = ""
    for line in doc.lines.all() if hasattr(doc, "lines") else []:
        lines_html += f"""
        <tr>
          <td>{getattr(line, 'description', '') or getattr(line, 'product_name', '')}</td>
          <td style="text-align:right">{getattr(line, 'quantity', '')}</td>
          <td style="text-align:right">{getattr(line, 'unit_price', '')}</td>
          <td style="text-align:right">{getattr(line, 'line_total', getattr(line, 'amount', ''))}</td>
        </tr>"""
    company_name = getattr(getattr(doc, "company", None), "legal_name", "") or ""
    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8">
<style>
  body {{ font-family: DejaVu Sans, sans-serif; font-size: 12px; color: #222; }}
  h1 {{ color: #EF7522; font-size: 18px; }}
  table {{ width: 100%; border-collapse: collapse; margin-top: 16px; }}
  th, td {{ border-bottom: 1px solid #ddd; padding: 6px; }}
  th {{ text-align: left; background: #f7f7f7; }}
  .totals {{ margin-top: 12px; text-align: right; }}
  .brand {{ color: #EF7522; font-weight: bold; }}
</style></head>
<body>
  <div class="brand">SIGE · RammerBot</div>
  <h1>{getattr(doc, 'document_type', 'Documento')} {getattr(doc, 'number', '')}</h1>
  <p><strong>Empresa:</strong> {company_name}<br>
     <strong>Fecha:</strong> {getattr(doc, 'issue_date', getattr(doc, 'document_date', ''))}<br>
     <strong>Estado:</strong> {getattr(doc, 'status', '')}</p>
  <table>
    <thead><tr><th>Descripción</th><th>Cant.</th><th>Precio</th><th>Total</th></tr></thead>
    <tbody>{lines_html}</tbody>
  </table>
  <div class="totals">
    <p>Subtotal: {getattr(doc, 'subtotal', '')}</p>
    <p>Impuestos: {getattr(doc, 'tax_total', getattr(doc, 'tax_amount', ''))}</p>
    <p><strong>Total: {getattr(doc, 'total', getattr(doc, 'amount_total', ''))}</strong></p>
  </div>
</body></html>"""


def generate_fiscal_pdf(doc) -> bytes:
    html = render_fiscal_document_html(doc)
    try:
        from weasyprint import HTML
        return HTML(string=html).write_pdf()
    except Exception:
        # Fallback: return HTML bytes if weasyprint system libs missing
        return html.encode("utf-8")
