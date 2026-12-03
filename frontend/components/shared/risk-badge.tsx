import { Badge, type BadgeTone } from "@/components/ui/badge";
import type { RiskLevel } from "@/types/api";

const LEVEL: Record<RiskLevel, { label: string; tone: BadgeTone }> = {
  low: { label: "Low", tone: "positive" },
  moderate: { label: "Moderate", tone: "warning" },
  elevated: { label: "Elevated", tone: "warning" },
  high: { label: "High", tone: "negative" },
  insufficient_data: { label: "No score", tone: "neutral" },
};

export function RiskBadge({ score, level }: { score: number | null; level: RiskLevel | null }) {
  if (level === null) return <Badge>Not checked</Badge>;
  const { label, tone } = LEVEL[level];
  return (
    <Badge tone={tone}>
      {score !== null && <span className="tabular">{score}</span>} {label}
    </Badge>
  );
}
