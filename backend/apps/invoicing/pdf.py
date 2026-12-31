"""
Formato legal de documentos fiscales SIGE · RammerBot
Diseñado para impresión / archivo contable y soporte de auditoría.

Incluye: identificación emisor/receptor, número y control, dual moneda,
desglose de IVA, documento relacionado (NC/ND), pie de auditoría.
"""
from decimal import Decimal, ROUND_HALF_UP
from django.utils import timezone


def _d(val, places="0.01"):
    try:
        return Decimal(str(val or 0)).quantize(Decimal(places), rounding=ROUND_HALF_UP)
    except Exception:
        return Decimal("0.00")


def _fmt(val, places=2):
    q = _d(val, "0." + ("0" * places) if places else "0.01")
    return f"{q:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _doc_type_label(code: str) -> str:
    mapping = {
        "invoice": "FACTURA FISCAL",
        "credit_note": "NOTA DE CRÉDITO",
        "debit_note": "NOTA DE DÉBITO",
        "delivery_note": "NOTA DE ENTREGA / GUÍA DE DESPACHO",
        "withholding": "COMPROBANTE DE RETENCIÓN",
        "commercial": "COMPROBANTE COMERCIAL (NO FISCAL)",
        "contingency": "DOCUMENTO DE CONTINGENCIA",
    }
    return mapping.get(str(code or "").lower(), str(code or "DOCUMENTO").upper())


def render_fiscal_document_html(doc) -> str:
    company = getattr(doc, "company", None)
    branch = getattr(doc, "branch", None)
    series = getattr(doc, "series", None)
    related = getattr(doc, "related_document", None)
    sale = getattr(doc, "sale", None)

    dtype = getattr(doc, "document_type", "")
    title = _doc_type_label(dtype)
    currency = (getattr(doc, "currency", None) or "USD").upper()
    rate = _d(getattr(doc, "exchange_rate", None) or 1, "0.000001")
    if rate <= 0:
        rate = Decimal("1")

    subtotal = _d(getattr(doc, "subtotal", 0))
    discount = _d(getattr(doc, "discount_total", 0))
    taxable = _d(getattr(doc, "taxable_base", 0))
    tax_total = _d(getattr(doc, "tax_total", 0))
    total = _d(getattr(doc, "total", 0))
    amount_func = getattr(doc, "amount_functional", None)
    if amount_func is not None:
        total_ves = _d(amount_func)
    elif currency == "VES":
        total_ves = total
    else:
        total_ves = _d(total * rate)
    total_usd = total if currency == "USD" else (_d(total / rate) if rate else total)

    issued_at = getattr(doc, "issued_at", None) or getattr(doc, "created_at", None)
    issued_str = ""
    if issued_at:
        try:
            issued_str = timezone.localtime(issued_at).strftime("%d/%m/%Y %H:%M:%S")
        except Exception:
            issued_str = str(issued_at)

    issuer_name = getattr(doc, "issuer_name", "") or getattr(company, "legal_name", "") or ""
    issuer_rif = getattr(doc, "issuer_tax_id", "") or getattr(company, "tax_id", "") or ""
    issuer_addr = getattr(doc, "issuer_address", "") or getattr(company, "address", "") or ""
    customer_name = getattr(doc, "customer_name", "") or "CONSUMIDOR FINAL"
    customer_rif = getattr(doc, "customer_tax_id", "") or ""
    if not customer_rif and (customer_name or "").upper().startswith("CONSUMIDOR"):
        customer_rif = "—"  # Factura a consumidor final (sin RIF/CI específico)
    customer_addr = getattr(doc, "customer_address", "") or ""

    lines = list(doc.lines.all()) if hasattr(doc, "lines") else []
    lines_html = ""
    tax_buckets = {}  # rate -> base, tax
    for i, line in enumerate(lines, start=1):
        qty = _d(getattr(line, "quantity", 0), "0.0001")
        price = _d(getattr(line, "unit_price", 0), "0.0001")
        disc = _d(getattr(line, "discount_percent", 0), "0.01")
        tax_pct = _d(
            getattr(line, "tax_rate_percent", None)
            if getattr(line, "tax_rate_percent", None) is not None
            else getattr(line, "tax_rate", 0),
            "0.01",
        )
        line_total = _d(getattr(line, "line_total", None) or 0)
        base = _d(getattr(line, "taxable_base", None) or 0)
        tax_amt = _d(getattr(line, "tax_amount", None) or 0)
        if base == 0 and line_total:
            # approx
            base = _d(line_total / (1 + tax_pct / Decimal("100"))) if tax_pct else line_total
            tax_amt = _d(line_total - base)
        key = str(tax_pct)
        if key not in tax_buckets:
            tax_buckets[key] = {"base": Decimal("0"), "tax": Decimal("0")}
        tax_buckets[key]["base"] += base
        tax_buckets[key]["tax"] += tax_amt

        desc = getattr(line, "description", "") or ""
        lines_html += f"""
        <tr>
          <td class="c">{i}</td>
          <td>{desc}</td>
          <td class="r">{_fmt(qty, 4)}</td>
          <td class="r">{_fmt(price, 4)}</td>
          <td class="r">{_fmt(disc)}%</td>
          <td class="r">{_fmt(tax_pct)}%</td>
          <td class="r">{_fmt(line_total)}</td>
        </tr>"""

    tax_rows = ""
    for pct, vals in sorted(tax_buckets.items(), key=lambda x: float(x[0])):
        tax_rows += f"""
        <tr>
          <td>IVA / Impuesto { _fmt(pct) }%</td>
          <td class="r">{_fmt(vals['base'])}</td>
          <td class="r">{_fmt(vals['tax'])}</td>
        </tr>"""
    if not tax_rows:
        tax_rows = f"""
        <tr>
          <td>Impuestos</td>
          <td class="r">{_fmt(taxable)}</td>
          <td class="r">{_fmt(tax_total)}</td>
        </tr>"""

    related_html = ""
    if related is not None:
        related_html = f"""
        <div class="box">
          <strong>Documento relacionado:</strong>
          {_doc_type_label(getattr(related, 'document_type', ''))}
          N° {getattr(related, 'number', '')}
          · Control {getattr(related, 'control_number', '') or '—'}
        </div>"""

    sale_html = ""
    if sale is not None:
        sale_html = f"""
        <div class="muted">Referencia comercial: Venta {getattr(sale, 'number', '')}</div>"""

    notes = getattr(doc, "notes", "") or ""
    contingency = getattr(doc, "contingency_reason", "") or ""
    notes_html = ""
    if notes or contingency:
        notes_html = f"""
        <div class="box">
          <strong>Observaciones / motivo:</strong><br>
          {notes}<br>{contingency}
        </div>"""

    control = getattr(doc, "control_number", "") or "—"
    number = getattr(doc, "number", "") or "—"
    status = getattr(doc, "status", "") or ""
    series_code = getattr(series, "code", "") if series else ""
    branch_name = getattr(branch, "name", "") if branch else ""

    is_fiscal_series = bool(getattr(series, "is_fiscal", False)) if series else (dtype == "invoice")
    fiscal_badge = "FISCAL" if is_fiscal_series and dtype == "invoice" else (
        "NO FISCAL" if dtype == "non_fiscal" or not is_fiscal_series else title
    )
    content_hash = getattr(doc, "content_hash", "") or ""
    if not content_hash and isinstance(getattr(doc, "issued_payload", None), dict):
        content_hash = (doc.issued_payload or {}).get("content_hash", "") or ""

    legal_footer = f"""
    <div class="legal">
      <strong>Marco documental SIGE</strong><br/>
      Emisor identificado por RIF y razón social en el encabezado. Numeración de documento
      y número de control asignados de forma correlativa e inmutable tras la emisión.
      Los montos en moneda extranjera se expresan también en bolívares según la tasa indicada.
      <br/><br/>
      <strong>Inmutabilidad:</strong> este documento no puede alterarse después de emitido.
      Las correcciones se realizan únicamente mediante Nota de Crédito o Nota de Débito
      referenciadas al original (trazabilidad de auditoría / RB-005).
      <br/><br/>
      <strong>Facturación digital:</strong> la integración con proveedores electrónicos
      autorizados (firma, QR de validación, transmisión al ente fiscal) es preparatoria.
      Mientras no esté activo un medio de emisión digital certificado, este comprobante
      constituye registro interno del sistema y soporte contable; no sustituye por sí solo
      una factura electrónica oficial si la normativa vigente la exige para el contribuyente.
      <br/><br/>
      Conserve este comprobante. ID de integridad (SHA-256): {content_hash or "n/d"}.
    </div>
    """

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8"/>
<title>{title} {number}</title>
<style>
  @page {{ size: letter; margin: 12mm 14mm; }}
  * {{ box-sizing: border-box; }}
  body {{
    font-family: "DejaVu Sans", Helvetica, Arial, sans-serif;
    font-size: 10.5px;
    color: #1a1a1a;
    line-height: 1.35;
  }}
  .header {{
    display: table;
    width: 100%;
    border-bottom: 2px solid #EF7522;
    padding-bottom: 8px;
    margin-bottom: 12px;
  }}
  .header .left, .header .right {{ display: table-cell; vertical-align: top; }}
  .header .right {{ text-align: right; width: 42%; }}
  .brand {{ color: #EF7522; font-weight: 700; font-size: 14px; letter-spacing: 0.02em; }}
  .doc-title {{
    font-size: 16px;
    font-weight: 800;
    text-transform: uppercase;
    margin: 4px 0 2px;
  }}
  .badge {{
    display: inline-block;
    border: 1px solid #20272B;
    padding: 2px 8px;
    font-weight: 700;
    font-size: 10px;
    text-transform: uppercase;
  }}
  .grid2 {{
    display: table;
    width: 100%;
    margin: 10px 0;
  }}
  .grid2 .col {{
    display: table-cell;
    width: 50%;
    vertical-align: top;
    padding-right: 10px;
  }}
  .label {{ color: #555; font-size: 9px; text-transform: uppercase; font-weight: 700; }}
  .val {{ font-weight: 600; margin-bottom: 4px; }}
  table.lines {{
    width: 100%;
    border-collapse: collapse;
    margin-top: 8px;
  }}
  table.lines th {{
    background: #f3f4f6;
    border-top: 1px solid #d1d5db;
    border-bottom: 1px solid #d1d5db;
    padding: 5px 4px;
    text-align: left;
    font-size: 9px;
    text-transform: uppercase;
  }}
  table.lines td {{
    border-bottom: 1px solid #e5e7eb;
    padding: 5px 4px;
    vertical-align: top;
  }}
  .r {{ text-align: right; }}
  .c {{ text-align: center; }}
  .totals {{
    width: 48%;
    margin-left: auto;
    margin-top: 10px;
    border-collapse: collapse;
  }}
  .totals td {{ padding: 3px 6px; }}
  .totals .grand {{
    font-weight: 800;
    font-size: 12px;
    border-top: 2px solid #20272B;
  }}
  .dual {{
    background: #fff7ed;
    border: 1px solid #fdba74;
    padding: 8px 10px;
    margin-top: 10px;
  }}
  .box {{
    border: 1px solid #e5e7eb;
    padding: 8px;
    margin-top: 8px;
    background: #fafafa;
  }}
  .muted {{ color: #6b7280; font-size: 9px; margin-top: 4px; }}
  .legal {{
    margin-top: 16px;
    padding-top: 8px;
    border-top: 1px solid #d1d5db;
    font-size: 8px;
    color: #4b5563;
    text-align: justify;
  }}
  .audit {{
    margin-top: 6px;
    font-size: 8px;
    color: #6b7280;
  }}
</style>
</head>
<body>
  <div class="header">
    <div class="left">
      <div class="brand">SIGE · RammerBot</div>
      <div class="val" style="font-size:13px;margin-top:4px">{issuer_name}</div>
      <div><span class="label">RIF / ID fiscal</span><div class="val">{issuer_rif}</div></div>
      <div class="muted">{issuer_addr}</div>
      <div class="muted">Sucursal: {branch_name or "—"} · Serie: {series_code or "—"}</div>
    </div>
    <div class="right">
      <div class="doc-title">{title}</div>
      <div class="badge">{fiscal_badge} · {status}</div>
      <div style="margin-top:8px">
        <span class="label">Número</span>
        <div class="val" style="font-size:14px">{number}</div>
      </div>
      <div>
        <span class="label">Nº de control</span>
        <div class="val">{control}</div>
      </div>
      <div>
        <span class="label">Fecha / hora emisión</span>
        <div class="val">{issued_str or "—"}</div>
      </div>
    </div>
  </div>

  <div class="grid2">
    <div class="col">
      <span class="label">Cliente / receptor</span>
      <div class="val">{customer_name or "—"}</div>
      <div><span class="label">RIF / Cédula</span> <span class="val">{customer_rif or "—"}</span></div>
      <div class="muted">{customer_addr}</div>
    </div>
    <div class="col">
      <span class="label">Moneda del documento</span>
      <div class="val">{currency}</div>
      <span class="label">Tasa de cambio (Bs por 1 USD)</span>
      <div class="val">{_fmt(rate, 6)}</div>
      {sale_html}
    </div>
  </div>

  {related_html}

  <table class="lines">
    <thead>
      <tr>
        <th class="c" style="width:28px">#</th>
        <th>Descripción</th>
        <th class="r">Cant.</th>
        <th class="r">P. unit.</th>
        <th class="r">Desc.%</th>
        <th class="r">IVA%</th>
        <th class="r">Total línea</th>
      </tr>
    </thead>
    <tbody>
      {lines_html or '<tr><td colspan="7" class="c">Sin líneas</td></tr>'}
    </tbody>
  </table>

  <table class="lines" style="width:55%;margin-left:auto;margin-top:12px">
    <thead>
      <tr>
        <th>Desglose impositivo</th>
        <th class="r">Base imponible</th>
        <th class="r">Impuesto</th>
      </tr>
    </thead>
    <tbody>
      {tax_rows}
    </tbody>
  </table>

  <table class="totals">
    <tr><td>Subtotal</td><td class="r">{_fmt(subtotal)} {currency}</td></tr>
    <tr><td>Descuentos</td><td class="r">{_fmt(discount)} {currency}</td></tr>
    <tr><td>Base imponible</td><td class="r">{_fmt(taxable)} {currency}</td></tr>
    <tr><td>Total impuestos</td><td class="r">{_fmt(tax_total)} {currency}</td></tr>
    <tr class="grand"><td>TOTAL</td><td class="r">{_fmt(total)} {currency}</td></tr>
  </table>

  <div class="dual">
    <strong>Equivalencia para contabilidad / declaración</strong><br/>
    Total USD: <strong>$ {_fmt(total_usd)}</strong>
    &nbsp;·&nbsp;
    Total Bs: <strong>Bs. {_fmt(total_ves)}</strong>
    &nbsp;·&nbsp;
    Tasa aplicada: <strong>{_fmt(rate, 6)}</strong>
  </div>

  {notes_html}

  {legal_footer}
  <div class="audit">
    ID sistema: {getattr(doc, 'id', '')}
    · N° control: {control}
    · Hash: {content_hash or "n/d"}
    · Generado: {timezone.now().strftime('%d/%m/%Y %H:%M:%S %Z')}
    · Documento inmutable tras emisión. Correcciones solo vía NC/ND.
  </div>
</body>
</html>
"""


def generate_fiscal_pdf(doc) -> bytes:
    html = render_fiscal_document_html(doc)
    try:
        from weasyprint import HTML

        return HTML(string=html).write_pdf()
    except Exception:
        return html.encode("utf-8")
