import { BadgeCheck, ExternalLink } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { formatDateTime, shortenAddress } from "@/lib/format";
import type { TokenProfile } from "@/types/api";

interface ProfileLink {
  label: string;
  href: string;
}

/** Third-party metadata is untrusted: only http(s) URLs become anchors. */
function toProfileLink(url: string): ProfileLink | null {
  try {
    const parsed = new URL(url);
    if (parsed.protocol !== "https:" && parsed.protocol !== "http:") return null;
    return { label: parsed.hostname, href: parsed.toString() };
  } catch {
    return null;
  }
}

function collectLinks(profile: TokenProfile): ProfileLink[] {
  const links = profile.websites.map(toProfileLink).filter((link): link is ProfileLink => link !== null);
  if (profile.twitter_handle) {
    links.push({
      label: `@${profile.twitter_handle}`,
      href: `https://x.com/${encodeURIComponent(profile.twitter_handle)}`,
    });
  }
  return links;
}

export function TokenHeader({ profile, fetchedAt }: { profile: TokenProfile; fetchedAt: string }) {
  const links = collectLinks(profile);

  return (
    <div className="flex flex-col gap-4 sm:flex-row sm:items-start">
      {profile.image_url ? (
        // eslint-disable-next-line @next/next/no-img-element -- third-party token logos, host varies
        <img src={profile.image_url} alt="" className="size-14 rounded-full bg-secondary object-cover" />
      ) : (
        <span className="flex size-14 items-center justify-center rounded-full bg-secondary text-lg font-semibold text-muted-foreground">
          {(profile.symbol ?? "?").slice(0, 1)}
        </span>
      )}
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-2">
          <h2 className="text-xl font-semibold tracking-tight">{profile.name ?? "Unnamed token"}</h2>
          {profile.symbol && <Badge>{profile.symbol}</Badge>}
          {profile.gt_verified && (
            <Badge tone="positive">
              <BadgeCheck aria-hidden /> Verified on CoinGecko
            </Badge>
          )}
        </div>
        <p className="mt-1 font-mono text-xs text-muted-foreground" title={profile.address}>
          {shortenAddress(profile.address, 6)} · Solana
        </p>
        {profile.description && (
          <p className="mt-2 line-clamp-2 max-w-3xl text-sm text-muted-foreground">{profile.description}</p>
        )}
        <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted-foreground">
          {links.map((link) => (
            <a
              key={link.href}
              href={link.href}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 hover:text-primary"
            >
              {link.label} <ExternalLink className="size-3" aria-hidden />
            </a>
          ))}
          <span>Fetched {formatDateTime(fetchedAt)}</span>
        </div>
      </div>
    </div>
  );
}
