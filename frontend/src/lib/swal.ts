import Swal from "sweetalert2";

const brand = {
  confirmButtonColor: "#EF7522",
  cancelButtonColor: "#6B7280",
};

export const swal = {
  toast(message: string, icon: "success" | "error" | "info" | "warning" = "success") {
    return Swal.fire({
      toast: true,
      position: "top-end",
      icon,
      title: message,
      showConfirmButton: false,
      timer: 3200,
      timerProgressBar: true,
    });
  },

  success(title: string, text?: string) {
    return Swal.fire({ icon: "success", title, text, ...brand });
  },

  error(title: string, text?: string) {
    return Swal.fire({ icon: "error", title, text: text || "", ...brand });
  },

  info(title: string, text?: string) {
    return Swal.fire({ icon: "info", title, text, ...brand });
  },

  async confirm(
    title: string,
    text?: string,
    confirmText = "Confirmar",
    danger = false
  ): Promise<boolean> {
    const result = await Swal.fire({
      title,
      text,
      icon: danger ? "warning" : "question",
      showCancelButton: true,
      confirmButtonText: confirmText,
      cancelButtonText: "Cancelar",
      confirmButtonColor: danger ? "#DC2626" : "#EF7522",
      cancelButtonColor: "#6B7280",
      reverseButtons: true,
      focusCancel: true,
    });
    return result.isConfirmed;
  },

  /**
   * Tras cobrar: ofrece Imprimir sin salir del punto de venta.
   * @returns "print" | "continue"
   */
  async afterSale(opts: {
    title?: string;
    docLabel?: string;
    modeLabel?: string;
  }): Promise<"print" | "continue"> {
    const result = await Swal.fire({
      icon: "success",
      title: opts.title || "Venta cobrada",
      html: [
        opts.modeLabel ? `<p class="text-sm text-gray-600 mb-1">${opts.modeLabel}</p>` : "",
        opts.docLabel
          ? `<p class="text-base font-semibold text-gray-900">${opts.docLabel}</p>`
          : "",
        `<p class="text-sm text-gray-500 mt-2">¿Imprimir factura ahora?</p>`,
      ].join(""),
      showCancelButton: true,
      confirmButtonText: "Imprimir",
      cancelButtonText: "Nueva venta",
      confirmButtonColor: "#EF7522",
      cancelButtonColor: "#6B7280",
      reverseButtons: false,
      allowOutsideClick: false,
      focusConfirm: true,
    });
    return result.isConfirmed ? "print" : "continue";
  },

  async prompt(title: string, inputLabel: string, inputValue = ""): Promise<string | null> {
    const result = await Swal.fire({
      title,
      input: "text",
      inputLabel,
      inputValue,
      showCancelButton: true,
      confirmButtonText: "Aceptar",
      cancelButtonText: "Cancelar",
      ...brand,
    });
    if (!result.isConfirmed) return null;
    return String(result.value ?? "");
  },
};
