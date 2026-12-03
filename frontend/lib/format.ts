const EMPTY = "—";

export function formatUsd(value: number | null): string {
  if (value === null) return EMPTY;
  if (value === 0) return "$0";
  if (Math.abs(value) < 1) {
    // Small prices (memecoins) need significant digits, not fixed decimals.
    return `$${value.toPrecision(4).replace(/\.?0+$/, "")}`;
  }
  return new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 2 }).format(value);
}

export function formatCompactUsd(value: number | null): string {
  if (value === null) return EMPTY;
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    notation: "compact",
    maximumFractionDigits: 2,
  }).format(value);
}

export function formatNumber(value: number | null): string {
  if (value === null) return EMPTY;
  return new Intl.NumberFormat("en-US").format(value);
}

export function formatPercent(value: number | null, withSign = false): string {
  if (value === null) return EMPTY;
  const sign = withSign && value > 0 ? "+" : "";
  return `${sign}${value.toFixed(2)}%`;
}

export function formatDateTime(iso: string | null): string {
  if (iso === null) return EMPTY;
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return EMPTY;
  return new Intl.DateTimeFormat("en-US", { dateStyle: "medium", timeStyle: "short" }).format(date);
}

export function shortenAddress(address: string, visible = 4): string {
  return address.length <= visible * 2 + 3 ? address : `${address.slice(0, visible)}…${address.slice(-visible)}`;
}
