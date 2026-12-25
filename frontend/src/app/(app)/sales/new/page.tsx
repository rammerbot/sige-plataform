"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { TopBar } from "@/components/TopBar";
import { useAuth } from "@/context/AuthContext";
import {
  confirmSale,
  createSale,
  fetchBcvRate,
  fetchCategories,
  fetchChannels,
  fetchCustomers,
  fetchOpenCashSessions,
  fetchPaymentMethods,
  fetchProducts,
  fetchStockBalances,
  fetchWarehouses,
  fetchCompanyDetail,
  fetchMe,
  paySale,
} from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import { swal } from "@/lib/swal";

type CartLine = {
  productId: string;
  sku: string;
  name: string;
  quantity: number;
  unitPriceUsd: number;
  taxRate: number;
  discountPercent: number;
};

type PayMode = "full" | "partial" | "credit";

type PayLine = {
  id: string;
  payment_method: string;
  currency: "USD" | "VES";
  amount: string;
  reference: string;
};

function money(n: number, digits = 2) {
  return n.toLocaleString("es-VE", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

export default function NewSalePage() {
  const { companyId, branchId } = useAuth();
  const router = useRouter();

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

  const [payMode, setPayMode] = useState<PayMode>("full");
  const [payLines, setPayLines] = useState<PayLine[]>([
    { id: "1", payment_method: "", currency: "USD", amount: "", reference: "" },
  ]);

  const [submitting, setSubmitting] = useState(false);
  const [loadingCatalog, setLoadingCatalog] = useState(false);
  const [companySettings, setCompanySettings] = useState<Record<string, unknown> | null>(null);
  const [sellerLabel, setSellerLabel] = useState("");

  const selectedCustomer = useMemo(
    () => customers.find((c) => String(c.id) === customer),
    [customers, customer]
  );

  const nonCreditMethods = useMemo(
    () => payMethods.filter((m) => String(m.method_type) !== "credit"),
    [payMethods]
  );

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
        if (!customer && (c as Record<string, unknown>[])[0]?.id) {
          setCustomer(String((c as Record<string, unknown>[])[0].id));
        }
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

  useEffect(() => {
    if (!companyId || !warehouse) {
      setStockMap({});
      return;
    }
    fetchStockBalances({ warehouse })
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
    setCart((prev) => {
      const idx = prev.findIndex((l) => l.productId === id);
      if (idx >= 0) {
        const next = [...prev];
        next[idx] = { ...next[idx], quantity: next[idx].quantity + 1 };
        return next;
      }
      return [
        ...prev,
        {
          productId: id,
          sku: String(p.sku || ""),
          name: String(p.name || ""),
          quantity: 1,
          unitPriceUsd: parseFloat(String(p.sale_price || 0)) || 0,
          taxRate: parseFloat(String(p.tax_rate || 0)) || 0,
          discountPercent: 0,
        },
      ];
    });
    swal.toast(`${p.name} agregado`, "success");
  };

  const updateQty = (productId: string, quantity: number) => {
    setCart((prev) =>
      prev
        .map((l) =>
          l.productId === productId ? { ...l, quantity: Math.max(0, quantity) } : l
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
    for (const l of cart) {
      const gross = l.quantity * l.unitPriceUsd;
      const disc = gross * ((l.discountPercent || 0) / 100);
      const net = gross - disc;
      subUsd += net;
      discountUsd += disc;
      taxUsd += net * (l.taxRate / 100);
    }
    const totalUsd = subUsd + taxUsd;
    const r = rate > 0 ? rate : 0;
    return { subUsd, discountUsd, taxUsd, totalUsd, totalBs: totalUsd * r };
  }, [cart, rate]);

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

  const payLinesUsdTotal = useMemo(() => {
    return payLines.reduce((acc, line) => acc + lineUsd(line), 0);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [payLines, rate]);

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
  const redistribute = (
    lines: PayLine[],
    editedId: string | null,
    targetTotalUsd: number
  ): PayLine[] => {
    if (targetTotalUsd < 0) targetTotalUsd = 0;
    const result = lines.map((l) => ({ ...l }));
    if (!result.length) return result;

    // Suma de todas menos la última
    const lastIdx = result.length - 1;
    let sumBefore = 0;
    for (let i = 0; i < lastIdx; i++) {
      sumBefore += lineUsd(result[i]);
    }
    // Si la línea editada es la última, solo clamp de las anteriores ya está;
    // clamp de la última al restante respecto a las anteriores.
    if (editedId && result[lastIdx].id === editedId) {
      const maxLast = Math.max(targetTotalUsd - sumBefore, 0);
      const cur = lineUsd(result[lastIdx]);
      if (cur > maxLast + 1e-9) {
        const disp = usdToCurrency(maxLast, result[lastIdx].currency);
        result[lastIdx] = {
          ...result[lastIdx],
          amount: disp > 0 ? String(Number(disp.toFixed(4))) : "",
        };
      }
      return result;
    }

    // Resto automático en la última línea (exacto al total; el usuario puede subir la última a mano para vuelto)
    const rest = Math.max(totals.totalUsd - sumBefore, 0);
    const last = result[lastIdx];
    // Solo auto-rellenar si la última está vacía o era el residual previo
    const disp = usdToCurrency(rest, last.currency);
    result[lastIdx] = {
      ...last,
      amount: rest > 1e-9 ? String(Number(disp.toFixed(4))) : "",
    };
    return result;
  };

  const clampLineAmount = (
    lines: PayLine[],
    id: string,
    rawAmount: string,
    targetTotalUsd: number
  ): PayLine[] => {
    const idx = lines.findIndex((l) => l.id === id);
    if (idx < 0) return lines;
    const next = lines.map((l) => ({ ...l }));
    const line = next[idx];
    let amt = parseFloat(rawAmount || "0") || 0;
    if (amt < 0) amt = 0;

    const lastIdx = next.length - 1;
    // Las líneas previas (y medias) no cuentan el último saldo automático como “ocupado”
    // salvo que estemos editando la última.
    let others = 0;
    for (let i = 0; i < next.length; i++) {
      if (i === idx) continue;
      if (idx !== lastIdx && i === lastIdx) continue; // último se recalculará
      others += lineUsd(next[i]);
    }
    const maxUsd = Math.max(targetTotalUsd - others, 0);
    let usd = toUsd(amt, line.currency);
    if (usd > maxUsd + 1e-9) {
      usd = maxUsd;
      amt = usdToCurrency(maxUsd, line.currency);
    }
    next[idx] = {
      ...line,
      amount: amt > 0 ? String(Number(amt.toFixed(4))) : "",
    };
    return next;
  };

  const paymentCeiling = () => {
    // Parcial: no superar total. Contado: techo alto para permitir vuelto en última línea.
    if (payMode === "partial") return totals.totalUsd;
    return totals.totalUsd * 20; // permite sobrante (vuelto)
  };

  const updatePayLine = (id: string, patch: Partial<PayLine>) => {
    setPayLines((prev) => {
      let next = prev.map((l) => {
        if (l.id !== id) return l;
        const merged = { ...l, ...patch };
        if (patch.payment_method) {
          const m = payMethods.find((x) => String(x.id) === patch.payment_method);
          if (m?.currency) {
            merged.currency =
              String(m.currency).toUpperCase() === "VES" ? "VES" : "USD";
          }
        }
        return merged;
      });

      // Si cambió moneda, reconvertir monto mostrado manteniendo USD equivalente si es posible
      if (patch.currency) {
        const idx = next.findIndex((l) => l.id === id);
        if (idx >= 0) {
          const old = prev.find((l) => l.id === id);
          if (old) {
            const usd = lineUsd(old);
            const disp = usdToCurrency(usd, next[idx].currency);
            next[idx] = {
              ...next[idx],
              amount: usd > 0 ? String(Number(disp.toFixed(4))) : next[idx].amount,
            };
          }
        }
      }

      if (patch.amount !== undefined) {
        next = clampLineAmount(next, id, patch.amount, paymentCeiling());
        next = redistribute(next, id, paymentCeiling());
      } else if (patch.currency || patch.payment_method) {
        next = redistribute(next, null, paymentCeiling());
      }
      return next;
    });
  };

  const onPayAmountChange = (id: string, value: string) => {
    updatePayLine(id, { amount: value });
  };

  const addPayLine = () => {
    const first = nonCreditMethods[0];
    setPayLines((prev) => {
      const next = [
        ...prev,
        {
          id: String(Date.now()),
          payment_method: first ? String(first.id) : "",
          currency: (
            first && String(first.currency || "").toUpperCase() === "VES"
              ? "VES"
              : "USD"
          ) as "USD" | "VES",
          amount: "",
          reference: "",
        },
      ];
      return redistribute(next, null, paymentCeiling());
    });
  };

  const removePayLine = (id: string) => {
    setPayLines((prev) => {
      const next = prev.length <= 1 ? prev : prev.filter((l) => l.id !== id);
      return redistribute(next, null, paymentCeiling());
    });
  };

  // Si cambia el total del ticket o la tasa, rebalancear última línea
  useEffect(() => {
    if (step !== 2 || payMode === "credit") return;
    setPayLines((prev) => redistribute(prev, null, paymentCeiling()));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [totals.totalUsd, rate, step, payMode]);

  const goToPayment = async () => {
    if (!companyId || !branchId) {
      await swal.error("Contexto incompleto", "Selecciona empresa y sucursal.");
      return;
    }
    if (!customer) {
      await swal.error("Cliente requerido", "Selecciona el cliente de la venta.");
      return;
    }
    if (!warehouse) {
      await swal.error("Almacén requerido", "Selecciona el almacén de salida.");
      return;
    }
    const requireCash = Boolean(companySettings?.require_cash_session_on_sale);
    if (requireCash && !cashSession) {
      await swal.error(
        "Caja requerida",
        "Esta empresa exige una sesión de caja abierta. Abre caja y selecciónala antes de cobrar."
      );
      return;
    }
    if (!cashSession && cashSessions.length > 0) {
      const ok = await swal.confirm(
        "Sin sesión de caja",
        "No hay caja seleccionada. ¿Continuar de todos modos?",
        "Continuar"
      );
      if (!ok) return;
    }
    if (!cart.length) {
      await swal.error("Sin productos", "Agrega al menos un producto al ticket.");
      return;
    }
    // Prefill: si hay una sola línea, carga el total; si hay varias, deja el resto en la última
    setPayLines((prev) => {
      if (!prev.length) return prev;
      if (prev.length === 1) {
        const cur = prev[0].currency;
        const disp =
          cur === "VES" && rate > 0
            ? totals.totalUsd * rate
            : totals.totalUsd;
        return [
          {
            ...prev[0],
            amount: totals.totalUsd > 0 ? String(Number(disp.toFixed(4))) : "",
          },
        ];
      }
      // Varias líneas: vaciar montos y poner todo el saldo en la última
      const cleared = prev.map((l, i) =>
        i === prev.length - 1 ? l : { ...l, amount: "" }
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

    setSubmitting(true);
    try {
      const sale = await createSale({
        branch: branchId,
        warehouse,
        customer,
        channel: channel || undefined,
        cash_session: cashSession || undefined,
        exchange_rate: rate > 0 ? String(rate) : "0",
        currency: "USD",
        notes: [
          rate > 0 ? `Tasa USD/VES ${rate} (${rateMode})` : "",
          payMode === "credit" ? "Venta a crédito" : "",
          payMode === "partial" ? "Abono parcial mixto" : "",
        ]
          .filter(Boolean)
          .join(" | "),
        lines: cart.map((l) => ({
          product: l.productId,
          quantity: String(l.quantity),
          unit_price: String(l.unitPriceUsd),
          discount_percent: String(l.discountPercent || 0),
          tax_rate: String(l.taxRate),
          description: `${l.sku} ${l.name}`.trim(),
        })),
      });

      await confirmSale(String(sale.id));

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
          await paySale(String(sale.id), {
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

      await swal.success(
        payMode === "credit"
          ? "Venta a crédito"
          : payMode === "partial"
            ? "Abono registrado"
            : "Venta cobrada",
        `Documento ${sale.number || ""} procesado correctamente.`
      );
      setCart([]);
      setStep(1);
      router.push(`/sales/${sale.id}`);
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

  return (
    <>
      <TopBar title="Punto de venta" />
      <div className="p-5 md:p-6 max-w-[1600px] mx-auto space-y-5">
        {/* Step indicator */}
        <div className="flex items-center gap-3">
          <div
            className={`flex items-center gap-2 px-4 py-2 rounded-2xl shadow-sm border text-sm font-bold ${
              step === 1
                ? "bg-[#EF7522] text-white border-[#EF7522]"
                : "bg-white text-gray-500 border-gray-200"
            }`}
          >
            <span className="w-6 h-6 rounded-full bg-white/20 flex items-center justify-center text-xs">
              1
            </span>
            Productos y cliente
          </div>
          <div className="h-px flex-1 max-w-[3rem] bg-gray-300" />
          <div
            className={`flex items-center gap-2 px-4 py-2 rounded-2xl shadow-sm border text-sm font-bold ${
              step === 2
                ? "bg-[#EF7522] text-white border-[#EF7522]"
                : "bg-white text-gray-500 border-gray-200"
            }`}
          >
            <span className="w-6 h-6 rounded-full bg-black/5 flex items-center justify-center text-xs">
              2
            </span>
            Cobro y confirmación
          </div>
        </div>

        {/* ========== STEP 1 ========== */}
        {step === 1 && (
          <div className="space-y-5">
            {/* Context card */}
            <section className="sige-card p-5 space-y-4">
              <div className="flex justify-between items-center gap-2 flex-wrap">
                <h2 className="sige-title text-base">Datos de la venta</h2>
                {sellerLabel && (
                  <span className="text-xs font-bold text-gray-500 bg-gray-100 px-3 py-1 rounded-full">
                    Vendedor: {sellerLabel}
                  </span>
                )}
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
                <div>
                  <label className="sige-label">Cliente *</label>
                  <select
                    className="sige-input font-semibold"
                    value={customer}
                    onChange={(e) => setCustomer(e.target.value)}
                  >
                    <option value="">Seleccionar cliente…</option>
                    {customers.map((c) => (
                      <option key={String(c.id)} value={String(c.id)}>
                        {String(c.display_name || c.full_name || c.legal_name || c.code)}
                        {c.tax_id ? ` · ${c.tax_id}` : ""}
                      </option>
                    ))}
                  </select>
                  <div className="flex gap-2 mt-1.5 items-center flex-wrap">
                    <button
                      type="button"
                      className="text-xs font-bold text-[#EF7522] hover:underline"
                      onClick={() => {
                        const walk = customers.find(
                          (c) =>
                            String(c.code).toUpperCase() === "WALK-IN" ||
                            String(c.classification) === "occasional"
                        );
                        if (walk) {
                          setCustomer(String(walk.id));
                          swal.toast("Cliente ocasional seleccionado", "info");
                        } else {
                          swal.error(
                            "Sin cliente ocasional",
                            "Ejecuta seed_demo o crea el cliente código WALK-IN."
                          );
                        }
                      }}
                    >
                      Cliente ocasional
                    </button>
                    {selectedCustomer && (
                      <span className="text-xs font-medium text-gray-500">
                        Crédito $ {money(parseFloat(String(selectedCustomer.credit_limit || 0)) || 0)}
                        {selectedCustomer.credit_blocked ? " · BLOQUEADO" : ""}
                      </span>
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
            <div className="grid grid-cols-1 xl:grid-cols-5 gap-5 min-h-[28rem]">
              {/* Catalog */}
              <section className="xl:col-span-3 sige-card flex flex-col overflow-hidden min-h-[24rem]">
                <div className="p-4 border-b border-gray-100 space-y-3 bg-gradient-to-b from-white to-gray-50/40">
                  <h2 className="sige-title text-base">Catálogo</h2>
                  <input
                    autoFocus
                    className="sige-input font-medium text-base !py-3"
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
                <div className="flex-1 overflow-y-auto max-h-[32rem]">
                  {loadingCatalog && (
                    <div className="p-10 text-center text-sm font-medium text-gray-400">
                      Cargando catálogo…
                    </div>
                  )}
                  {!loadingCatalog &&
                    filteredProducts.map((p) => {
                      const priceUsd = parseFloat(String(p.sale_price || 0)) || 0;
                      return (
                        <button
                          key={String(p.id)}
                          type="button"
                          onClick={() => addProduct(p)}
                          className="w-full text-left px-5 py-4 hover:bg-orange-50/90 transition flex items-center justify-between gap-4 border-b border-gray-100"
                        >
                          <div className="min-w-0">
                            <div className="font-bold text-[15px] text-[#20272B] truncate">
                              {String(p.name)}
                            </div>
                            <div className="text-xs font-semibold text-gray-400 mt-0.5">
                              {String(p.sku)}
                              {p.barcode ? ` · ${String(p.barcode)}` : ""}
                            </div>
                          </div>
                          <div className="text-right shrink-0 pl-2">
                            <div className="text-base font-bold text-[#EF7522]">
                              $ {money(priceUsd)}
                            </div>
                            <div className="text-xs font-semibold text-gray-500">
                              Bs {rate > 0 ? money(priceUsd * rate) : "—"}
                            </div>
                            <div
                              className={`text-[11px] font-bold mt-0.5 ${
                                (stockMap[String(p.id)] ?? 0) <= 0
                                  ? "text-red-500"
                                  : (stockMap[String(p.id)] ?? 0) < 5
                                    ? "text-amber-600"
                                    : "text-emerald-600"
                              }`}
                            >
                              Stock: {stockMap[String(p.id)] ?? "—"}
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
              <section className="xl:col-span-2 sige-card flex flex-col overflow-hidden shadow-lg shadow-orange-100/30 min-h-[24rem]">
                <div className="px-5 py-4 border-b border-gray-100 flex justify-between items-center bg-white">
                  <div>
                    <h2 className="sige-title text-base">Ticket</h2>
                    <p className="text-xs font-semibold text-gray-400 mt-0.5">{custLabel}</p>
                  </div>
                  <span className="text-sm font-bold text-[#EF7522] bg-orange-50 px-3 py-1 rounded-full">
                    {cart.length} ítems
                  </span>
                </div>
                <div className="flex-1 overflow-y-auto max-h-[22rem]">
                  {cart.map((l) => (
                    <div
                      key={l.productId}
                      className="px-5 py-3.5 border-b border-gray-100 space-y-2"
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
                            Precio $
                          </span>
                          <input
                            type="number"
                            min="0"
                            step="any"
                            className="sige-input !py-1.5 w-20 font-bold"
                            value={l.unitPriceUsd}
                            onChange={(e) =>
                              updatePrice(l.productId, parseFloat(e.target.value) || 0)
                            }
                          />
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
                <div className="border-t border-gray-100 p-5 space-y-3 bg-gray-50/90">
                  {totals.discountUsd > 0 && (
                    <div className="flex justify-between text-sm font-semibold text-emerald-700">
                      <span>Descuentos</span>
                      <span>- $ {money(totals.discountUsd)}</span>
                    </div>
                  )}
                  <div className="flex justify-between text-sm font-semibold text-gray-500">
                    <span>Subtotal + IVA</span>
                    <span>$ {money(totals.totalUsd)}</span>
                  </div>
                  <div className="flex justify-between items-end">
                    <span className="font-bold text-[#20272B]">Total</span>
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
          <div className="space-y-5">
            <div className="grid grid-cols-1 lg:grid-cols-5 gap-5">
              {/* Summary */}
              <section className="lg:col-span-2 sige-card p-5 space-y-4 h-fit">
                <h2 className="sige-title text-base">Resumen del ticket</h2>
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
              <section className="lg:col-span-3 sige-card p-6 space-y-6">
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
                          Al modificar un monto, el <strong>último método</strong> se ajusta solo
                          con el saldo restante (según tasa). La suma no puede superar el total
                          de la venta.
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
                        className="rounded-2xl border border-gray-200 bg-white p-4 space-y-3 shadow-sm"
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
                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                          <div>
                            <label className="sige-label">Método</label>
                            <select
                              className="sige-input font-semibold"
                              value={line.payment_method}
                              onChange={(e) =>
                                updatePayLine(line.id, { payment_method: e.target.value })
                              }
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
                            <select
                              className="sige-input font-bold"
                              value={line.currency}
                              onChange={(e) =>
                                updatePayLine(line.id, {
                                  currency: e.target.value as "USD" | "VES",
                                })
                              }
                            >
                              <option value="USD">Dólares (USD)</option>
                              <option value="VES">Bolívares (Bs)</option>
                            </select>
                          </div>
                          <div>
                            <label className="sige-label">
                              Monto {line.currency === "VES" ? "Bs" : "USD"}
                            </label>
                            <input
                              type="number"
                              step="any"
                              min="0"
                              className="sige-input font-bold text-base !py-3"
                              placeholder="0.00"
                              value={line.amount}
                              onChange={(e) => onPayAmountChange(line.id, e.target.value)}
                            />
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
    </>
  );
}
