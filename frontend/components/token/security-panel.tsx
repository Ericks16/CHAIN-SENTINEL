import { ShieldQuestion } from "lucide-react";

import { EmptyState } from "@/components/shared/empty-state";
import { Panel } from "@/components/shared/panel";
import { Badge, type BadgeTone } from "@/components/ui/badge";
import type { TokenSecurity } from "@/types/api";

interface Check {
  label: string;
  description: string;
  value: string | null;
}

/** For all three flags "no" is the safer answer; the value itself is shown verbatim. */
function toneFor(value: string | null): BadgeTone {
  if (value === "no") return "positive";
  if (value === "yes") return "negative";
  return "neutral";
}

export function SecurityPanel({ security }: { security: TokenSecurity | null }) {
  if (!security) {
    return (
      <Panel title="Token security">
        <EmptyState
          icon={ShieldQuestion}
          title="Security flags unavailable"
          description="CoinGecko did not return mint, freeze or honeypot information for this token."
        />
      </Panel>
    );
  }

  const checks: Check[] = [
    { label: "Mint authority", description: "Can new supply be minted?", value: security.mint_authority },
    { label: "Freeze authority", description: "Can holder accounts be frozen?", value: security.freeze_authority },
    { label: "Honeypot", description: "Flagged as impossible to sell?", value: security.is_honeypot },
  ];

  return (
    <Panel title="Token security" description="Flags as reported by CoinGecko. They are not an audit.">
      <ul className="divide-y divide-border">
        {checks.map(({ label, description, value }) => (
          <li key={label} className="flex items-center justify-between gap-3 py-3 first:pt-0 last:pb-0">
            <div>
              <p className="text-sm font-medium">{label}</p>
              <p className="text-xs text-muted-foreground">{description}</p>
            </div>
            <Badge tone={toneFor(value)} className="capitalize">
              {value ?? "not provided"}
            </Badge>
          </li>
        ))}
      </ul>
    </Panel>
  );
}
