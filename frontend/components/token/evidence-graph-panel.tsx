"use client";

import "@xyflow/react/dist/style.css";

import { Background, Controls, ReactFlow } from "@xyflow/react";
import { useMemo } from "react";

import { Panel } from "@/components/shared/panel";
import { buildEvidenceGraph } from "@/lib/evidence-graph";
import type { InvestigationReport, TokenAnalysis } from "@/types/api";

export function EvidenceGraphPanel({
  analysis,
  report,
  height = 480,
}: {
  analysis: TokenAnalysis;
  report: InvestigationReport | null;
  height?: number;
}) {
  const { nodes, edges } = useMemo(() => buildEvidenceGraph(analysis, report), [analysis, report]);
  const findingCount = report?.findings.length ?? 0;

  return (
    <Panel
      title="Evidence Graph"
      description={
        findingCount > 0
          ? "Token → signals → evidence → verified findings. Every conclusion traces back to a CoinGecko field."
          : "Token → signals → evidence. Run the AI investigation to add verified findings to the graph."
      }
    >
      <div style={{ height }} className="overflow-hidden rounded-lg border border-border bg-background">
        <ReactFlow
          key={nodes.length} // refit the viewport when findings add nodes
          nodes={nodes}
          edges={edges}
          fitView
          fitViewOptions={{ padding: 0.15 }}
          nodesConnectable={false}
          minZoom={0.2}
          aria-label="Evidence graph"
        >
          <Background color="rgba(255,255,255,0.06)" gap={20} />
          <Controls showInteractive={false} />
        </ReactFlow>
      </div>
      <ul className="mt-3 flex flex-wrap gap-x-5 gap-y-1 text-[11px] text-muted-foreground">
        <li><span className="mr-1.5 inline-block size-2 rounded-full bg-primary" />clear</li>
        <li><span className="mr-1.5 inline-block size-2 rounded-full bg-warning" />caution</li>
        <li><span className="mr-1.5 inline-block size-2 rounded-full bg-destructive" />risk</li>
        <li><span className="mr-1.5 inline-block size-2 rounded-full bg-muted-foreground" />unknown</li>
        <li>Dashed green = AI finding that passed the audit</li>
      </ul>
    </Panel>
  );
}
