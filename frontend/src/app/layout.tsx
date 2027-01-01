import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "SIGE | Sistema Integral de Gestión Empresarial",
  description: "Plataforma ERP/SaaS multiempresa y multisucursal - Familia RammerBot",
  icons: {
    icon: "/favicon.png",
    shortcut: "/favicon.png",
    apple: "/favicon.png",
  },
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="es">
      <body className="antialiased">{children}</body>
    </html>
  );
}
