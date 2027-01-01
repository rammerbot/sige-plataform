/** Normaliza errores de Axios/DRF a mensaje legible para el usuario. */

type DrfData = Record<string, unknown> | string | undefined;

export function getErrorMessage(error: unknown, fallback = "Ocurrió un error"): string {
  if (!error) return fallback;
  const err = error as {
    message?: string;
    code?: string;
    response?: { status?: number; data?: DrfData };
  };
  const status = err.response?.status;
  const data = err.response?.data;
  let raw = extractDrfMessage(data);

  if (!raw && err.message?.toLowerCase().includes("network")) {
    return "Sin conexión con el servidor. Verifica que el backend esté en marcha (puerto 8000).";
  }
  if (!raw && status === 401) {
    return "Sesión expirada o no autorizada. Vuelve a iniciar sesión.";
  }
  if (!raw && status === 403) {
    return "No tienes permiso para realizar esta acción.";
  }
  if (!raw && status === 404) {
    return "No se encontró el recurso solicitado.";
  }
  if (!raw && status === 429) {
    return "Demasiadas solicitudes. Espera un momento e intenta de nuevo.";
  }
  if (!raw && status && status >= 500) {
    return "Error interno del servidor. Intenta de nuevo o contacta soporte.";
  }
  if (!raw && err.message) raw = err.message;
  if (!raw) return fallback;

  return translateError(raw, status);
}

function extractDrfMessage(data: DrfData): string {
  if (!data) return "";
  if (typeof data === "string") return data.trim().slice(0, 500);
  if (typeof data !== "object") return "";

  // { detail: "..." } | { detail: [...] }
  if (typeof data.detail === "string") return data.detail;
  if (Array.isArray(data.detail)) return data.detail.map(String).join(", ");

  // { non_field_errors: [...] }
  if (data.non_field_errors != null) {
    const n = data.non_field_errors;
    return Array.isArray(n) ? n.map(String).join(", ") : String(n);
  }

  // Lista plana de errores (poco frecuente)
  if (Array.isArray(data)) return data.map(String).join(", ");

  const parts: string[] = [];
  for (const [k, v] of Object.entries(data)) {
    if (k === "detail") continue;
    const label = fieldLabel(k);
    if (Array.isArray(v)) {
      const items = v.map((item, idx) => {
        if (item == null) return "";
        if (typeof item === "string" || typeof item === "number") return String(item);
        if (typeof item === "object") {
          const nested = extractDrfMessage(item as DrfData);
          return nested ? (Array.isArray(v) && v.length > 1 ? `#${idx + 1} ${nested}` : nested) : "";
        }
        return String(item);
      }).filter(Boolean);
      if (items.length) parts.push(`${label}: ${items.join("; ")}`);
    } else if (typeof v === "string") {
      parts.push(`${label}: ${v}`);
    } else if (v && typeof v === "object") {
      const nested = extractDrfMessage(v as DrfData);
      if (nested) parts.push(`${label}: ${nested}`);
    }
  }
  return parts.join(" · ");
}

function fieldLabel(key: string): string {
  const map: Record<string, string> = {
    amount: "Monto",
    category: "Categoría",
    branch: "Sucursal",
    expense_date: "Fecha",
    description: "Descripción",
    currency: "Moneda",
    financial_account: "Cuenta",
    status: "Estado",
    email: "Correo",
    password: "Contraseña",
    non_field_errors: "Error",
    company: "Empresa",
    quantity: "Cantidad",
    product: "Producto",
    lines: "Líneas",
    unit_price: "Precio unitario",
    tax_rate: "IVA %",
    discount_percent: "Descuento %",
    warehouse: "Almacén",
    cash_session: "Sesión de caja",
    customer: "Cliente",
    branch: "Sucursal",
  };
  return map[key] || key;
}

function translateError(msg: string, status?: number): string {
  const lower = msg.toLowerCase();

  // Reglas de negocio frecuentes (gastos / ventas / stock)
  if (lower.includes("requiere aprobación") || lower.includes("envíelo a aprobación")) {
    return "Este gasto requiere aprobación por monto. Envíalo a aprobación antes de confirmar.";
  }
  if (lower.includes("solo se confirman") || lower.includes("solo se confirman gastos")) {
    return "Solo se pueden confirmar gastos en estado válido (aprobado o borrador sin umbral).";
  }
  if (lower.includes("solo se envían a aprobación")) {
    return "Solo se pueden enviar a aprobación gastos en borrador o rechazados.";
  }
  if (lower.includes("solo se aprueban") || lower.includes("pendientes de aprobación")) {
    return "Solo se pueden aprobar o rechazar gastos que estén pendientes de aprobación.";
  }
  if (lower.includes("no tiene permiso") || lower.includes("no tienes permiso")) {
    return "No tienes permiso para aprobar o rechazar este gasto.";
  }
  if (lower.includes("límite de crédito") || lower.includes("limite de credito") || lower.includes("crédito habilitado")) {
    return msg.replace(/^[\[\]']+|['\]]+$/g, "").trim() || msg;
  }
  if (lower.includes("stock") || lower.includes("inventario insuficiente") || lower.includes("sin existencias")) {
    return msg.includes("Stock") || msg.includes("stock")
      ? msg
      : "No hay suficiente inventario para esta operación.";
  }
  if (lower.includes("se requiere x-company") || lower.includes("x-company-id")) {
    return "Selecciona una empresa en la barra superior para continuar.";
  }

  // Integrity / unique
  if (
    lower.includes("duplicate key") ||
    lower.includes("unique constraint") ||
    lower.includes("already exists")
  ) {
    if (lower.includes("email")) {
      const match = msg.match(/\(email\)=\(([^)]+)\)/i);
      return `El correo ${match ? match[1] : "indicado"} ya está registrado.`;
    }
    if (lower.includes("tax_id") || lower.includes("rif")) {
      return "El RIF ya está registrado en otra empresa.";
    }
    if (lower.includes("code")) {
      return "El código ya existe. Usa otro código.";
    }
    return "Ya existe un registro con esos datos (duplicado).";
  }

  if (lower.includes("null value") && lower.includes("violates not")) {
    return "Faltan datos obligatorios. Revisa el formulario.";
  }
  if (lower.includes("foreign key") || lower.includes("violates foreign")) {
    return "Referencia inválida: el registro relacionado no existe o fue eliminado.";
  }
  if (lower.includes("clave primaria") || lower.includes("pk") && lower.includes("inválida") || lower.includes("objeto no existe")) {
    if (lower.includes("sucursal") || lower.includes("branch")) {
      return "La sucursal seleccionada ya no existe (datos antiguos en el navegador). Elige otra en la barra superior o recarga tras seed.";
    }
    if (lower.includes("empresa") || lower.includes("company")) {
      return "La empresa seleccionada ya no existe. Vuelve a elegirla en la barra superior.";
    }
    return "Un dato seleccionado ya no existe en el sistema. Actualiza la página y vuelve a elegir empresa/sucursal.";
  }

  // HTML error pages
  if (lower.includes("<!doctype") || lower.includes("<html")) {
    return status && status >= 500
      ? "Error del servidor. Revisa los logs del backend."
      : "Respuesta inesperada del servidor.";
  }

  // Truncate very long technical dumps
  if (msg.length > 280) {
    return msg.slice(0, 280).trim() + "…";
  }
  return msg;
}

/** Extrae código HTTP si existe (para lógica UI). */
export function getErrorStatus(error: unknown): number | null {
  const err = error as { response?: { status?: number } };
  return err.response?.status ?? null;
}
