"use client";

import { Menu, X } from "lucide-react";
import { useState } from "react";

import { WalletMenu } from "@/components/account/wallet-menu";
import { Button } from "@/components/ui/button";

import { Brand } from "./brand";
import { NavLinks } from "./nav-links";

export function AppShell({ children }: { children: React.ReactNode }) {
  const [menuOpen, setMenuOpen] = useState(false);

  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[17rem_1fr]">
      {/* Desktop sidebar */}
      <aside className="sticky top-0 hidden h-dvh flex-col gap-8 border-r border-sidebar-border bg-sidebar px-4 py-5 lg:flex">
        <Brand />
        <NavLinks />
        <div className="mt-auto space-y-4">
          <WalletMenu />
          <p className="px-3 text-[11px] leading-relaxed text-muted-foreground">
            Evidence-first intelligence. Every figure shown comes from a verifiable data source.
          </p>
        </div>
      </aside>

      {/* Mobile top bar */}
      <header className="sticky top-0 z-30 flex items-center justify-between border-b border-sidebar-border bg-sidebar/90 px-4 py-3 backdrop-blur lg:hidden">
        <Brand />
        <Button
          variant="ghost"
          size="icon"
          aria-label={menuOpen ? "Close navigation" : "Open navigation"}
          aria-expanded={menuOpen}
          onClick={() => setMenuOpen((open) => !open)}
        >
          {menuOpen ? <X /> : <Menu />}
        </Button>
      </header>
      {menuOpen && (
        <div className="fixed inset-x-0 top-[3.75rem] z-20 max-h-[calc(100dvh-3.75rem)] space-y-4 overflow-y-auto border-b border-sidebar-border bg-sidebar px-4 py-3 shadow-2xl lg:hidden">
          <NavLinks onNavigate={() => setMenuOpen(false)} />
          <div className="border-t border-sidebar-border pt-3">
            <WalletMenu />
          </div>
        </div>
      )}

      <main className="min-w-0 px-4 py-6 sm:px-6 lg:px-10 lg:py-9">
        <div className="mx-auto w-full max-w-6xl">{children}</div>
      </main>
    </div>
  );
}
