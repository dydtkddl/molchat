import type { Metadata, Viewport } from "next";
import RouteProgress from "@/components/common/RouteProgress";
import "./globals.css";

export const metadata: Metadata = {
  title: "MolChat — Molecular Structure Explorer",
  description: "Search, visualize, and download molecular structures from PubChem, ChEMBL, and more.",
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  maximumScale: 1,
  userScalable: false,
  viewportFit: "cover",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen min-h-[100dvh] bg-white overscroll-none">
        <RouteProgress />
        {children}
      </body>
    </html>
  );
}
