import axios, { AxiosError, InternalAxiosRequestConfig } from "axios";

const API_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

export const api = axios.create({
  baseURL: API_URL,
  headers: { "Content-Type": "application/json" },
});

api.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  if (typeof window !== "undefined") {
    const token = localStorage.getItem("sige_access");
    const companyId = localStorage.getItem("sige_company_id");
    const tenantId = localStorage.getItem("sige_tenant_id");
    const branchId = localStorage.getItem("sige_branch_id");
    if (token) config.headers.Authorization = `Bearer ${token}`;
    if (companyId) config.headers["X-Company-ID"] = companyId;
    if (tenantId) config.headers["X-Tenant-ID"] = tenantId;
    if (branchId) config.headers["X-Branch-ID"] = branchId;
  }
  return config;
});

api.interceptors.response.use(
  (r) => r,
  async (error: AxiosError) => {
    if (error.response?.status === 401 && typeof window !== "undefined") {
      const refresh = localStorage.getItem("sige_refresh");
      if (refresh && !error.config?.url?.includes("auth/refresh")) {
        try {
          const { data } = await axios.post(`${API_URL}/auth/refresh/`, {
            refresh,
          });
          localStorage.setItem("sige_access", data.access);
          if (error.config) {
            error.config.headers.Authorization = `Bearer ${data.access}`;
            return api.request(error.config);
          }
        } catch {
          localStorage.removeItem("sige_access");
          localStorage.removeItem("sige_refresh");
          window.location.href = "/login";
        }
      }
    }
    return Promise.reject(error);
  }
);

function listOf<T = Record<string, unknown>>(data: { results?: T[] } | T[]): T[] {
  if (Array.isArray(data)) return data;
  if (data && Array.isArray((data as { results?: T[] }).results)) {
    return (data as { results: T[] }).results;
  }
  return [];
}

export type LoginResponse = {
  access: string;
  refresh: string;
  user?: Record<string, unknown>;
  memberships?: unknown[];
};

export async function login(email: string, password: string) {
  const { data } = await api.post("/auth/login/", { email, password });
  return data as LoginResponse;
}

export async function fetchMe() {
  const { data } = await api.get("/auth/me/");
  return data;
}

export async function fetchCompanies() {
  const { data } = await api.get("/companies/");
  return listOf(data);
}

export async function fetchBranches(companyId?: string) {
  const { data } = await api.get("/branches/", {
    params: companyId ? { company: companyId } : undefined,
  });
  return listOf(data);
}

export async function fetchDashboard(params?: Record<string, string>) {
  const { data } = await api.get("/reports/dashboard/", { params });
  return data;
}

export async function fetchSalesByPeriod(params?: Record<string, string>) {
  const { data } = await api.get("/reports/sales/by-period/", { params });
  return data;
}

export async function fetchSalesSummary(params?: Record<string, string>) {
  const { data } = await api.get("/reports/sales/summary/", { params });
  return data;
}

export async function fetchProducts(params?: Record<string, string>) {
  const { data } = await api.get("/catalog/products/", { params });
  return listOf(data);
}

export async function createProduct(payload: Record<string, unknown>) {
  const { data } = await api.post("/catalog/products/", payload);
  return data;
}

export async function fetchUnits(params?: Record<string, string>) {
  const { data } = await api.get("/catalog/units/", { params });
  return listOf(data);
}

export async function fetchCategories(params?: Record<string, string>) {
  const { data } = await api.get("/catalog/categories/", { params });
  return listOf(data);
}

export async function fetchCustomers(params?: Record<string, string>) {
  const { data } = await api.get("/customers/", { params });
  return listOf(data);
}

export async function createCustomer(payload: Record<string, unknown>) {
  const { data } = await api.post("/customers/", payload);
  return data;
}

export async function fetchPaymentMethods(params?: Record<string, string>) {
  const { data } = await api.get("/sales/payment-methods/", { params });
  return data?.results ?? data;
}

export async function createPaymentMethod(payload: Record<string, unknown>) {
  const { data } = await api.post("/sales/payment-methods/", payload);
  return data;
}

export async function updatePaymentMethod(id: string, payload: Record<string, unknown>) {
  const { data } = await api.patch(`/sales/payment-methods/${id}/`, payload);
  return data;
}

export async function deletePaymentMethod(id: string) {
  await api.delete(`/sales/payment-methods/${id}/`);
}

export async function fetchSales(params?: Record<string, string>) {
  const { data } = await api.get("/sales/sales/", { params });
  return listOf(data);
}

export async function fetchPurchaseOrders(params?: Record<string, string>) {
  const { data } = await api.get("/purchasing/orders/", { params });
  return listOf(data);
}

export async function fetchStockBalances(params?: Record<string, string>) {
  const { data } = await api.get("/inventory/balances/", { params });
  return listOf(data);
}

export async function healthCheck() {
  const { data } = await api.get("/health/");
  return data;
}

export async function fetchWarehouses(params?: Record<string, string>) {
  const { data } = await api.get("/warehouses/", { params });
  return listOf(data);
}

export async function fetchSale(id: string) {
  const { data } = await api.get(`/sales/sales/${id}/`);
  return data;
}


export async function createSale(payload: Record<string, unknown>) {
  const { data } = await api.post("/sales/sales/", payload);
  return data;
}

export async function confirmSale(id: string, payload?: Record<string, unknown>) {
  const { data } = await api.post(`/sales/sales/${id}/confirm/`, payload || {});
  return data;
}

export async function registerSalePayment(id: string, payload: Record<string, unknown>) {
  const { data } = await api.post(`/sales/sales/${id}/pay/`, payload);
  return data;
}

export async function paySale(
  id: string,
  payload: { payment_method: string; amount: string | number; currency?: string; reference?: string; change_amount?: string | number }
) {
  const { data } = await api.post(`/sales/sales/${id}/pay/`, payload);
  return data;
}

export async function voidSale(id: string, reason: string) {
  const { data } = await api.post(`/sales/sales/${id}/void/`, { reason });
  return data;
}


export async function fetchChannels() {
  const { data } = await api.get("/catalog/channels/");
  return listOf(data);
}

export async function fetchOpenCashSessions() {
  const { data } = await api.get("/cash/sessions/", { params: { status: "open" } });
  return listOf(data);
}


export async function fetchSalesReturns(params?: Record<string, string>) {
  const { data } = await api.get("/sales/returns/", { params });
  return listOf(data);
}

export async function createSalesReturn(payload: Record<string, unknown>) {
  const { data } = await api.post("/sales/returns/", payload);
  return data;
}

export async function confirmSalesReturn(id: string) {
  const { data } = await api.post(`/sales/returns/${id}/confirm/`);
  return data;
}

export async function fetchCashRegisters() {
  const { data } = await api.get("/cash/registers/");
  return listOf(data);
}

export async function fetchCashSessions(params?: Record<string, string>) {
  const { data } = await api.get("/cash/sessions/", { params });
  return listOf(data);
}

export async function openCashSession(payload: {
  cash_register: string;
  opening_amount: string | number;
  currency?: string;
  notes?: string;
}) {
  const { data } = await api.post("/cash/sessions/", payload);
  return data;
}

export async function cashSessionMovement(
  id: string,
  payload: { movement_type: string; amount: string | number; reference?: string; notes?: string }
) {
  const { data } = await api.post(`/cash/sessions/${id}/movement/`, payload);
  return data;
}

export async function closeCashSession(
  id: string,
  payload: { counted_cash: string | number; difference_reason?: string }
) {
  const { data } = await api.post(`/cash/sessions/${id}/close/`, payload);
  return data;
}

export async function approveCashSession(id: string, payload?: { notes?: string; prevent_self_approve?: boolean }) {
  const { data } = await api.post(`/cash/sessions/${id}/approve/`, payload || {});
  return data;
}
export async function rejectCashSession(id: string, reason: string) {
  const { data } = await api.post(`/cash/sessions/${id}/reject/`, { reason });
  return data;
}

export async function fetchCashSessionSummary(id: string) {
  const { data } = await api.get(`/cash/sessions/${id}/summary/`);
  return data;
}

export async function fetchCashSession(id: string) {
  const { data } = await api.get(`/cash/sessions/${id}/`);
  return data;
}


export async function fetchBcvRate(persist = false) {
  const { data } = await api.get("/currencies/bcv-rate/", {
    params: persist ? { persist: "1" } : undefined,
  });
  return data as {
    rate: string | null;
    source?: string;
    live?: boolean;
    warning?: string;
    effective_date?: string;
  };
}

export async function fetchLatestExchangeRate() {
  const { data } = await api.get("/currencies/exchange-rates/", {
    params: { ordering: "-effective_date" },
  });
  const list = listOf(data);
  return list[0] as Record<string, unknown> | undefined;
}

export async function fetchCompanyDetail(id: string) {
  const { data } = await api.get(`/companies/${id}/`);
  return data;
}

/** Identidad comercial/fiscal (cintillo + PDF). Miembros del tenant. */
export async function fetchCompanyProfile(id: string) {
  const { data } = await api.get(`/companies/${id}/profile/`);
  return data as Record<string, unknown>;
}

export async function updateCompanyProfile(id: string, payload: Record<string, unknown>) {
  const { data } = await api.patch(`/companies/${id}/profile/`, payload);
  return data as Record<string, unknown>;
}


// --- Compras / Proveedores / CxP (V2) ---
export async function fetchSuppliers(params?: Record<string, string>) {
  const { data } = await api.get("/suppliers/", { params });
  return listOf(data);
}

export async function createSupplier(payload: Record<string, unknown>) {
  const { data } = await api.post("/suppliers/", payload);
  return data;
}

export async function fetchPurchaseOrder(id: string) {
  const { data } = await api.get(`/purchasing/orders/${id}/`);
  return data;
}

export async function createPurchaseOrder(payload: Record<string, unknown>) {
  const { data } = await api.post("/purchasing/orders/", payload);
  return data;
}

export async function approvePurchaseOrder(id: string) {
  const { data } = await api.post(`/purchasing/orders/${id}/approve/`);
  return data;
}

export async function sendPurchaseOrder(id: string) {
  const { data } = await api.post(`/purchasing/orders/${id}/send/`);
  return data;
}

export async function createGoodsReceipt(payload: Record<string, unknown>) {
  const { data } = await api.post("/purchasing/receipts/", payload);
  return data;
}

export async function confirmGoodsReceipt(id: string) {
  const { data } = await api.post(`/purchasing/receipts/${id}/confirm/`);
  return data;
}

export async function createSupplierInvoice(payload: Record<string, unknown>) {
  const { data } = await api.post("/purchasing/invoices/", payload);
  return data;
}

export async function postSupplierInvoice(id: string) {
  const { data } = await api.post(`/purchasing/invoices/${id}/post_invoice/`);
  return data;
}

export async function fetchPayables(params?: Record<string, string>) {
  const { data } = await api.get("/payables/", { params });
  return listOf(data);
}

export async function payPayable(id: string, payload: Record<string, unknown>) {
  const { data } = await api.post(`/payables/${id}/pay/`, payload);
  return data;
}

// --- Inventario V3 ---
export async function fetchStockMovements(params?: Record<string, string>) {
  const { data } = await api.get("/inventory/movements/", { params });
  return listOf(data);
}

export async function fetchStockTransfers(params?: Record<string, string>) {
  const { data } = await api.get("/inventory/transfers/", { params });
  return listOf(data);
}

export async function fetchStockTransfer(id: string) {
  const { data } = await api.get(`/inventory/transfers/${id}/`);
  return data;
}

export async function createStockTransfer(payload: Record<string, unknown>) {
  const { data } = await api.post("/inventory/transfers/", payload);
  return data;
}

export async function confirmStockTransfer(id: string) {
  const { data } = await api.post(`/inventory/transfers/${id}/confirm/`);
  return data;
}

export async function fetchStockCounts(params?: Record<string, string>) {
  const { data } = await api.get("/inventory/counts/", { params });
  return listOf(data);
}

export async function fetchStockCount(id: string) {
  const { data } = await api.get(`/inventory/counts/${id}/`);
  return data;
}

export async function createStockCount(payload: Record<string, unknown>) {
  const { data } = await api.post("/inventory/counts/", payload);
  return data;
}

export async function recordStockCountLine(countId: string, payload: { line_id: string; counted_quantity: string | number }) {
  const { data } = await api.post(`/inventory/counts/${countId}/record-line/`, payload);
  return data;
}

export async function submitStockCount(id: string) {
  const { data } = await api.post(`/inventory/counts/${id}/submit/`);
  return data;
}

export async function approveStockCount(id: string) {
  const { data } = await api.post(`/inventory/counts/${id}/approve/`);
  return data;
}

export async function fetchStockAlerts(params?: Record<string, string>) {
  const { data } = await api.get("/inventory/alerts/", { params });
  return listOf(data);
}

export async function refreshStockAlerts() {
  const { data } = await api.post("/inventory/alerts/refresh/");
  return data;
}

export async function resolveStockAlert(id: string) {
  const { data } = await api.post(`/inventory/alerts/${id}/resolve/`);
  return data;
}

// --- Finanzas V4 ---
export async function fetchReceivables(params?: Record<string, string>) {
  const { data } = await api.get("/receivables/", { params });
  return listOf(data);
}

export async function payReceivable(id: string, payload: Record<string, unknown>) {
  const { data } = await api.post(`/receivables/${id}/pay/`, payload);
  return data;
}

export async function fetchExpenseCategories() {
  const { data } = await api.get("/expenses/categories/");
  return listOf(data);
}

export async function fetchExpenses(params?: Record<string, string>) {
  const { data } = await api.get("/expenses/expenses/", { params });
  return listOf(data);
}

export async function createExpense(payload: Record<string, unknown>) {
  const { data } = await api.post("/expenses/expenses/", payload);
  return data;
}

export async function confirmExpense(id: string) {
  const { data } = await api.post(`/expenses/expenses/${id}/confirm/`);
  return data;
}

export async function fetchFinancialAccounts(params?: Record<string, string>) {
  const { data } = await api.get("/treasury/accounts/", { params });
  return listOf(data);
}

export async function fetchFinancialMovements(params?: Record<string, string>) {
  const { data } = await api.get("/treasury/movements/", { params });
  return listOf(data);
}

export async function postFinancialMovement(payload: Record<string, unknown>) {
  const { data } = await api.post("/treasury/movements/", payload);
  return data;
}

export async function transferBetweenAccounts(payload: Record<string, unknown>) {
  const { data } = await api.post("/treasury/movements/transfer/", payload);
  return data;
}

// --- Fiscal V5 ---
export async function fetchFiscalDocuments(params?: Record<string, string>) {
  const { data } = await api.get("/invoicing/documents/", { params });
  return listOf(data);
}

export async function fetchFiscalDocument(id: string) {
  const { data } = await api.get(`/invoicing/documents/${id}/`);
  return data;
}

export async function createFiscalFromSale(payload: { sale: string; series: string }) {
  const { data } = await api.post("/invoicing/documents/from_sale/", payload);
  return data;
}

export async function issueFiscalDocument(id: string) {
  const { data } = await api.post(`/invoicing/documents/${id}/issue/`);
  return data;
}

export async function createCreditNote(id: string, payload?: Record<string, unknown>) {
  const { data } = await api.post(`/invoicing/documents/${id}/credit_note/`, payload || {});
  return data;
}

export async function createDebitNote(id: string, payload?: Record<string, unknown>) {
  const { data } = await api.post(`/invoicing/documents/${id}/debit_note/`, payload || {});
  return data;
}

export async function markFiscalContingency(id: string, reason: string) {
  const { data } = await api.post(`/invoicing/documents/${id}/contingency/`, { reason });
  return data;
}

export async function fetchDocumentSeries(params?: Record<string, string>) {
  const { data } = await api.get("/invoicing/series/", { params });
  return listOf(data);
}

export async function fetchEmissionProviders() {
  const { data } = await api.get("/invoicing/providers/");
  return listOf(data);
}

export async function createEmissionProvider(payload: Record<string, unknown>) {
  const { data } = await api.post("/invoicing/providers/", payload);
  return data;
}

export async function updateEmissionProvider(id: string, payload: Record<string, unknown>) {
  const { data } = await api.patch(`/invoicing/providers/${id}/`, payload);
  return data;
}

export async function fetchTaxes() {
  const { data } = await api.get("/taxes/taxes/");
  return listOf(data);
}

export async function fetchTaxRates(params?: Record<string, string>) {
  const { data } = await api.get("/taxes/tax-rates/", { params });
  return listOf(data);
}

export async function fetchFiscalCategories() {
  const { data } = await api.get("/taxes/fiscal-categories/");
  return listOf(data);
}

/** URL absoluta del PDF de un documento fiscal/comercial. */
export function fiscalDocumentPdfUrl(id: string) {
  const base = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";
  return `${base}/invoicing/documents/${id}/pdf/`;
}

/** Abre el PDF del documento fiscal en una pestaña, con token JWT.
 *  Si autoPrint=true, intenta disparar el diálogo de impresión del navegador.
 */
export async function openFiscalDocumentPdf(
  id: string,
  opts?: { autoPrint?: boolean }
) {
  const url = fiscalDocumentPdfUrl(id);
  const token = typeof window !== "undefined" ? localStorage.getItem("sige_access") : null;
  const companyId = typeof window !== "undefined" ? localStorage.getItem("sige_company_id") : null;
  const tenantId = typeof window !== "undefined" ? localStorage.getItem("sige_tenant_id") : null;
  const headers: Record<string, string> = {};
  if (token) headers.Authorization = `Bearer ${token}`;
  if (companyId) headers["X-Company-ID"] = companyId;
  if (tenantId) headers["X-Tenant-ID"] = tenantId;
  const res = await fetch(url, { headers });
  if (!res.ok) {
    throw new Error(`No se pudo obtener el PDF (${res.status})`);
  }
  const blob = await res.blob();
  const objectUrl = URL.createObjectURL(blob);

  if (opts?.autoPrint) {
    // Ventana dedicada: carga el PDF y abre el diálogo de impresión al estar listo
    const w = window.open("", "_blank", "noopener,noreferrer");
    if (w) {
      const isPdf = blob.type.includes("pdf") || blob.type === "application/pdf";
      if (isPdf) {
        w.location.href = objectUrl;
        // Algunos navegadores permiten print tras carga del visor embebido
        const tryPrint = () => {
          try {
            w.focus();
            w.print();
          } catch {
            /* el usuario puede imprimir con Ctrl+P en la pestaña del PDF */
          }
        };
        setTimeout(tryPrint, 800);
      } else {
        // HTML fallback: documento imprimible
        const html = await blob.text();
        w.document.open();
        w.document.write(html);
        w.document.close();
        setTimeout(() => {
          try {
            w.focus();
            w.print();
          } catch {
            /* ignore */
          }
        }, 300);
      }
    } else {
      // Popup bloqueado: al menos abrir el blob
      window.open(objectUrl, "_blank", "noopener,noreferrer");
    }
  } else {
    window.open(objectUrl, "_blank", "noopener,noreferrer");
  }

  setTimeout(() => URL.revokeObjectURL(objectUrl), 120_000);
}

// --- Reportes V6 ---
export async function fetchSalesMargin(params?: Record<string, string>) {
  const { data } = await api.get("/reports/sales/margin/", { params });
  return data;
}

export async function fetchSalesByDimension(params?: Record<string, string>) {
  const { data } = await api.get("/reports/sales/by-dimension/", { params });
  return data;
}

export async function fetchInventoryValuation(params?: Record<string, string>) {
  const { data } = await api.get("/reports/inventory/valuation/", { params });
  return data;
}

export async function fetchInventoryLowStock(params?: Record<string, string>) {
  const { data } = await api.get("/reports/inventory/low-stock/", { params });
  return data;
}

export async function fetchInventoryMovementsReport(params?: Record<string, string>) {
  const { data } = await api.get("/reports/inventory/movements/", { params });
  return data;
}

export async function fetchFinancialOverview(params?: Record<string, string>) {
  const { data } = await api.get("/reports/financial/overview/", { params });
  return data;
}

export async function fetchCashFlowReport(params?: Record<string, string>) {
  const { data } = await api.get("/reports/financial/cash-flow/", { params });
  return data;
}

export async function fetchCustomersReport(params?: Record<string, string>) {
  const { data } = await api.get("/reports/customers/", { params });
  return data;
}

export async function fetchBranchComparison(params?: Record<string, string>) {
  const { data } = await api.get("/reports/branches/comparison/", { params });
  return data;
}

// --- Permisos / Roles V7 ---
export async function fetchPermissionCatalog(params?: Record<string, string>) {
  const { data } = await api.get("/permissions/catalog/", { params });
  return listOf(data);
}

export async function fetchRoles(params?: Record<string, string>) {
  const { data } = await api.get("/permissions/roles/", { params });
  return listOf(data);
}

export async function fetchRole(id: string) {
  const { data } = await api.get(`/permissions/roles/${id}/`);
  return data;
}

export async function createRole(payload: Record<string, unknown>) {
  const { data } = await api.post("/permissions/roles/", payload);
  return data;
}

export async function updateRole(id: string, payload: Record<string, unknown>) {
  const { data } = await api.patch(`/permissions/roles/${id}/`, payload);
  return data;
}

export async function fetchMemberships(params?: Record<string, string>) {
  const { data } = await api.get("/permissions/memberships/", { params });
  return listOf(data);
}

export async function updateMembership(id: string, payload: Record<string, unknown>) {
  const { data } = await api.patch(`/permissions/memberships/${id}/`, payload);
  return data;
}

export async function deleteMembership(id: string) {
  await api.delete(`/permissions/memberships/${id}/`);
}

export async function createMembership(payload: Record<string, unknown>) {
  const { data } = await api.post("/permissions/memberships/", payload);
  return data;
}

// --- V8 Notificaciones / Auditoría / Producción ---
export async function fetchNotifications(params?: Record<string, string>) {
  const { data } = await api.get("/notifications/", { params });
  return listOf(data);
}

export async function markNotificationRead(id: string) {
  const { data } = await api.post(`/notifications/${id}/read/`);
  return data;
}

export async function markAllNotificationsRead() {
  const { data } = await api.post("/notifications/read_all/");
  return data;
}

export async function fetchAuditLogs(params?: Record<string, string>) {
  const { data } = await api.get("/audit/logs/", { params });
  return listOf(data);
}

export async function fetchBOMs(params?: Record<string, string>) {
  const { data } = await api.get("/production/boms/", { params });
  return listOf(data);
}

export async function createBOM(payload: Record<string, unknown>) {
  const { data } = await api.post("/production/boms/", payload);
  return data;
}

export async function fetchProductionOrders(params?: Record<string, string>) {
  const { data } = await api.get("/production/orders/", { params });
  return listOf(data);
}

export async function createProductionOrder(payload: Record<string, unknown>) {
  const { data } = await api.post("/production/orders/", payload);
  return data;
}

export async function releaseProductionOrder(id: string) {
  const { data } = await api.post(`/production/orders/${id}/release/`);
  return data;
}

export async function completeProductionOrder(id: string) {
  const { data } = await api.post(`/production/orders/${id}/complete/`);
  return data;
}

// --- V9 Marketing / Imports / Integraciones ---
export async function fetchCampaigns(params?: Record<string, string>) {
  const { data } = await api.get("/marketing/campaigns/", { params });
  return listOf(data);
}

export async function createCampaign(payload: Record<string, unknown>) {
  const { data } = await api.post("/marketing/campaigns/", payload);
  return data;
}

export async function fetchCoupons(params?: Record<string, string>) {
  const { data } = await api.get("/marketing/coupons/", { params });
  return listOf(data);
}

export async function createCoupon(payload: Record<string, unknown>) {
  const { data } = await api.post("/marketing/coupons/", payload);
  return data;
}

export async function validateCoupon(code: string) {
  const { data } = await api.post("/marketing/coupons/validate_code/", { code });
  return data;
}

export async function fetchImportJobs(params?: Record<string, string>) {
  const { data } = await api.get("/imports/jobs/", { params });
  return listOf(data);
}

export async function uploadImportJob(file: File, resource = "products") {
  const form = new FormData();
  form.append("file", file);
  form.append("resource", resource);
  const { data } = await api.post("/imports/jobs/upload/", form, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return data;
}

export async function confirmImportJob(id: string) {
  const { data } = await api.post(`/imports/jobs/${id}/confirm/`);
  return data;
}

export async function fetchConnectors(params?: Record<string, string>) {
  const { data } = await api.get("/integrations/connectors/", { params });
  return listOf(data);
}

export async function createConnector(payload: Record<string, unknown>) {
  const { data } = await api.post("/integrations/connectors/", payload);
  return data;
}

export async function testConnector(id: string) {
  const { data } = await api.post(`/integrations/connectors/${id}/test/`);
  return data;
}

export async function fetchWebhookDeliveries(params?: Record<string, string>) {
  const { data } = await api.get("/integrations/deliveries/", { params });
  return listOf(data);
}

// --- V10 Comisiones / estabilización ---
export async function fetchCommissionRules(params?: Record<string, string>) {
  const { data } = await api.get("/commissions/rules/", { params });
  return listOf(data);
}

export async function createCommissionRule(payload: Record<string, unknown>) {
  const { data } = await api.post("/commissions/rules/", payload);
  return data;
}

export async function fetchCommissionEntries(params?: Record<string, string>) {
  const { data } = await api.get("/commissions/entries/", { params });
  return listOf(data);
}

export async function fetchCommissionSummary(params?: Record<string, string>) {
  const { data } = await api.get("/commissions/summary/", { params });
  return data;
}

export async function fetchCompanySettings(companyId: string) {
  const { data } = await api.get(`/companies/${companyId}/settings/`);
  return data;
}

export async function updateCompanySettings(companyId: string, payload: Record<string, unknown>) {
  const { data } = await api.patch(`/companies/${companyId}/settings/`, payload);
  return data;
}


// --- Conciliación bancaria (punto 16) ---
export async function fetchReconciliations(params?: Record<string, string>) {
  const { data } = await api.get("/treasury/reconciliations/", { params });
  return data?.results ?? data;
}

export async function createReconciliation(payload: Record<string, unknown>) {
  const { data } = await api.post("/treasury/reconciliations/", payload);
  return data;
}

export async function fetchReconciliationSummary(id: string) {
  const { data } = await api.get(`/treasury/reconciliations/${id}/summary/`);
  return data;
}

export async function fetchReconciliationMovements(
  id: string,
  params?: Record<string, string>
) {
  const { data } = await api.get(`/treasury/reconciliations/${id}/movements/`, {
    params,
  });
  return data?.results ?? data;
}

export async function markReconciliationMovements(
  id: string,
  movementIds: string[],
  reconciled = true
) {
  const { data } = await api.post(`/treasury/reconciliations/${id}/mark/`, {
    movement_ids: movementIds,
    reconciled,
  });
  return data;
}

export async function markAllReconciliation(id: string) {
  const { data } = await api.post(`/treasury/reconciliations/${id}/mark-all/`);
  return data;
}

export async function refreshReconciliation(
  id: string,
  statementBalance?: string | number
) {
  const { data } = await api.post(`/treasury/reconciliations/${id}/refresh/`, {
    statement_balance: statementBalance,
  });
  return data;
}

export async function completeReconciliation(
  id: string,
  opts?: { force?: boolean; notes?: string }
) {
  const { data } = await api.post(`/treasury/reconciliations/${id}/complete/`, opts || {});
  return data;
}

export async function cancelReconciliation(id: string, reason?: string) {
  const { data } = await api.post(`/treasury/reconciliations/${id}/cancel/`, {
    reason: reason || "",
  });
  return data;
}


export async function createUserWithMembership(payload: {
  email: string;
  password: string;
  first_name?: string;
  last_name?: string;
  role?: string | null;
}) {
  const { data } = await api.post("/permissions/memberships/create-user/", payload);
  return data;
}


export async function fetchReceivablesAging(params?: Record<string, string>) {
  const { data } = await api.get("/reports/financial/receivables-aging/", { params });
  return data;
}

export async function fetchPayablesAging(params?: Record<string, string>) {
  const { data } = await api.get("/reports/financial/payables-aging/", { params });
  return data;
}

export async function fetchGrossProfitDetail(params?: Record<string, string>) {
  const { data } = await api.get("/reports/sales/gross-profit-detail/", { params });
  return data;
}


export async function fetchDiningAreas() {
  const { data } = await api.get("/production/dining-areas/");
  return listOf(data);
}

export async function createDiningArea(payload: Record<string, unknown>) {
  const { data } = await api.post("/production/dining-areas/", payload);
  return data;
}

export async function fetchDiningTables(params?: Record<string, string>) {
  const { data } = await api.get("/production/tables/", { params });
  return listOf(data);
}

export async function createDiningTable(payload: Record<string, unknown>) {
  const { data } = await api.post("/production/tables/", payload);
  return data;
}

export async function fetchTableOrders(params?: Record<string, string>) {
  const { data } = await api.get("/production/table-orders/", { params });
  return listOf(data);
}

export async function openTableOrder(payload: Record<string, unknown>) {
  const { data } = await api.post("/production/table-orders/open/", payload);
  return data;
}


export async function sendTestEmail() {
  const { data } = await api.post("/notifications/test-email/");
  return data;
}


// --- Gastos: aprobaciones + recurrentes (Fase 1) ---
export async function submitExpense(id: string) {
  const { data } = await api.post(`/expenses/expenses/${id}/submit/`);
  return data;
}

export async function approveExpense(id: string, notes?: string) {
  const { data } = await api.post(`/expenses/expenses/${id}/approve/`, { notes: notes || "" });
  return data;
}

export async function rejectExpense(id: string, reason?: string) {
  const { data } = await api.post(`/expenses/expenses/${id}/reject/`, { reason: reason || "" });
  return data;
}

export async function voidExpense(id: string, reason?: string) {
  const { data } = await api.post(`/expenses/expenses/${id}/void/`, { reason: reason || "" });
  return data;
}

export async function fetchPendingExpenses() {
  const { data } = await api.get("/expenses/expenses/pending/");
  return data?.results ?? data;
}

export async function fetchExpenseLogs(id: string) {
  const { data } = await api.get(`/expenses/expenses/${id}/logs/`);
  return data?.results ?? data;
}

export async function fetchExpensePolicies() {
  const { data } = await api.get("/expenses/policies/");
  return data?.results ?? data;
}

export async function createExpensePolicy(payload: Record<string, unknown>) {
  const { data } = await api.post("/expenses/policies/", payload);
  return data;
}

export async function fetchRecurringExpenses(params?: Record<string, string>) {
  const { data } = await api.get("/expenses/recurring/", { params });
  return data?.results ?? data;
}

export async function createRecurringExpense(payload: Record<string, unknown>) {
  const { data } = await api.post("/expenses/recurring/", payload);
  return data;
}

export async function generateRecurringNow(id: string, force = false) {
  const { data } = await api.post(`/expenses/recurring/${id}/generate_now/`, { force });
  return data;
}

export async function runDueRecurring() {
  const { data } = await api.post("/expenses/recurring/run_due/");
  return data;
}


export async function updateProduct(id: string, payload: Record<string, unknown>) {
  const { data } = await api.patch(`/catalog/products/${id}/`, payload);
  return data;
}

export async function deleteProduct(id: string) {
  await api.delete(`/catalog/products/${id}/`);
}

export async function updateSupplier(id: string, payload: Record<string, unknown>) {
  const { data } = await api.patch(`/suppliers/${id}/`, payload);
  return data;
}

export async function deleteSupplier(id: string) {
  await api.delete(`/suppliers/${id}/`);
}

export async function createCategory(payload: Record<string, unknown>) {
  const { data } = await api.post("/catalog/categories/", payload);
  return data;
}

export async function updateCategory(id: string, payload: Record<string, unknown>) {
  const { data } = await api.patch(`/catalog/categories/${id}/`, payload);
  return data;
}

export async function deleteCategory(id: string) {
  await api.delete(`/catalog/categories/${id}/`);
}

export async function restoreCategory(id: string) {
  const { data } = await api.post(`/catalog/categories/${id}/restore/`);
  return data;
}



// --- Unidades de medida ---
export async function createUnit(payload: Record<string, unknown>) {
  const { data } = await api.post("/catalog/units/", payload);
  return data;
}
export async function updateUnit(id: string, payload: Record<string, unknown>) {
  const { data } = await api.patch(`/catalog/units/${id}/`, payload);
  return data;
}
export async function deleteUnit(id: string) {
  await api.delete(`/catalog/units/${id}/`);
}

export async function restoreUnit(id: string) {
  const { data } = await api.post(`/catalog/units/${id}/restore/`);
  return data;
}

// --- Cajas (CashRegister) ---
export async function createCashRegister(payload: Record<string, unknown>) {
  const { data } = await api.post("/cash/registers/", payload);
  return data;
}
export async function updateCashRegister(id: string, payload: Record<string, unknown>) {
  const { data } = await api.patch(`/cash/registers/${id}/`, payload);
  return data;
}
export async function deleteCashRegister(id: string) {
  await api.delete(`/cash/registers/${id}/`);
}

// --- Cuentas de tesorería ---
export async function createFinancialAccount(payload: Record<string, unknown>) {
  const { data } = await api.post("/treasury/accounts/", payload);
  return data;
}
export async function updateFinancialAccount(id: string, payload: Record<string, unknown>) {
  const { data } = await api.patch(`/treasury/accounts/${id}/`, payload);
  return data;
}
export async function deleteFinancialAccount(id: string) {
  await api.delete(`/treasury/accounts/${id}/`);
}

// --- Categorías de gasto ---
export async function createExpenseCategory(payload: Record<string, unknown>) {
  const { data } = await api.post("/expenses/categories/", payload);
  return data;
}
export async function updateExpenseCategory(id: string, payload: Record<string, unknown>) {
  const { data } = await api.patch(`/expenses/categories/${id}/`, payload);
  return data;
}
export async function deleteExpenseCategory(id: string) {
  await api.delete(`/expenses/categories/${id}/`);
}


export async function createBranch(payload: Record<string, unknown>) {
  const { data } = await api.post("/branches/", payload);
  return data;
}

export async function updateBranch(id: string, payload: Record<string, unknown>) {
  const { data } = await api.patch(`/branches/${id}/`, payload);
  return data;
}

export async function deleteBranch(id: string) {
  await api.delete(`/branches/${id}/`);
}


export async function fetchSupplierInvoices(params?: Record<string, string>) {
  const { data } = await api.get("/purchasing/invoices/", { params });
  return Array.isArray(data) ? data : data?.results ?? [];
}

export async function registerPurchaseInvoice(payload: Record<string, unknown>) {
  const { data } = await api.post("/purchasing/invoices/register/", payload);
  return data;
}

export async function fetchBrands(params?: Record<string, string>) {
  const { data } = await api.get("/catalog/brands/", { params });
  return listOf(data);
}

export async function createBrand(payload: Record<string, unknown>) {
  const { data } = await api.post("/catalog/brands/", payload);
  return data;
}

export async function updateBrand(id: string, payload: Record<string, unknown>) {
  const { data } = await api.patch(`/catalog/brands/${id}/`, payload);
  return data;
}

export async function deleteBrand(id: string) {
  await api.delete(`/catalog/brands/${id}/`);
}

export async function restoreBrand(id: string) {
  const { data } = await api.post(`/catalog/brands/${id}/restore/`);
  return data;
}
