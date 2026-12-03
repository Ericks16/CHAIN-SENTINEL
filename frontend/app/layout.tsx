import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";

import { AccountProviders } from "@/components/account/account-providers";
import { AppShell } from "@/components/layout/app-shell";

import "./globals.css";

const geistSans = Geist({ variable: "--font-geist-sans", subsets: ["latin"] });
const geistMono = Geist_Mono({ variable: "--font-geist-mono", subsets: ["latin"] });

export const metadata: Metadata = {
  title: { default: "ChainSentinel", template: "%s · ChainSentinel" },
  description: "AI-Powered On-Chain Intelligence for the Solana ecosystem.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={`${geistSans.variable} ${geistMono.variable} dark h-full`}>
      <body className="min-h-full">
        <AccountProviders>
          <AppShell>{children}</AppShell>
        </AccountProviders>
      </body>
    </html>
  );
}
