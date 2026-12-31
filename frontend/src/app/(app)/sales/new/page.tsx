"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { TopBar } from "@/components/TopBar";
import { useAuth } from "@/context/AuthContext";
import { usePlanFlags } from "@/hooks/usePlanFlags";
import {
  confirmSale,
  createSale,
  fetchBcvRate,
  fetchCategories,
  fetchChannels,
  createCustomer,
  fetchCustomers,
  fetchOpenCashSessions,
  fetchPaymentMethods,
  fetchProducts,
  fetchStockBalances,
  fetchWarehouses,
  fetchCompanyDetail,
  fetchMe,
  paySale,
  openFiscalDocumentPdf,
} from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import { swal } from "@/lib/swal";
import { usePaymentLogic, type PayMode, type PayLine } from "@/hooks/usePaymentLogic";

type CartLine = {
  productId: string;
  sku: string;
  name: string;
  quantity: number;
  unitPriceUsd: number;
  taxRate: number;
  discountPercent: number;
};

function money(n: number, digits = 2) {
  return n.toLocaleString("es-VE", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

export default function NewSalePage() {
  const { companyId, branchId } = useAuth();

  const [step, setStep] = useState<1 | 2>(1);

  const [customers, setCustomers] = useState<Record<string, unknown>[]>([]);
  const [products, setProducts] = useState<Record<string, unknown>[]>([]);
  const [categories, setCategories] = useState<Record<string, unknown>[]>([]);
  const [warehouses, setWarehouses] = useState<Record<string, unknown>[]>([]);
  const [payMethods, setPayMethods] = useState<Record<string, unknown>[]>([]);
  const [channels, setChannels] = useState<Record<string, unknown>[]>([]);
  const [cashSessions, setCashSessions] = useState<Record<string, unknown>[]>([]);
  const [stockMap, setStockMap] = useState<Record<string, number>>({});

  const [customer, setCustomer] = useState("");
  const { flags: planFlags, name: planName } = usePlanFlags();
  const canFiscal = planFlags.fiscal_invoicing;
  const canDigital = planFlags.digital_emission;
  /** final = consumidor final (default); personalizada = factura con RIF/datos */
  const [invoiceMode, setInvoiceMode] = useState<"final" | "personalizada">("final");
  useEffect(() => {
    if (!canFiscal && invoiceMode === "personalizada") setInvoiceMode("final");
  }, [canFiscal, invoiceMode]);
  const [customerQuery, setCustomerQuery] = useState("");
  const [customerMatches, setCustomerMatches] = useState<Record<string, unknown>[]>([]);
  const [showCreateCustomer, setShowCreateCustomer] = useState(false);
  const [newCust, setNewCust] = useState({
    tax_id: "",
    full_name: "",
    phone: "",
    email: "",
  });
  const [warehouse, setWarehouse] = useState("");
  const [channel, setChannel] = useState("");
  const [cashSession, setCashSession] = useState("");
  const [search, setSearch] = useState("");
  const [categoryId, setCategoryId] = useState("");
  const [cart, setCart] = useState<CartLine[]>([]);

  const [rateMode, setRateMode] = useState<"bcv" | "manual">("bcv");
  const [rate, setRate] = useState(0);
  const [rateMeta, setRateMeta] = useState("");
  const [rateLoading, setRateLoading] = useState(false);

  const [submitting, setSubmitting] = useState(false);
  const [loadingCatalog, setLoadingCatalog] = useState(false);
  const [companySettings, setCompanySettings] = useState<Record<string, unknown> | null>(null);
  const [sellerLabel, setSellerLabel] = useState("");

  const selectedCustomer = useMemo(
    () => customers.find((c) => String(c.id) === customer),
    [customers, customer]
  );

  const nonCreditMethods = useMemo(() => {
    // Sin crédito; deduplicar por code/name+currency (evita CASH y CASH-USD)
    const raw = payMethods.filter((m) => {
      if (String(m.method_type) === "credit") return false;
      if (m.is_active === false) return false;
      const code = String(m.code || "").toUpperCase();
      // Ocultar genéricos si existen los específicos
      if (code === "CASH" || code === "TRANSFER") return false;
      return true;
    });
    const seen = new Set<string>();
    const out: Record<string, unknown>[] = [];
    for (const m of raw) {
      const key = `${String(m.method_type)}|${String(m.currency || "USD").toUpperCase()}|${String(m.name || "").toLowerCase()}`;
      const codeKey = String(m.code || "").toUpperCase();
      if (seen.has(key) || seen.has(codeKey)) continue;
      seen.add(key);
      if (codeKey) seen.add(codeKey);
      out.push(m);
    }
    return out;
  }, [payMethods]);

  const resolveMethodCurrency = (methodId: string): "USD" | "VES" => {
    const m = payMethods.find((x) => String(x.id) === methodId);
    if (!m) return "USD";
    const cur = String(m.currency || "USD").toUpperCase();
    if (cur === "VES" || cur === "BS" || cur === "VED") return "VES";
    // Inferir por nombre/código si currency genérica
    const blob = `${m.code || ""} ${m.name || ""}`.toUpperCase();
    if (blob.includes("VES") || blob.includes(" BS") || blob.includes("BOLIVAR")) return "VES";
    if (blob.includes("USD") || blob.includes("DIVISA") || blob.includes("DOLAR") || blob.includes("DÓLAR")) return "USD";
    return cur === "VES" ? "VES" : "USD";
  };

  const loadRateBcv = useCallback(async () => {
    setRateLoading(true);
    try {
      const data = await fetchBcvRate(false);
      if (data.rate) {
        setRate(parseFloat(data.rate));
        setRateMeta(
          `${data.live ? "BCV en vivo" : "Tasa guardada"} · ${data.source || ""}`
        );
      }
    } catch (e) {
      setRateMeta(getErrorMessage(e, "No se pudo obtener BCV"));
    } finally {
      setRateLoading(false);
    }
  }, []);

  const loadCatalog = useCallback(() => {
    if (!companyId) return;
    setLoadingCatalog(true);
    Promise.all([
      fetchCustomers(),
      fetchProducts(search.trim() ? { search: search.trim() } : undefined),
      fetchCategories(),
      fetchWarehouses(branchId ? { branch: branchId } : undefined),
      fetchPaymentMethods(),
      fetchChannels().catch(() => []),
      fetchOpenCashSessions().catch(() => []),
    ])
      .then(([c, p, cat, w, pm, ch, cs]) => {
        setCustomers(c as Record<string, unknown>[]);
        setProducts(p as Record<string, unknown>[]);
        setCategories(cat as Record<string, unknown>[]);
        const wh = w as Record<string, unknown>[];
        setWarehouses(wh);
        setPayMethods(pm as Record<string, unknown>[]);
        const channelsList = ch as Record<string, unknown>[];
        setChannels(channelsList);
        if (!channel && channelsList[0]?.id) setChannel(String(channelsList[0].id));
        const sessions = cs as Record<string, unknown>[];
        setCashSessions(sessions);
        if (!cashSession && sessions[0]?.id) setCashSession(String(sessions[0].id));
        if (!warehouse && wh[0]?.id) setWarehouse(String(wh[0].id));
        // Cliente: sin auto-selección (buscar por cédula/nombre)
        const methods = (pm as Record<string, unknown>[]).filter(
          (m) => String(m.method_type) !== "credit"
        );
        setPayLines((prev) => {
          if (prev[0]?.payment_method) return prev;
          const cash =
            methods.find((m) => String(m.code) === "CASH-USD") ||
            methods.find((m) => String(m.method_type) === "cash") ||
            methods[0];
          if (!cash?.id) return prev;
          return [
            {
              id: "1",
              payment_method: String(cash.id),
              currency:
                String(cash.currency || "USD").toUpperCase() === "VES"
                  ? "VES"
                  : "USD",
              amount: "",
              reference: "",
            },
          ];
        });
      })
      .catch(async (e) => {
        await swal.error("Error al cargar datos", getErrorMessage(e));
      })
      .finally(() => setLoadingCatalog(false));
  }, [companyId, branchId, search, warehouse, customer]);


  useEffect(() => {
    if (!companyId) return;
    fetchCompanyDetail(companyId)
      .then((c) => setCompanySettings((c as { settings?: Record<string, unknown> }).settings || null))
      .catch(() => setCompanySettings(null));
    fetchMe()
      .then((u) => {
        const name = [u.first_name, u.last_name].filter(Boolean).join(" ") || u.email || "Vendedor";
        setSellerLabel(String(name));
      })
      .catch(() => setSellerLabel(""));
  }, [companyId]);

  useEffect(() => {
    loadRateBcv();
  }, [loadRateBcv]);

  useEffect(() => {
    loadCatalog();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [companyId, branchId]);

  useEffect(() => {
    const t = setTimeout(() => {
      if (companyId) loadCatalog();
    }, 280);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [search]);

  const reloadStock = useCallback(() => {
    if (!companyId || !warehouse) {
      setStockMap({});
      return Promise.resolve();
    }
    return fetchStockBalances({ warehouse })
      .then((list) => {
        const map: Record<string, number> = {};
        for (const row of list as Record<string, unknown>[]) {
          const pid = String(row.product || "");
          const qty = parseFloat(String(row.quantity_on_hand ?? row.quantity_available ?? 0)) || 0;
          map[pid] = (map[pid] || 0) + qty;
        }
        setStockMap(map);
      })
      .catch(() => setStockMap({}));
  }, [companyId, warehouse]);

  useEffect(() => {
    reloadStock();
  }, [reloadStock]);

  /** Stock visible = en almacén − ya en el carrito (reserva de esta venta). */
  const availableStock = useCallback(
    (productId: string) => {
      const onHand = stockMap[productId] ?? 0;
      const inCart = cart
        .filter((l) => l.productId === productId)
        .reduce((s, l) => s + l.quantity, 0);
      return Math.max(0, onHand - inCart);
    },
    [stockMap, cart]
  );

  const filteredProducts = useMemo(() => {
    let list = products;
    if (categoryId) {
      list = list.filter((p) => String(p.category || "") === categoryId);
    }
    const q = search.trim().toLowerCase();
    if (q) {
      list = list.filter((p) => {
        const sku = String(p.sku || "").toLowerCase();
        const name = String(p.name || "").toLowerCase();
        const barcode = String(p.barcode || "").toLowerCase();
        return sku.includes(q) || name.includes(q) || barcode.includes(q);
      });
    }
    return list;
  }, [products, categoryId, search]);

  const addProduct = (p: Record<string, unknown>) => {
    const id = String(p.id);
    const onHand = stockMap[id] ?? 0;
    setCart((prev) => {
      const idx = prev.findIndex((l) => l.productId === id);
      const currentQty = idx >= 0 ? prev[idx].quantity : 0;
      if (currentQty + 1 > onHand) {
        swal.toast(`Stock insuficiente: disponible ${onHand}`, "warning");
        return prev;
      }
      if (idx >= 0) {
        const next = [...prev];
        next[idx] = { ...next[idx], quantity: next[idx].quantity + 1 };
        return next;
      }
      const net = parseFloat(String(p.sale_price || 0)) || 0;
      const taxRate = parseFloat(String(p.tax_rate || 0)) || 0;
      return [
        ...prev,
        {
          productId: id,
          sku: String(p.sku || ""),
          name: String(p.name || ""),
          quantity: 1,
          unitPriceUsd: net, // precio FINAL de lista (sale_price); IVA se desglosa en totales
          taxRate,
          discountPercent: 0,
        },
      ];
    });
    swal.toast(`${p.name} agregado`, "success");
  };

  const updateQty = (productId: string, quantity: number) => {
    const available = stockMap[productId] ?? 0;
    const clamped = Math.min(Math.max(0, quantity), available);
    if (quantity > available) {
      swal.toast(`Stock máximo: ${available}`, "warning");
    }
    setCart((prev) =>
      prev
        .map((l) =>
          l.productId === productId ? { ...l, quantity: clamped } : l
        )
        .filter((l) => l.quantity > 0)
    );
  };

  const updatePrice = (productId: string, unitPriceUsd: number) => {
    setCart((prev) =>
      prev.map((l) =>
        l.productId === productId ? { ...l, unitPriceUsd: Math.max(0, unitPriceUsd) } : l
      )
    );
  };

  const totals = useMemo(() => {
    let subUsd = 0;
    let discountUsd = 0;
    let taxUsd = 0;
    // unitPriceUsd = precio FINAL de lista (ya incluye IVA). Se desglosa base + IVA.
    for (const l of cart) {
      const finalGross = l.quantity * l.unitPriceUsd;
      const disc = finalGross * ((l.discountPercent || 0) / 100);
      const finalNetOfDisc = finalGross - disc;
      discountUsd += disc;
      const rate = Number(l.taxRate || 0);
      if (rate > 0) {
        const base = finalNetOfDisc / (1 + rate / 100);
        const iva = finalNetOfDisc - base;
        subUsd += base;
        taxUsd += iva;
      } else {
        subUsd += finalNetOfDisc;
      }
    }
    const totalUsd = subUsd + taxUsd;
    const r = rate > 0 ? rate : 0;
    return { subUsd, discountUsd, taxUsd, totalUsd, totalBs: totalUsd * r };
  }, [cart, rate]);

  const payment = usePaymentLogic({ totalUsd: totals.totalUsd, rate });
  const {
    payMode,
    setPayMode,
    payLines,
    setPayLines,
    payLinesUsdTotal,
    updateLine,
    setAmountCapped,
    commitAmount,
    addLine,
    removeLine,
    resetLines,
    syncToTotal,
    isLockedSingleFull,
  } = payment;
  const addPayLine = addLine;
  const removePayLine = removeLine;
  const updatePayLine = updateLine;
  const onPayAmountChange = (id: string, value: string) => {
    if (isLockedSingleFull) return;
    setAmountCapped(id, value);
  };
  const onPayAmountBlur = (id: string) => {
    if (isLockedSingleFull) return;
    commitAmount(id);
  };

  useEffect(() => {
    if (payMode === "credit") return;
    syncToTotal();
  }, [payMode, totals.totalUsd, rate, payLines.length, syncToTotal]);

  const updateDiscount = (productId: string, discountPercent: number) => {
    const maxDisc = parseFloat(String(companySettings?.max_line_discount_percent ?? 20)) || 20;
    const d = Math.min(Math.max(0, discountPercent), 100);
    if (d > maxDisc) {
      swal.toast(`Descuento limitado a ${maxDisc}% por política de empresa`, "warning");
    }
    setCart((prev) =>
      prev.map((l) =>
        l.productId === productId
          ? { ...l, discountPercent: Math.min(d, maxDisc) }
          : l
      )
    );
  };

  const toUsd = (amount: number, currency: "USD" | "VES") => {
    if (!amount || amount <= 0) return 0;
    if (currency === "USD") return amount;
    if (rate <= 0) return 0;
    return amount / rate;
  };

  const lineUsd = (line: PayLine) =>
    toUsd(parseFloat(line.amount || "0") || 0, line.currency);


  /** Convierte USD a la moneda de la línea para mostrar/editar. */
  const usdToCurrency = (usd: number, currency: "USD" | "VES") => {
    if (usd <= 0) return 0;
    if (currency === "USD") return usd;
    return rate > 0 ? usd * rate : 0;
  };

  /**
   * Redistribuye el saldo restante en la última línea (excepto si se edita esa).
   * Nunca permite que la suma en USD supere el total de la venta.
   */

  const goToPayment = async () => {
    if (!companyId || !branchId) {
      await swal.error("Contexto incompleto", "Selecciona empresa y sucursal.");
      return;
    }
    if (invoiceMode === "personalizada" && !canFiscal) {
      await swal.error(
        "Plan sin facturación fiscal",
        "Su plan solo permite comprobantes (ticket). Actualice al plan Profesional para factura personalizada."
      );
      return;
    }
    if (invoiceMode === "personalizada" && !customer) {
      await swal.error(
        "Factura personalizada",
        "Selecciona un cliente con RIF/cédula, o cambia a «Consumidor final»."
      );
      return;
    }
    if (!warehouse) {
      await swal.error("Almacén requerido", "Selecciona el almacén de salida.");
      return;
    }
    if (!cashSessions.length) {
      await swal.error(
        "Caja cerrada",
        "No hay ninguna sesión de caja abierta. Abre caja en el módulo Caja antes de vender."
      );
      return;
    }
    if (!cashSession) {
      await swal.error(
        "Caja requerida",
        "Selecciona la sesión de caja abierta para registrar esta venta."
      );
      return;
    }
    if (!cart.length) {
      await swal.error("Sin productos", "Agrega al menos un producto al ticket.");
      return;
    }
    // Sincronizar montos con total (1 método = total; varios = restante en última)
    setPayLines((prev) => {
      if (!prev.length) {
        return [
          {
            id: "1",
            payment_method: "",
            currency: "USD",
            amount: totals.totalUsd > 0 ? String(Number(totals.totalUsd.toFixed(4))) : "",
            reference: "",
          },
        ];
      }
      if (prev.length === 1) {
        const cur = prev[0].currency;
        const disp =
          cur === "VES" && rate > 0 ? totals.totalUsd * rate : totals.totalUsd;
        return [
          {
            ...prev[0],
            amount: totals.totalUsd > 0 ? String(Number(disp.toFixed(4))) : "",
          },
        ];
      }
      // Varias: vaciar todas menos última = restante total
      const cleared = prev.map((l, idx) =>
        idx === prev.length - 1 ? l : { ...l, amount: "" }
      );
      const last = cleared[cleared.length - 1];
      const disp =
        last.currency === "VES" && rate > 0
          ? totals.totalUsd * rate
          : totals.totalUsd;
      cleared[cleared.length - 1] = {
        ...last,
        amount: totals.totalUsd > 0 ? String(Number(disp.toFixed(4))) : "",
      };
      return cleared;
    });
    setStep(2);
  };

  const onCheckout = async () => {
    if (payMode === "credit") {
      const limit = parseFloat(String(selectedCustomer?.credit_limit || 0)) || 0;
      if (selectedCustomer?.credit_blocked) {
        await swal.error("Crédito bloqueado", "Este cliente no puede comprar a crédito.");
        return;
      }
      const ok = await swal.confirm(
        "Venta a crédito",
        `Total: $ ${money(totals.totalUsd)}\nLímite: $ ${money(limit)}\nSe generará CxC.`,
        "Confirmar crédito"
      );
      if (!ok) return;
    } else {
      const validLines = payLines.filter(
        (l) => l.payment_method && (parseFloat(l.amount || "0") || 0) > 0
      );
      if (!validLines.length) {
        await swal.error(
          "Pagos incompletos",
          "Agrega al menos un pago con método y monto."
        );
        return;
      }
      if (rate <= 0 && validLines.some((l) => l.currency === "VES")) {
        await swal.error("Tasa requerida", "Define tasa BCV o manual para cobros en Bs.");
        return;
      }
      const paidUsd = validLines.reduce(
        (acc, l) => acc + toUsd(parseFloat(l.amount || "0") || 0, l.currency),
        0
      );
      if (payMode === "full" && paidUsd + 0.009 < totals.totalUsd) {
        await swal.error(
          "Cobro incompleto",
          `Sumado $ ${money(paidUsd)} · Total $ ${money(totals.totalUsd)}`
        );
        return;
      }
      const changeUsd = payMode === "full" ? Math.max(paidUsd - totals.totalUsd, 0) : 0;
      if (payMode === "partial" && (paidUsd <= 0 || paidUsd >= totals.totalUsd - 0.009)) {
        await swal.error(
          "Pago parcial inválido",
          "La suma debe ser mayor a 0 y menor al total."
        );
        return;
      }
      const summary = validLines
        .map((l) => {
          const m = payMethods.find((x) => String(x.id) === l.payment_method);
          const amt = parseFloat(l.amount || "0") || 0;
          return `${m?.name || "Pago"}: ${l.currency} ${money(amt)} (≈ $ ${money(
            toUsd(amt, l.currency)
          )})`;
        })
        .join("\n");
      const ok = await swal.confirm(
        payMode === "partial" ? "Cobro parcial" : "Confirmar cobro",
        `${summary}\n\nTotal venta: $ ${money(totals.totalUsd)}\nSumado: $ ${money(paidUsd)}`,
        "Confirmar"
      );
      if (!ok) return;
    }

    if (payMode === "credit" && !customer) {
      await swal.error(
        "Crédito",
        "Las ventas a crédito requieren cliente identificado."
      );
      return;
    }
    if (invoiceMode === "personalizada" && !customer) {
      await swal.error(
        "Factura personalizada",
        "Selecciona un cliente con RIF/cédula antes de cobrar."
      );
      return;
    }

    setSubmitting(true);
    try {
      const isPersonalized = invoiceMode === "personalizada" && canFiscal;
      const sale = await createSale({
        branch: branchId,
        warehouse,
        customer: customer || undefined,
        channel: channel || undefined,
        cash_session: cashSession || undefined,
        exchange_rate: rate > 0 ? String(rate) : "0",
        currency: "USD",
        notes: [
          rate > 0 ? `Tasa USD/VES ${rate} (${rateMode})` : "",
          payMode === "credit" ? "Venta a crédito" : "",
          payMode === "partial" ? "Abono parcial mixto" : "",
          isPersonalized ? "Factura personalizada" : "Consumidor final",
        ]
          .filter(Boolean)
          .join(" | "),
        lines: cart.map((l) => {
          const rate = Number(l.taxRate || 0);
          // Lista = precio final; backend espera neto (máx 4 decimales del modelo)
          const unitNet =
            rate > 0 ? l.unitPriceUsd / (1 + rate / 100) : l.unitPriceUsd;
          const unitNetRounded = Math.round(unitNet * 1e4) / 1e4;
          return {
            product: l.productId,
            quantity: String(Math.round(Number(l.quantity) * 1e4) / 1e4),
            unit_price: String(unitNetRounded),
            discount_percent: String(Math.round(Number(l.discountPercent || 0) * 100) / 100),
            tax_rate: String(Math.round(Number(l.taxRate || 0) * 100) / 100),
            description: `${l.sku} ${l.name}`.trim(),
          };
        }),
      });

      // Pagos van EN la confirmación (atómico). Si se confirman sin pagos,
      // amount_due = total y el backend exige crédito.
      const paymentsPayload: Record<string, unknown>[] = [];
      if (payMode !== "credit") {
        const validLines = payLines.filter(
          (l) => l.payment_method && (parseFloat(l.amount || "0") || 0) > 0
        );
        let remaining = totals.totalUsd;
        for (let i = 0; i < validLines.length; i++) {
          const line = validLines[i];
          const raw = parseFloat(line.amount || "0") || 0;
          const amountUsd = toUsd(raw, line.currency);
          const applied = Math.min(amountUsd, Math.max(remaining, 0));
          const change = i === validLines.length - 1 ? Math.max(amountUsd - applied, 0) : 0;
          remaining = Math.max(remaining - applied, 0);
          if (applied <= 0 && change <= 0) continue;
          paymentsPayload.push({
            payment_method: line.payment_method,
            amount: String((applied > 0 ? applied : amountUsd).toFixed(4)),
            currency: "USD",
            change_amount: String(change.toFixed(4)),
            reference:
              line.reference ||
              (line.currency === "VES" ? `Bs ${raw} @ ${rate} USD/VES` : "") +
                (change > 0 ? ` | Vuelto $ ${change.toFixed(2)}` : ""),
          });
        }
      }

      const confirmed = (await confirmSale(String(sale.id), {
        payments: paymentsPayload,
        issue_document: true,
        prefer_fiscal: isPersonalized,
        create_fiscal_draft: isPersonalized,
        invoice_mode: isPersonalized ? "personalizada" : "final",
      })) as {
        id?: string;
        number?: string;
        fiscal_documents?: Array<{
          id: string;
          number: string;
          control_number?: string;
          is_fiscal?: boolean;
        }>;
        fiscal_document_error?: string;
      };

      const docs = confirmed?.fiscal_documents || [];
      const primaryDoc = docs[0] || null;
      if (!primaryDoc && confirmed?.fiscal_document_error) {
        await swal.error(
          "Documento no generado",
          confirmed.fiscal_document_error
        );
      }
      const docHint = primaryDoc
        ? `Doc. ${primaryDoc.number}${
            primaryDoc.control_number ? ` · Control ${primaryDoc.control_number}` : ""
          }`
        : `Venta ${sale.number || ""}`;

      const title =
        payMode === "credit"
          ? "Venta a crédito"
          : payMode === "partial"
            ? "Abono registrado"
            : "Venta cobrada";

      // Capturar datos para impresión antes de limpiar
      const printCart = [...cart];
      const printTotal = totals.totalUsd;
      const printBase = totals.subUsd;
      const printTax = totals.taxUsd;
      const printRate = rate;
      const printCustomer = custLabel;
      const printSaleRef = String(sale.number || confirmed?.number || "");
      // Número de documento = serie fiscal/ticket (F-00000001), NO el VT- de la venta
      const printDocNumber = String(primaryDoc?.number || printSaleRef || "—");
      const printControl = String(primaryDoc?.control_number || "—");
      const printIsFiscal = Boolean(primaryDoc?.is_fiscal) || isPersonalized;
      const printDocTitle = printIsFiscal ? "FACTURA" : "COMPROBANTE";

      // Limpiar ticket y quedarse en punto de venta (sin ir al historial)
      setCart([]);
      await reloadStock();
      setStep(1);

      // Diálogo único: Imprimir o Nueva venta
      const action = await swal.afterSale({
        title,
        docLabel: docHint,
        modeLabel: isPersonalized ? "Factura personalizada" : "Consumidor final",
      });

      if (action === "print") {
        // Preferir PDF oficial del backend si hay documento emitido
        if (primaryDoc?.id) {
          try {
            await openFiscalDocumentPdf(String(primaryDoc.id));
          } catch {
            /* fallback a impresión local abajo */
          }
        }
        const win = window.open("", "_blank", "width=800,height=600");
        if (win) {
          const lines = printCart
            .map((l) => {
              const unit = l.unitPriceUsd || 0; // precio final de lista
              const rateL = Number(l.taxRate || 0);
              const lineFinal =
                (l.quantity || 0) * unit * (1 - (l.discountPercent || 0) / 100);
              const lineBase = rateL > 0 ? lineFinal / (1 + rateL / 100) : lineFinal;
              const lineIva = lineFinal - lineBase;
              return `<tr>
                <td>${l.sku || ""} ${l.name || ""}</td>
                <td class="right">${l.quantity}</td>
                <td class="right">${unit.toFixed(2)}</td>
                <td class="right">${lineBase.toFixed(2)}</td>
                <td class="right">${lineIva.toFixed(2)}</td>
                <td class="right">${lineFinal.toFixed(2)}</td>
              </tr>`;
            })
            .join("");
          const companyName = companySettings?.legal_name || "Empresa";
          const companyRif = companySettings?.tax_id || "";
          const imprentaName = companySettings?.imprenta_name || "";
          const imprentaRif = companySettings?.imprenta_tax_id || "";
          const imprentaAuth = companySettings?.imprenta_authorization || "";
          const controlNote =
            printControl !== "—" && !imprentaName
              ? `<p style="font-size:9px;color:#666">N° control correlativo de serie interna (sin imprenta digital integrada). Configure el rango oficial en Fiscal → Series cuando disponga de proveedor/autorización.</p>`
              : "";
          win.document.write(`
            <html><head><title>${printDocTitle} ${printDocNumber}</title>
            <style>
              body{font-family:Arial,sans-serif;padding:20px;font-size:12px}
              table{width:100%;border-collapse:collapse;margin:10px 0}
              th,td{padding:4px 8px;border-bottom:1px solid #ddd}
              .right{text-align:right}.bold{font-weight:bold}.center{text-align:center}
              .header{border-bottom:2px solid #000;padding-bottom:10px;margin-bottom:10px}
              .footer{border-top:1px solid #000;margin-top:20px;padding-top:10px;font-size:10px}
            </style>
            </head><body>
            <div class="header center">
              <h2 style="margin:0">${companyName}</h2>
              ${companyRif ? `<p style="margin:2px">RIF: ${companyRif}</p>` : ""}
              <h1 style="margin:10px 0">${printDocTitle}</h1>
              <p style="margin:0;font-size:10px">${
                printIsFiscal
                  ? "Documento fiscal · Representación impresa"
                  : "Comprobante no fiscal · Uso interno / consumidor final"
              }</p>
            </div>
            <div style="display:flex;justify-content:space-between;margin-bottom:10px">
              <div>
                <p><strong>N° ${printIsFiscal ? "Factura" : "Comprobante"}:</strong> ${printDocNumber}</p>
                <p><strong>N° Control:</strong> ${printControl}</p>
                <p style="font-size:10px;color:#555"><strong>Ref. venta:</strong> ${printSaleRef || "—"}</p>
              </div>
              <div class="right">
                <p><strong>Fecha:</strong> ${new Date().toLocaleDateString("es-VE")}</p>
                <p><strong>Hora:</strong> ${new Date().toLocaleTimeString("es-VE")}</p>
              </div>
            </div>
            <p><strong>Cliente:</strong> ${printCustomer}</p>
            <table>
              <thead><tr>
                <th>Descripción</th><th class="right">Cant.</th><th class="right">P.Unit</th>
                <th class="right">Base</th><th class="right">IVA</th><th class="right">Total</th>
              </tr></thead>
              <tbody>${lines}</tbody>
            </table>
            <div class="right">
              <p>Base imponible: $${(printBase || 0).toFixed(2)}</p>
              <p>IVA: $${(printTax || 0).toFixed(2)}</p>
              <p class="bold">Total: $${(printTotal || 0).toFixed(2)} USD</p>
              ${
                printRate > 0
                  ? `<p>Equivalente: Bs ${((printTotal || 0) * printRate).toFixed(2)}</p>
                     <p style="font-size:10px">Tasa: ${printRate} Bs/USD</p>`
                  : ""
              }
            </div>
            <div class="footer center">
              ${imprentaName ? `<p>Imprenta digital: ${imprentaName}${imprentaRif ? ` · RIF: ${imprentaRif}` : ""}</p>` : ""}
              ${imprentaAuth ? `<p>Autorización: ${imprentaAuth}</p>` : ""}
              ${controlNote}
              <p>Representación impresa del documento emitido en SIGE</p>
            </div>
            </body></html>
          `);
          win.document.close();
          win.focus();
          setTimeout(() => {
            win.print();
          }, 300);
        } else if (!primaryDoc?.id) {
          await swal.error(
            "Sin documento para imprimir",
            confirmed?.fiscal_document_error ||
              "La venta se cobró, pero no se emitió factura/comprobante. Verifique series (TICKET/FACT) en Fiscal."
          );
        }
      }
      // "Nueva venta" / cancel → ya estamos en paso 1 con carrito vacío
    } catch (err) {
      await swal.error("No se completó la venta", getErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  const custLabel = selectedCustomer
    ? String(
        selectedCustomer.display_name ||
          selectedCustomer.full_name ||
          selectedCustomer.legal_name ||
          selectedCustomer.code
      )
    : "Sin cliente";


  // Atajos de teclado (estilo POS)
  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement;
      const isInput = target.tagName === "INPUT" || target.tagName === "TEXTAREA" || target.tagName === "SELECT";

      // F2: enfocar búsqueda
      if (e.key === "F2") {
        e.preventDefault();
        const input = document.querySelector<HTMLInputElement>('input[placeholder*="Buscar"]');
        input?.focus();
        input?.select();
        return;
      }

      // F3: pago exacto (si estamos en paso 2)
      if (e.key === "F3" && step === 2) {
        e.preventDefault();
        // Set payment to exact total
        if (payLines.length > 0) {
          updateLine(0, "amount", String(totals.totalUsd.toFixed(2)));
        }
        return;
      }

      // F4: ir a cobro o confirmar
      if (e.key === "F4") {
        e.preventDefault();
        if (step === 1 && cart.length > 0) {
          setStep(2);
        } else if (step === 2) {
          document.getElementById("checkout-btn")?.click();
        }
        return;
      }

      // Escape: limpiar o volver
      if (e.key === "Escape" && !isInput) {
        e.preventDefault();
        if (step === 2) {
          setStep(1);
        } else {
          setCart([]);
          setSearch("");
        }
        return;
      }

      // Delete: quitar última línea
      if (e.key === "Delete" && !isInput && cart.length > 0) {
        e.preventDefault();
        setCart((prev) => prev.slice(0, -1));
        return;
      }

      // Enter en búsqueda: agregar primer producto
      if (e.key === "Enter" && isInput && (target as HTMLInputElement).placeholder?.includes("Buscar")) {
        e.preventDefault();
        if (filteredProducts.length > 0) {
          addProduct(filteredProducts[0]);
          setSearch("");
        }
        return;
      }

      // + / - para ajustar cantidad
      if (!isInput && (e.key === "+" || e.key === "=")) {
        e.preventDefault();
        if (cart.length > 0) {
          const last = cart[cart.length - 1];
          updateQty(last.productId, last.quantity + 1);
        }
        return;
      }
      if (!isInput && e.key === "-") {
        e.preventDefault();
        if (cart.length > 0) {
          const last = cart[cart.length - 1];
          updateQty(last.productId, last.quantity - 1);
        }
        return;
      }
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [step, cart, filteredProducts, payLines, totals]);


  const searchCustomer = (q: string) => {
    setCustomerQuery(q);
    const needle = q.trim().toLowerCase();
    if (!needle) {
      setCustomerMatches([]);
      return;
    }
    const matches = customers.filter((c) => {
      const tax = String(c.tax_id || "").toLowerCase();
      const name = String(
        c.display_name || c.full_name || c.legal_name || c.trade_name || ""
      ).toLowerCase();
      const code = String(c.code || "").toLowerCase();
      return tax.includes(needle) || name.includes(needle) || code.includes(needle);
    });
    setCustomerMatches(matches.slice(0, 12));
  };

  const pickCustomer = (c: Record<string, unknown>) => {
    setCustomer(String(c.id));
    const tax = String(c.tax_id || "");
    const name = String(c.full_name || c.legal_name || c.display_name || c.code || "");
    setCustomerQuery(tax ? `${tax} — ${name}` : name);
    setCustomerMatches([]);
    setShowCreateCustomer(false);
  };

  const openCreateFromQuery = () => {
    const q = customerQuery.trim();
    const compact = q.replace(/\s/g, "");
    const looksLikeId = /^[VEJPG0-9\-]+$/i.test(compact) && compact.length >= 5;
    setNewCust({
      tax_id: looksLikeId ? compact.toUpperCase() : "",
      full_name: looksLikeId ? "" : q,
      phone: "",
      email: "",
    });
    setShowCreateCustomer(true);
  };

  const submitNewCustomer = async () => {
    if (!newCust.tax_id.trim() && !newCust.full_name.trim()) {
      await swal.error("Datos", "Indica cédula/RIF o nombre del comprador.");
      return;
    }
    try {
      const created = (await createCustomer({
        tax_id: newCust.tax_id.trim(),
        full_name: newCust.full_name.trim() || newCust.tax_id.trim(),
        legal_name: newCust.full_name.trim() || newCust.tax_id.trim(),
        phone: newCust.phone.trim(),
        email: newCust.email.trim(),
        person_type: "natural",
        classification: "occasional",
        credit_limit: 0,
      })) as Record<string, unknown>;
      setCustomers((prev) => [created, ...prev]);
      pickCustomer(created);
      await swal.success("Cliente creado", "Seleccionado para esta venta.");
    } catch (e) {
      await swal.error("No se creó el cliente", getErrorMessage(e));
    }
  };

  return (
    <>
      <TopBar title="Punto de venta" />
      <div className="p-3 md:p-4 max-w-[1600px] mx-auto space-y-3">
        {/* Step indicator */}
        <div className="flex items-center gap-3">
          <div
            className={step === 1 ? "sige-step-active" : "sige-step-idle"}
          >
            <span className="w-6 h-6 rounded-full bg-white/20 flex items-center justify-center text-xs">
              1
            </span>
            Productos y cliente
          </div>
          <div className="h-px flex-1 max-w-[3rem] bg-gray-300" />
          <div
            className={step === 2 ? "sige-step-active" : "sige-step-idle"}
          >
            <span className="w-6 h-6 rounded-full bg-black/5 flex items-center justify-center text-xs">
              2
            </span>
            Cobro y confirmación
          </div>
        </div>

        {/* ========== STEP 1 ========== */}
        {step === 1 && (
          <div className="space-y-3">
            {/* Context card */}
            <section className="sige-form-section">
              <div className="flex justify-between items-center gap-2 flex-wrap">
                <h2 className="sige-section-title-accent">Datos de la venta</h2>
                {sellerLabel && (
                  <span className="text-xs font-bold text-gray-500 bg-gray-100 px-3 py-1 rounded-full">
                    Vendedor: {sellerLabel}
                  </span>
                )}
              </div>
              <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-4 gap-2">
                <div>
                  {/* Tipo de documento según plan */}
                  <div className="mb-3 md:col-span-2">
                    <span className="sige-label">Tipo de documento</span>
                    {canFiscal ? (
                      <div className="mt-1 grid grid-cols-2 gap-2">
                        <button
                          type="button"
                          className={`rounded-lg border px-2 py-2 text-xs font-semibold transition ${
                            invoiceMode === "final"
                              ? "border-[#EF7522] bg-orange-50 text-[#EF7522]"
                              : "border-slate-200 bg-white text-slate-600 hover:border-slate-300"
                          }`}
                          onClick={() => setInvoiceMode("final")}
                        >
                          Consumidor final
                          <span className="mt-0.5 block text-[10px] font-normal opacity-80">
                            Predeterminado · ticket
                          </span>
                        </button>
                        <button
                          type="button"
                          className={`rounded-lg border px-2 py-2 text-xs font-semibold transition ${
                            invoiceMode === "personalizada"
                              ? "border-[#EF7522] bg-orange-50 text-[#EF7522]"
                              : "border-slate-200 bg-white text-slate-600 hover:border-slate-300"
                          }`}
                          onClick={() => setInvoiceMode("personalizada")}
                        >
                          Factura personalizada
                          <span className="mt-0.5 block text-[10px] font-normal opacity-80">
                            {canDigital ? "Fiscal · digital en plan" : "Con RIF / FACT"}
                          </span>
                        </button>
                      </div>
                    ) : (
                      <div className="mt-1 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-700">
                        <span className="font-bold">Comprobante (ticket)</span>
                        <span className="mt-0.5 block text-[10px] text-slate-500">
                          Plan {planName || "Básico"}: sin facturación fiscal. Profesional habilita FACT
                          {canDigital ? " y emisión digital" : ""}.
                        </span>
                      </div>
                    )}
                    {canFiscal && canDigital && invoiceMode === "personalizada" && (
                      <p className="mt-1 text-[10px] text-sky-700">
                        Emisión digital disponible según proveedor configurado.
                      </p>
                    )}
                  </div>
                  <label className="sige-label">
                    Cliente{invoiceMode === "personalizada" ? " * " : " "}
                    (cédula / nombre)
                    {invoiceMode === "final" ? " — opcional" : ""}
                  </label>
                  <div className="relative">
                    <input
                      className="sige-input font-semibold"
                      placeholder="Escribe cédula, RIF o nombre…"
                      value={customerQuery}
                      onChange={(e) => {
                        setCustomer("");
                        searchCustomer(e.target.value);
                      }}
                      autoComplete="off"
                    />
                    {customerQuery.trim() && !customer && (
                      <ul className="absolute z-30 mt-1 max-h-56 w-full overflow-auto rounded-xl border border-gray-200 bg-white shadow-lg">
                        {customerMatches.map((c) => (
                          <li key={String(c.id)}>
                            <button
                              type="button"
                              className="w-full px-3 py-2 text-left text-sm hover:bg-orange-50"
                              onClick={() => pickCustomer(c)}
                            >
                              <span className="font-bold text-[#20272B]">
                                {String(c.tax_id || "Sin doc.")}
                              </span>
                              <span className="text-gray-500">
                                {" — "}
                                {String(
                                  c.full_name ||
                                    c.legal_name ||
                                    c.display_name ||
                                    c.code ||
                                    ""
                                )}
                              </span>
                            </button>
                          </li>
                        ))}
                        <li className="border-t border-gray-100">
                          <button
                            type="button"
                            className="w-full px-3 py-2.5 text-left text-sm font-bold text-[#EF7522] hover:bg-orange-50"
                            onClick={openCreateFromQuery}
                          >
                            + Crear comprador
                            {customerMatches.length === 0
                              ? " (sin coincidencias)"
                              : " nuevo…"}
                          </button>
                        </li>
                      </ul>
                    )}
                  </div>
                  <div className="mt-1.5 flex flex-wrap items-center gap-2">
                    {!customer && customerQuery.trim() && customerMatches.length === 0 && (
                      <span className="text-xs text-gray-400">
                        Sin coincidencias — usa &quot;Crear comprador&quot; en la lista
                      </span>
                    )}
                    {selectedCustomer && (
                      <span className="text-xs font-medium text-gray-500">
                        Crédito ${" "}
                        {money(parseFloat(String(selectedCustomer.credit_limit || 0)) || 0)}
                        {selectedCustomer.credit_blocked ? " · BLOQUEADO" : ""}
                      </span>
                    )}
                    {customer && (
                      <button
                        type="button"
                        className="text-xs font-bold text-gray-400 hover:text-red-500"
                        onClick={() => {
                          setCustomer("");
                          setCustomerQuery("");
                          setCustomerMatches([]);
                        }}
                      >
                        Cambiar comprador
                      </button>
                    )}
                  </div>
                </div>
                <div>
                  <label className="sige-label">Almacén *</label>
                  <select
                    className="sige-input font-semibold"
                    value={warehouse}
                    onChange={(e) => setWarehouse(e.target.value)}
                  >
                    <option value="">Seleccionar…</option>
                    {warehouses.map((w) => (
                      <option key={String(w.id)} value={String(w.id)}>
                        {String(w.code || w.name)}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="sige-label">Canal de venta</label>
                  <select
                    className="sige-input font-semibold"
                    value={channel}
                    onChange={(e) => setChannel(e.target.value)}
                  >
                    <option value="">—</option>
                    {channels.map((c) => (
                      <option key={String(c.id)} value={String(c.id)}>
                        {String(c.name || c.code)}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="sige-label">Sesión de caja</label>
                  <select
                    className="sige-input font-semibold"
                    value={cashSession}
                    onChange={(e) => setCashSession(e.target.value)}
                  >
                    <option value="">Sin caja</option>
                    {cashSessions.map((s) => (
                      <option key={String(s.id)} value={String(s.id)}>
                        {String(s.cash_register_code || s.cash_register || s.id).slice(0, 24)}
                        {" · abierta"}
                      </option>
                    ))}
                  </select>
                  {!cashSessions.length && (
                    <p className="text-[11px] font-medium text-amber-600 mt-1">
                      No hay caja abierta. Abre una en Caja.
                    </p>
                  )}
                </div>
                <div className="md:col-span-2 xl:col-span-3">
                  <label className="sige-label">Tasa USD → Bs</label>
                  <div className="flex flex-wrap gap-2 items-center">
                    <div className="flex rounded-xl overflow-hidden border border-gray-200 shadow-sm">
                      <button
                        type="button"
                        className={`px-3 py-2.5 text-xs font-bold ${
                          rateMode === "bcv"
                            ? "bg-[#EF7522] text-white"
                            : "bg-white text-gray-600"
                        }`}
                        onClick={() => {
                          setRateMode("bcv");
                          loadRateBcv();
                        }}
                      >
                        BCV
                      </button>
                      <button
                        type="button"
                        className={`px-3 py-2.5 text-xs font-bold ${
                          rateMode === "manual"
                            ? "bg-[#EF7522] text-white"
                            : "bg-white text-gray-600"
                        }`}
                        onClick={() => setRateMode("manual")}
                      >
                        Manual
                      </button>
                    </div>
                    <input
                      type="number"
                      step="any"
                      className="sige-input w-36 font-bold"
                      value={rate || ""}
                      onChange={(e) => {
                        setRateMode("manual");
                        setRate(parseFloat(e.target.value) || 0);
                      }}
                    />
                    {rateMode === "bcv" && (
                      <button
                        type="button"
                        onClick={loadRateBcv}
                        className="text-xs font-bold text-[#EF7522] hover:underline px-2"
                      >
                        {rateLoading ? "Consultando…" : "Actualizar"}
                      </button>
                    )}
                    <span className="text-xs font-medium text-gray-400">{rateMeta}</span>
                  </div>
                </div>
              </div>
            </section>

            {/* Products + cart */}
            <div className="grid grid-cols-1 xl:grid-cols-5 gap-3 min-h-[20rem]">
              {/* Catalog */}
              <section className="xl:col-span-3 sige-card flex flex-col overflow-hidden min-h-[18rem]">
                <div className="p-2 border-b border-gray-100 space-y-2 bg-gradient-to-b from-white to-gray-50/40">
                  <div className="flex items-center justify-between">
                    <h2 className="sige-section-title-accent">Catálogo</h2>
                    <span className="text-[10px] font-bold text-gray-400">F2 buscar · F3 exacto · F4 cobrar · Del quitar · Esc limpiar</span>
                  </div>
                  <input
                    autoFocus
                    className="sige-input font-medium text-sm !py-2"
                    placeholder="Buscar por nombre, SKU o código de barras…"
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                  />
                  <div className="flex gap-3 items-center">
                    <select
                      className="sige-input !py-2 text-sm font-semibold flex-1"
                      value={categoryId}
                      onChange={(e) => setCategoryId(e.target.value)}
                    >
                      <option value="">Todas las categorías</option>
                      {categories.map((c) => (
                        <option key={String(c.id)} value={String(c.id)}>
                          {String(c.name || c.code)}
                        </option>
                      ))}
                    </select>
                    <span className="text-xs font-bold text-gray-400 whitespace-nowrap">
                      {filteredProducts.length} productos
                    </span>
                  </div>
                </div>
                <div className="flex-1 overflow-y-auto max-h-[24rem]">
                  {loadingCatalog && (
                    <div className="p-10 text-center text-sm font-medium text-gray-400">
                      Cargando catálogo…
                    </div>
                  )}
                  {!loadingCatalog &&
                    filteredProducts.map((p) => {
                      // sale_price del catálogo = precio FINAL al público
                      const priceFinal = parseFloat(String(p.sale_price || 0)) || 0;
                      const taxR = parseFloat(String(p.tax_rate || 0)) || 0;
                      const pid = String(p.id);
                      const stockLeft = availableStock(pid);
                      return (
                        <button
                          key={pid}
                          type="button"
                          onClick={() => addProduct(p)}
                          disabled={stockLeft <= 0 && (stockMap[pid] ?? 0) >= 0}
                          className="w-full text-left px-5 py-4 hover:bg-orange-50/90 transition flex items-center justify-between gap-4 border-b border-gray-100 disabled:opacity-50 disabled:cursor-not-allowed"
                        >
                          <div className="min-w-0">
                            <div className="font-bold text-[15px] text-[#20272B] truncate">
                              {String(p.name)}
                            </div>
                            <div className="text-xs font-semibold text-gray-400 mt-0.5">
                              {String(p.sku)}
                              {p.barcode ? ` · ${String(p.barcode)}` : ""}
                              {taxR > 0 ? ` · IVA ${taxR}%` : " · Exento"}
                            </div>
                          </div>
                          <div className="text-right shrink-0 pl-2">
                            <div className="text-base font-bold text-[#EF7522]">
                              $ {money(priceFinal)}
                              <span className="text-[10px] font-semibold text-gray-400 ml-1">c/IVA</span>
                            </div>
                            <div className="text-xs font-semibold text-gray-500">
                              Bs {rate > 0 ? money(priceFinal * rate) : "—"}
                            </div>
                            <div
                              className={`text-[11px] font-bold mt-0.5 ${
                                stockLeft <= 0
                                  ? "text-red-500"
                                  : stockLeft < 5
                                    ? "text-amber-600"
                                    : "text-emerald-600"
                              }`}
                            >
                              Stock: {stockLeft}
                            </div>
                          </div>
                        </button>
                      );
                    })}
                  {!loadingCatalog && !filteredProducts.length && (
                    <div className="p-12 text-center text-sm font-medium text-gray-400">
                      Sin productos para esta búsqueda
                    </div>
                  )}
                </div>
              </section>

              {/* Ticket */}
              <section className="xl:col-span-2 sige-card flex flex-col overflow-hidden shadow-lg shadow-orange-100/30 min-h-[18rem]">
                <div className="px-5 py-4 border-b border-gray-100 flex justify-between items-center bg-white">
                  <div>
                    <h2 className="sige-section-title-accent">Ticket</h2>
                    <p className="text-xs font-semibold text-gray-400 mt-0.5">{custLabel}</p>
                  </div>
                  <span className="text-sm font-bold text-[#EF7522] bg-orange-50 px-3 py-1 rounded-full">
                    {cart.length} ítems
                  </span>
                </div>
                <div className="flex-1 overflow-y-auto max-h-[16rem]">
                  {cart.map((l) => (
                    <div
                      key={l.productId}
                      className="px-3 py-2 border-b border-gray-100 space-y-1"
                    >
                      <div className="flex justify-between gap-2">
                        <div className="font-bold text-sm text-[#20272B] leading-snug">
                          {l.sku}
                          <span className="font-semibold text-gray-500"> · {l.name}</span>
                        </div>
                        <button
                          type="button"
                          className="text-xs font-bold text-red-500 shrink-0"
                          onClick={() => updateQty(l.productId, 0)}
                        >
                          Quitar
                        </button>
                      </div>
                      <div className="flex items-center gap-2 flex-wrap">
                        <div>
                          <span className="text-[10px] font-bold uppercase text-gray-400 block mb-0.5">
                            Cant.
                          </span>
                          <input
                            type="number"
                            min="0.0001"
                            step="any"
                            className="sige-input !py-1.5 w-16 font-bold"
                            value={l.quantity}
                            onChange={(e) =>
                              updateQty(l.productId, parseFloat(e.target.value) || 0)
                            }
                          />
                        </div>
                        <div>
                          <span className="text-[10px] font-bold uppercase text-gray-400 block mb-0.5">
                            Precio c/IVA
                          </span>
                          <div className="sige-input !py-1.5 w-24 font-bold bg-gray-50 text-gray-800 cursor-default select-none">
                            {money(l.unitPriceUsd)}
                          </div>
                          <div className="text-[10px] text-gray-500 mt-0.5 leading-snug">
                            {Number(l.taxRate) > 0 ? (
                              <>
                                Base {money(l.unitPriceUsd / (1 + l.taxRate / 100))}
                                {" · "}
                                IVA {l.taxRate}% {money(l.unitPriceUsd - l.unitPriceUsd / (1 + l.taxRate / 100))}
                              </>
                            ) : (
                              "Exento de IVA"
                            )}
                          </div>
                        </div>
                        <div>
                          <span className="text-[10px] font-bold uppercase text-gray-400 block mb-0.5">
                            Desc. %
                          </span>
                          <input
                            type="number"
                            min="0"
                            max="100"
                            step="any"
                            className="sige-input !py-1.5 w-16 font-bold"
                            value={l.discountPercent}
                            onChange={(e) =>
                              updateDiscount(l.productId, parseFloat(e.target.value) || 0)
                            }
                          />
                        </div>
                        <div className="ml-auto text-right">
                          <div className="text-sm font-bold text-[#20272B]">
                            ${" "}
                            {money(
                              l.quantity *
                                l.unitPriceUsd *
                                (1 - (l.discountPercent || 0) / 100)
                            )}
                          </div>
                          <div className="text-xs font-semibold text-gray-500">
                            Bs{" "}
                            {rate > 0
                              ? money(
                                  l.quantity *
                                    l.unitPriceUsd *
                                    (1 - (l.discountPercent || 0) / 100) *
                                    rate
                                )
                              : "—"}
                          </div>
                        </div>
                      </div>
                    </div>
                  ))}
                  {!cart.length && (
                    <div className="p-12 text-center text-sm font-medium text-gray-400">
                      Clic en un producto del catálogo para agregarlo
                    </div>
                  )}
                </div>
                <div className="border-t border-gray-100 p-3 space-y-2 bg-gray-50/90">
                  {totals.discountUsd > 0 && (
                    <div className="flex justify-between text-sm font-semibold text-emerald-700">
                      <span>Descuentos</span>
                      <span>- $ {money(totals.discountUsd)}</span>
                    </div>
                  )}
                  <div className="flex justify-between text-sm font-semibold text-gray-600">
                    <span>Base imponible</span>
                    <span>$ {money(totals.subUsd)}</span>
                  </div>
                  <div className="flex justify-between text-sm font-semibold text-gray-600">
                    <span>IVA</span>
                    <span>$ {money(totals.taxUsd)}</span>
                  </div>
                  <div className="flex justify-between items-end">
                    <span className="font-bold text-[#20272B]">Total (c/IVA)</span>
                    <div className="text-right">
                      <div className="text-2xl font-bold text-[#EF7522]">
                        $ {money(totals.totalUsd)}
                      </div>
                      <div className="text-sm font-bold text-gray-700">
                        Bs {rate > 0 ? money(totals.totalBs) : "—"}
                      </div>
                    </div>
                  </div>
                  <button
                    type="button"
                    disabled={!cart.length || !companyId}
                    onClick={goToPayment}
                    className="sige-btn-primary w-full !py-3.5 text-base shadow-lg shadow-orange-200/50"
                  >
                    Continuar al cobro →
                  </button>
                </div>
              </section>
            </div>
          </div>
        )}

        {/* ========== STEP 2 ========== */}
        {step === 2 && (
          <div className="space-y-3">
            <div className="grid grid-cols-1 lg:grid-cols-5 gap-5">
              {/* Summary */}
              <section className="lg:col-span-2 sige-card p-5 space-y-4 h-fit lg:sticky lg:top-4 shadow-lg border-2 border-[#EF7522]/20">
                <div className="flex items-center justify-between">
                  <h2 className="sige-section-title-accent">Resumen del ticket</h2>
                  <span className="text-xs font-bold bg-[#EF7522]/10 text-[#EF7522] px-2 py-1 rounded-full">
                    {cart.length} ítem{cart.length !== 1 ? "s" : ""}
                  </span>
                </div>
                <div className="rounded-xl bg-gray-50 border border-gray-100 p-4 space-y-2 text-sm">
                  <div className="flex justify-between">
                    <span className="font-semibold text-gray-500">Cliente</span>
                    <span className="font-bold text-right max-w-[60%]">{custLabel}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="font-semibold text-gray-500">Ítems</span>
                    <span className="font-bold">{cart.length}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="font-semibold text-gray-500">Tasa</span>
                    <span className="font-bold">{rate > 0 ? rate : "—"}</span>
                  </div>
                </div>
                <div className="max-h-56 overflow-y-auto space-y-2">
                  {cart.map((l) => (
                    <div
                      key={l.productId}
                      className="flex justify-between text-sm border-b border-gray-100 pb-2"
                    >
                      <span className="font-semibold text-gray-700 truncate pr-2">
                        {l.quantity} × {l.name}
                      </span>
                      <span className="font-bold shrink-0">
                        $ {money(l.quantity * l.unitPriceUsd)}
                      </span>
                    </div>
                  ))}
                </div>
                <div className="pt-2 border-t border-gray-100">
                  <div className="flex justify-between items-end">
                    <span className="font-bold">Total a cobrar</span>
                    <div className="text-right">
                      <div className="text-2xl font-bold text-[#EF7522]">
                        $ {money(totals.totalUsd)}
                      </div>
                      <div className="text-sm font-bold text-gray-600">
                        Bs {rate > 0 ? money(totals.totalBs) : "—"}
                      </div>
                    </div>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => setStep(1)}
                  className="sige-btn-ghost w-full"
                >
                  ← Volver a productos
                </button>
              </section>

              {/* Payment */}
              <section className="lg:col-span-3 sige-card p-4 space-y-4">
                <div>
                  <h2 className="sige-title text-base mb-1">Cobro</h2>
                  <p className="text-sm font-medium text-gray-500">
                    Elige contado, parcial o crédito. Puedes combinar efectivo $, bolívares y
                    transferencia.
                  </p>
                </div>

                <div>
                  <div className="sige-label mb-2">Modalidad</div>
                  <div className="grid grid-cols-3 gap-3">
                    {(
                      [
                        ["full", "Contado", "Cubre el total"],
                        ["partial", "Parcial", "Abono + saldo"],
                        ["credit", "Crédito", "Sin cobro ahora"],
                      ] as [PayMode, string, string][]
                    ).map(([mode, label, hint]) => (
                      <button
                        key={mode}
                        type="button"
                        onClick={() => setPayMode(mode)}
                        className={`rounded-2xl p-4 text-left border-2 transition shadow-sm ${
                          payMode === mode
                            ? "border-[#EF7522] bg-orange-50 shadow-orange-100"
                            : "border-gray-200 bg-white hover:border-orange-200"
                        }`}
                      >
                        <div className="font-bold text-[#20272B]">{label}</div>
                        <div className="text-xs font-medium text-gray-500 mt-1">{hint}</div>
                      </button>
                    ))}
                  </div>
                </div>

                {payMode === "credit" ? (
                  <div className="rounded-2xl border border-amber-200 bg-amber-50 px-5 py-4 text-sm font-medium text-amber-900">
                    No se registrará cobro. La venta se confirma y el total queda como cuenta por
                    cobrar del cliente <strong>{custLabel}</strong>.
                  </div>
                ) : (
                  <div className="space-y-4">
                    <div className="flex items-center justify-between gap-3 flex-wrap">
                      <div>
                        <div className="sige-label !mb-0">Métodos de pago</div>
                        <p className="text-xs font-medium text-gray-500 mt-1 max-w-xl">
                          Contado 1 método: monto fijo. Varios métodos: escribe en cualquier casilla y la otra
                          queda con el restante (USD/Bs). Si te pasas del total, se ajusta solo.
                        </p>
                      </div>
                      <button
                        type="button"
                        onClick={addPayLine}
                        className="text-sm font-bold text-[#EF7522] hover:underline shrink-0"
                      >
                        + Agregar método
                      </button>
                    </div>

                    {payLines.map((line, idx) => (
                      <div
                        key={line.id}
                        className="rounded-xl border border-gray-200 bg-white p-3 space-y-2 shadow-sm"
                      >
                        <div className="flex items-center justify-between">
                          <span className="text-xs font-bold uppercase tracking-wide text-gray-400">
                            Pago {idx + 1}
                          </span>
                          {payLines.length > 1 && (
                            <button
                              type="button"
                              className="text-xs font-bold text-red-500"
                              onClick={() => removePayLine(line.id)}
                            >
                              Quitar
                            </button>
                          )}
                        </div>
                        <div className="grid grid-cols-2 gap-2">
                          <div>
                            <label className="sige-label">Método</label>
                            <select
                              className="sige-input font-semibold"
                              value={line.payment_method}
                              onChange={(e) => {
                                const mid = e.target.value;
                                const cur = resolveMethodCurrency(mid);
                                updatePayLine(line.id, {
                                  payment_method: mid,
                                  currency: cur,
                                });
                              }}
                            >
                              <option value="">Seleccionar…</option>
                              {nonCreditMethods.map((m) => (
                                <option key={String(m.id)} value={String(m.id)}>
                                  {String(m.name)}
                                  {m.currency ? ` (${m.currency})` : ""}
                                </option>
                              ))}
                            </select>
                          </div>
                          <div>
                            <label className="sige-label">Moneda</label>
                            <div className="sige-input font-bold bg-gray-50 text-gray-700 cursor-not-allowed flex items-center">
                              {line.currency === "VES" ? "Bolívares (Bs)" : "Dólares (USD)"}
                            </div>
                            <p className="text-[11px] font-medium text-gray-400 mt-1">
                              Se define automáticamente según el método de pago.
                            </p>
                          </div>
                          <div>
                            <label className="sige-label">
                              Monto {line.currency === "VES" ? "Bs" : "USD"}
                            </label>
                            <input
                              type="text"
                              inputMode="decimal"
                              className={`sige-input font-bold text-base !py-3 ${
                                isLockedSingleFull ? "bg-gray-50 text-gray-600 cursor-not-allowed" : ""
                              }`}
                              placeholder="0.00"
                              value={line.amount}
                              readOnly={isLockedSingleFull}
                              onChange={(e) => onPayAmountChange(line.id, e.target.value)}
                              onBlur={() => onPayAmountBlur(line.id)}
                            />
                            {isLockedSingleFull && (
                              <p className="text-[11px] font-medium text-gray-400 mt-1">
                                Contado con un solo método: el monto es el total (no editable).
                                Agrega otro método para repartir el pago.
                              </p>
                            )}
                            {!isLockedSingleFull && payMode === "full" && payLines.length >= 2 && (
                              <p className="text-[11px] font-medium text-gray-400 mt-1">
                                Al escribir aquí, la otra casilla se completa con el restante.
                              </p>
                            )}
                            {line.currency === "VES" && rate > 0 && line.amount && (
                              <p className="text-xs font-semibold text-gray-400 mt-1">
                                ≈ $ {money(toUsd(parseFloat(line.amount) || 0, "VES"))}
                              </p>
                            )}
                          </div>
                          <div>
                            <label className="sige-label">Referencia / nro. transferencia</label>
                            <input
                              className="sige-input"
                              placeholder="Opcional"
                              value={line.reference}
                              onChange={(e) =>
                                updatePayLine(line.id, { reference: e.target.value })
                              }
                            />
                          </div>
                        </div>
                      </div>
                    ))}

                    <div className="rounded-2xl bg-gray-50 border border-gray-100 px-5 py-4 flex flex-wrap justify-between gap-3 items-center">
                      <div>
                        <div className="text-xs font-bold uppercase text-gray-400">
                          Sumado en USD
                        </div>
                        <div className="text-xl font-bold text-[#EF7522]">
                          $ {money(payLinesUsdTotal)}
                        </div>
                      </div>
                      <div className="text-right text-sm font-semibold text-gray-600 space-y-1">
                        {payMode === "full" ? (
                          <>
                            <div>
                              Falta: $ {money(Math.max(totals.totalUsd - payLinesUsdTotal, 0))}
                            </div>
                            {payLinesUsdTotal > totals.totalUsd + 0.009 && (
                              <div className="text-emerald-700 font-bold">
                                Vuelto: $ {money(payLinesUsdTotal - totals.totalUsd)}
                              </div>
                            )}
                          </>
                        ) : (
                          <span>
                            Pendiente estimado: ${" "}
                            {money(Math.max(totals.totalUsd - payLinesUsdTotal, 0))}
                          </span>
                        )}
                      </div>
                    </div>
                  </div>
                )}

                <button
                  type="button"
                  disabled={submitting}
                  onClick={onCheckout}
                  className="sige-btn-primary w-full !py-4 text-base shadow-lg shadow-orange-200/60"
                >
                  {submitting
                    ? "Procesando…"
                    : payMode === "credit"
                      ? "Confirmar venta a crédito"
                      : payMode === "partial"
                        ? "Registrar abono y confirmar"
                        : "Cobrar y confirmar venta"}
                </button>
              </section>
            </div>
          </div>
        )}
      </div>

      {showCreateCustomer && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
          <div className="sige-card w-full max-w-md space-y-3 p-5 shadow-xl">
            <h3 className="sige-title">Nuevo cliente / comprador</h3>
            <p className="text-xs text-gray-500">
              La cédula o RIF no coincidió con un registro. Completa los datos para crearlo.
            </p>
            <label className="block">
              <span className="sige-label">Cédula / RIF</span>
              <input
                className="sige-input font-semibold"
                value={newCust.tax_id}
                onChange={(e) => setNewCust((s) => ({ ...s, tax_id: e.target.value }))}
                placeholder="V-12345678"
              />
            </label>
            <label className="block">
              <span className="sige-label">Nombre completo</span>
              <input
                className="sige-input font-semibold"
                value={newCust.full_name}
                onChange={(e) => setNewCust((s) => ({ ...s, full_name: e.target.value }))}
                placeholder="Nombre y apellido"
              />
            </label>
            <label className="block">
              <span className="sige-label">Teléfono</span>
              <input
                className="sige-input"
                value={newCust.phone}
                onChange={(e) => setNewCust((s) => ({ ...s, phone: e.target.value }))}
              />
            </label>
            <label className="block">
              <span className="sige-label">Email</span>
              <input
                className="sige-input"
                value={newCust.email}
                onChange={(e) => setNewCust((s) => ({ ...s, email: e.target.value }))}
              />
            </label>
            <div className="flex gap-2 pt-2">
              <button type="button" className="sige-btn-ghost flex-1" onClick={() => setShowCreateCustomer(false)}>
                Cancelar
              </button>
              <button type="button" className="sige-btn-primary flex-1" onClick={submitNewCustomer}>
                Crear y usar
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
