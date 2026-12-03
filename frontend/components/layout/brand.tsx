import { ShieldCheck } from "lucide-react";

export function Brand() {
  return (
    <div className="flex items-center gap-2.5">
      <span className="flex size-8 items-center justify-center rounded-lg bg-primary/12 text-primary ring-1 ring-primary/30">
        <ShieldCheck className="size-4.5" aria-hidden />
      </span>
      <div className="leading-tight">
        <p className="text-sm font-semibold tracking-tight">ChainSentinel</p>
        <p className="text-[11px] text-muted-foreground">AI-Powered On-Chain Intelligence</p>
      </div>
    </div>
  );
}
