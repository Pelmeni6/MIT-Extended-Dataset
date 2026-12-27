export function SiteFooter() {
  return (
    <footer className="border-border/80 bg-background border-t">
      <div className="mx-auto flex max-w-6xl flex-col gap-2 px-4 py-8 sm:flex-row sm:items-center sm:justify-between sm:px-6 lg:px-8">
        <p className="text-muted-foreground text-[0.65rem] font-medium tracking-[0.2em] uppercase">
          MIT Extended Dataset · MIT Admissions Research Platform
        </p>
        <p className="text-muted-foreground text-xs">
          Independent research project. Not affiliated with MIT.
        </p>
      </div>
    </footer>
  );
}
