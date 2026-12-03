"use client";

import {
  CandlestickSeries,
  ColorType,
  createChart,
  HistogramSeries,
  type UTCTimestamp,
} from "lightweight-charts";
import { useEffect, useRef } from "react";

import type { Candle } from "@/types/api";

const UP = "#28d17c";
const DOWN = "#f0616d";
const TEXT = "#8b9aa9";
const GRID = "rgba(255,255,255,0.05)";

/** Enough decimals to show ~4 significant digits, so memecoin prices are not flattened to 0.00. */
function precisionFor(price: number): number {
  if (!Number.isFinite(price) || price <= 0) return 2;
  return Math.min(12, Math.max(2, Math.ceil(-Math.log10(price)) + 4));
}

export function CandleChart({ candles, intraday }: { candles: Candle[]; intraday: boolean }) {
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const container = containerRef.current;
    if (!container || candles.length === 0) return;

    const chart = createChart(container, {
      autoSize: true,
      layout: { background: { type: ColorType.Solid, color: "transparent" }, textColor: TEXT, fontSize: 11 },
      grid: { vertLines: { color: GRID }, horzLines: { color: GRID } },
      rightPriceScale: { borderColor: GRID },
      timeScale: { borderColor: GRID, timeVisible: intraday, secondsVisible: false },
      crosshair: { vertLine: { color: TEXT, labelBackgroundColor: "#18232d" }, horzLine: { color: TEXT, labelBackgroundColor: "#18232d" } },
    });

    const precision = precisionFor(candles[candles.length - 1].close);
    const price = chart.addSeries(CandlestickSeries, {
      upColor: UP,
      downColor: DOWN,
      borderUpColor: UP,
      borderDownColor: DOWN,
      wickUpColor: UP,
      wickDownColor: DOWN,
      priceFormat: { type: "price", precision, minMove: 10 ** -precision },
    });
    price.setData(
      candles.map((c) => ({ time: c.time as UTCTimestamp, open: c.open, high: c.high, low: c.low, close: c.close })),
    );

    const volume = chart.addSeries(HistogramSeries, { priceScaleId: "", priceFormat: { type: "volume" } });
    volume.priceScale().applyOptions({ scaleMargins: { top: 0.82, bottom: 0 } });
    volume.setData(
      candles.map((c) => ({
        time: c.time as UTCTimestamp,
        value: c.volume,
        color: c.close >= c.open ? "rgba(40,209,124,0.35)" : "rgba(240,97,109,0.35)",
      })),
    );

    chart.timeScale().fitContent();
    return () => chart.remove();
  }, [candles, intraday]);

  return <div ref={containerRef} className="h-72 w-full" role="img" aria-label="Price candlestick chart with volume" />;
}
