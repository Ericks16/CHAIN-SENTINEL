"use client";

import { CandlestickChart } from "lucide-react";
import { useState } from "react";

import { EmptyState } from "@/components/shared/empty-state";
import { Panel } from "@/components/shared/panel";
import { Skeleton } from "@/components/ui/skeleton";
import { CHART_RANGES, useTokenOhlcv, type ChartRange } from "@/hooks/use-token-ohlcv";
import { cn } from "@/lib/utils";

import { CandleChart } from "./candle-chart";

export function PriceChartPanel({ address }: { address: string }) {
  const [range, setRange] = useState<ChartRange>("7d");
  const state = useTokenOhlcv(address, range);

  const selector = (
    <div role="group" aria-label="Chart range" className="flex gap-1 rounded-lg bg-secondary/70 p-0.5">
      {(Object.keys(CHART_RANGES) as ChartRange[]).map((key) => (
        <button
          key={key}
          type="button"
          onClick={() => setRange(key)}
          aria-pressed={range === key}
          className={cn(
            "rounded-md px-2.5 py-1 text-xs font-medium transition-colors",
            range === key ? "bg-card text-foreground shadow-sm" : "text-muted-foreground hover:text-foreground",
          )}
        >
          {CHART_RANGES[key].label}
        </button>
      ))}
    </div>
  );

  return (
    <Panel title="Price history" description="Real OHLCV candles from CoinGecko, in USD." action={selector}>
      {state.status === "loading" && <Skeleton className="h-72 w-full" role="status" aria-label="Loading chart" />}
      {state.status === "error" && (
        <EmptyState icon={CandlestickChart} title="Chart unavailable" description={state.message} />
      )}
      {state.status === "success" && (
        <>
          <CandleChart candles={state.series.candles} intraday={CHART_RANGES[range].timeframe !== "day"} />
          <p className="mt-3 text-[11px] leading-relaxed text-muted-foreground">
            {state.series.candles.length} candles from pool{" "}
            <span className="text-foreground">{state.series.pool_name ?? state.series.pool_address}</span>
            {state.series.token_role === "quote" &&
              " (this token is the quote asset in that pool, so the series is derived from that pool's swaps and may be short or unrepresentative)"}
            . A token can trade in many pools; this chart reflects one.
          </p>
        </>
      )}
    </Panel>
  );
}
