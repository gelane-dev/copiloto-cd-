import type { Metadata, Viewport } from "next";
import { Bodoni_Moda, Hanken_Grotesk } from "next/font/google";
import "./globals.css";

// As fontes são baixadas no build e servidas pelo próprio site (nada de chamadas a terceiros no navegador).
const serifa = Bodoni_Moda({ subsets: ["latin"], weight: ["500"], variable: "--fonte-serifa", display: "swap" });
const sans = Hanken_Grotesk({ subsets: ["latin"], weight: ["400", "600"], variable: "--fonte-sans", display: "swap" });

export const metadata: Metadata = {
  title: "Copiloto do CD",
  description: "Plano do dia, relatório do turno e o Téo, copiloto do centro de distribuição.",
  robots: { index: false, follow: false },
};

export const viewport: Viewport = { themeColor: "#111111" };

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="pt-BR" className={`${serifa.variable} ${sans.variable}`}>
      <body>{children}</body>
    </html>
  );
}
