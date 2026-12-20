import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";
import { Cormorant_Garamond, Inter, Noto_Sans_Sinhala, Noto_Sans_Tamil, Noto_Serif_Sinhala, Noto_Serif_Tamil } from "next/font/google";
import { I18nProvider } from "@/lib/i18n";
import "./globals.css";

const serif = Cormorant_Garamond({ subsets: ["latin"], weight: ["500", "600", "700"], style: ["normal", "italic"], variable: "--font-serif", display: "swap" });
const sans = Inter({ subsets: ["latin"], variable: "--font-sans", display: "swap" });
const si = Noto_Sans_Sinhala({ subsets: ["sinhala"], variable: "--font-si", display: "swap" });
const siSerif = Noto_Serif_Sinhala({ subsets: ["sinhala"], variable: "--font-si-serif", display: "swap" });
const ta = Noto_Sans_Tamil({ subsets: ["tamil"], variable: "--font-ta", display: "swap" });
const taSerif = Noto_Serif_Tamil({ subsets: ["tamil"], variable: "--font-ta-serif", display: "swap" });

export const metadata: Metadata = {
  title: "ගොවි මිතුරු · Govi Mithuru",
  description: "Location-specific farming guidance for Sri Lanka in Sinhala, Tamil and English.",
  manifest: "/manifest.webmanifest",
};
export const viewport: Viewport = { width: "device-width", initialScale: 1, themeColor: "#357342" };

export default function RootLayout({ children }: { children: ReactNode }) {
  const fonts = [serif, sans, si, siSerif, ta, taSerif].map((f) => f.variable).join(" ");
  return (
    <html lang="en" className={fonts}>
      <body>
        <I18nProvider>{children}</I18nProvider>
      </body>
    </html>
  );
}
