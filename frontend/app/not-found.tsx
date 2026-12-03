import { Compass } from "lucide-react";
import Link from "next/link";

import { Button } from "@/components/ui/button";

export default function NotFound() {
  return (
    <div className="mx-auto flex max-w-md flex-col items-center gap-3 py-24 text-center">
      <span className="flex size-12 items-center justify-center rounded-full bg-secondary text-muted-foreground">
        <Compass className="size-6" aria-hidden />
      </span>
      <h1 className="text-lg font-semibold">Page not found</h1>
      <p className="text-sm text-muted-foreground">That page does not exist. Start from the overview or investigate a token.</p>
      <Button render={<Link href="/" />} nativeButton={false}>
        Back to overview
      </Button>
    </div>
  );
}
