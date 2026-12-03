"use client";

import { Loader2, ScanSearch } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { looksLikeSolanaAddress } from "@/lib/solana";

interface TokenSearchFormProps {
  initialAddress?: string;
  loading: boolean;
  onSubmit: (address: string) => void;
}

export function TokenSearchForm({ initialAddress = "", loading, onSubmit }: TokenSearchFormProps) {
  const [value, setValue] = useState(initialAddress);
  const [touched, setTouched] = useState(false);
  const invalid = touched && value.trim() !== "" && !looksLikeSolanaAddress(value);

  return (
    <form
      noValidate
      onSubmit={(event) => {
        event.preventDefault();
        setTouched(true);
        if (looksLikeSolanaAddress(value)) onSubmit(value.trim());
      }}
      className="space-y-2"
    >
      <label htmlFor="token-address" className="text-xs font-medium text-muted-foreground">
        Solana token mint address
      </label>
      <div className="flex flex-col gap-2 sm:flex-row">
        <Input
          id="token-address"
          name="address"
          value={value}
          onChange={(event) => setValue(event.target.value)}
          placeholder="e.g. So11111111111111111111111111111111111111112"
          autoComplete="off"
          spellCheck={false}
          aria-invalid={invalid}
          aria-describedby="token-address-help"
          className="font-mono"
        />
        <Button type="submit" size="lg" className="h-11 px-5" disabled={loading}>
          {loading ? <Loader2 className="animate-spin" aria-hidden /> : <ScanSearch aria-hidden />}
          {loading ? "Analyzing…" : "Analyze Token"}
        </Button>
      </div>
      <p
        id="token-address-help"
        role={invalid ? "alert" : undefined}
        className={invalid ? "text-xs text-destructive" : "text-xs text-muted-foreground"}
      >
        {invalid
          ? "This does not look like a Solana address (32–44 base58 characters)."
          : "Paste the token's mint address. Data comes from CoinGecko; nothing is estimated."}
      </p>
    </form>
  );
}
