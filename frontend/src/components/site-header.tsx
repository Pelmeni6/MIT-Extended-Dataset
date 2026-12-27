import Link from "next/link";

export function SiteHeader() {
  return (
    <header className="border-border/80 bg-background border-b">
      <div className="mx-auto flex max-w-6xl flex-col gap-4 px-4 py-5 sm:px-6 lg:px-8">
        <div className="flex items-start gap-3">
          <span aria-hidden="true" className="bg-primary mt-1 h-10 w-1 shrink-0 rounded-full" />
          <div className="min-w-0">
            <Link href="/" className="block rounded-sm">
              <span className="text-foreground block text-sm font-semibold tracking-[0.18em] sm:text-base">
                MIT EXTENDED DATASET
              </span>
              <span className="text-muted-foreground mt-1 block text-[0.65rem] font-medium tracking-[0.22em] uppercase sm:text-xs">
                MIT ADMISSIONS RESEARCH PLATFORM
              </span>
            </Link>
          </div>
        </div>

        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <nav aria-label="Primary">
            <ul className="text-muted-foreground flex flex-wrap gap-x-6 gap-y-2 text-sm">
              <li>
                <Link
                  href="#overview"
                  className="hover:text-foreground rounded-sm transition-colors"
                >
                  Overview
                </Link>
              </li>
              <li>
                <Link
                  href="#directions"
                  className="hover:text-foreground rounded-sm transition-colors"
                >
                  Planned directions
                </Link>
              </li>
              <li>
                <Link href="#status" className="hover:text-foreground rounded-sm transition-colors">
                  Project status
                </Link>
              </li>
            </ul>
          </nav>
          <p className="text-muted-foreground text-xs">
            Independent research project. Not affiliated with MIT.
          </p>
        </div>
      </div>
    </header>
  );
}
