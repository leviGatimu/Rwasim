import type { Metadata } from "next";
import { Inter, JetBrains_Mono } from "next/font/google";
import "./globals.css";

const inter = Inter({ subsets: ["latin"], variable: "--font-sans" });
const mono = JetBrains_Mono({ subsets: ["latin"], variable: "--font-mono" });

export const metadata: Metadata = {
  title: "RWASIM — Rwanda Digital Twin",
  description:
    "Living simulation of Kigali: test policy decisions before the real world experiences them.",
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" className={`${inter.variable} ${mono.variable}`}>
      <body className="font-[family-name:var(--font-sans)] antialiased [&_.font-mono]:font-[family-name:var(--font-mono)]">
        {children}
      </body>
    </html>
  );
}
