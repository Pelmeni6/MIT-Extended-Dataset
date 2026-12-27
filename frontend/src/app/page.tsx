import Link from "next/link";
import { Layers, UserSearch } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

const principles = [
  {
    title: "Evidence before conclusions",
    description:
      "Every claim is meant to be traceable to its sources and verification status, with gaps shown instead of hidden.",
  },
  {
    title: "Separate scopes",
    description:
      "Official admissions statistics and individual applicant records stay apart, so neither is mistaken for the other.",
  },
  {
    title: "No invented values",
    description:
      "Missing information stays missing. The interface does not fill gaps with estimates or placeholder numbers.",
  },
];

const plannedDirections = [
  {
    title: "Admissions Research",
    description:
      "Cohort-level official statistics with source provenance, methodology notes and clear separation from individual records.",
    detail:
      "Planned for a later phase. Official statistics, charts and cohort comparisons are not available yet.",
    icon: Layers,
  },
  {
    title: "Applicant Profiles",
    description:
      "Individual applicant records built from documented claims linked to evidence, with visible verification status.",
    detail:
      "Planned for a later phase. Applicant profiles, search and comparison are not available yet.",
    icon: UserSearch,
  },
];

export default function HomePage() {
  return (
    <div>
      <section
        id="overview"
        aria-labelledby="overview-heading"
        className="border-border/60 from-secondary/30 to-background border-b bg-gradient-to-b"
      >
        <div className="mx-auto max-w-6xl px-4 py-20 sm:px-6 sm:py-24 lg:px-8 lg:py-28">
          <p className="text-brand text-xs font-semibold tracking-[0.24em] uppercase">
            Research foundation
          </p>
          <h1
            id="overview-heading"
            className="mt-4 max-w-4xl text-4xl font-semibold tracking-tight text-balance sm:text-5xl lg:text-6xl"
          >
            MIT EXTENDED DATASET
          </h1>
          <p className="text-muted-foreground mt-4 text-sm font-medium tracking-[0.22em] uppercase sm:text-base">
            MIT ADMISSIONS RESEARCH PLATFORM
          </p>
          <p className="text-muted-foreground mt-6 max-w-2xl text-base leading-relaxed sm:text-lg">
            An independent research platform for exploring publicly documented MIT admissions data
            and applicant profiles, with transparent sources, evidence and verification status.
          </p>
          <p className="text-muted-foreground mt-4 max-w-2xl text-sm leading-relaxed">
            The project is currently at the foundation stage. This site is an interface scaffold:
            data collection, the applicant explorer and analytics are not available yet.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Button asChild size="lg">
              <Link href="#directions">Planned directions</Link>
            </Button>
            <Button asChild variant="outline" size="lg">
              <Link href="#status">Project status</Link>
            </Button>
          </div>

          <ul className="border-border/60 mt-14 grid gap-6 border-t pt-8 sm:grid-cols-3">
            {principles.map((principle) => (
              <li key={principle.title}>
                <h2 className="text-foreground text-sm font-semibold">{principle.title}</h2>
                <p className="text-muted-foreground mt-2 text-sm leading-relaxed">
                  {principle.description}
                </p>
              </li>
            ))}
          </ul>
        </div>
      </section>

      <section
        id="directions"
        aria-labelledby="directions-heading"
        className="border-border/60 border-b"
      >
        <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-20 lg:px-8">
          <div className="max-w-2xl">
            <h2
              id="directions-heading"
              className="text-2xl font-semibold tracking-tight sm:text-3xl"
            >
              Planned directions
            </h2>
            <p className="text-muted-foreground mt-3 text-sm leading-relaxed sm:text-base">
              The platform is being built in stages. Both areas below are planned information
              modules; they do not contain admissions data yet.
            </p>
          </div>

          <div className="mt-10 grid gap-6 md:grid-cols-2">
            {plannedDirections.map((direction) => {
              const Icon = direction.icon;

              return (
                <Card key={direction.title} className="bg-card/80">
                  <CardHeader>
                    <div className="flex items-start justify-between gap-4">
                      <span
                        aria-hidden="true"
                        className="border-border bg-secondary text-brand flex size-10 items-center justify-center rounded-lg border"
                      >
                        <Icon className="size-5" />
                      </span>
                      <span className="border-brand/40 bg-primary/15 text-brand rounded-full border px-3 py-1 text-xs font-medium tracking-wide">
                        Planned
                      </span>
                    </div>
                    <CardTitle
                      role="heading"
                      aria-level={3}
                      className="text-card-foreground mt-4 text-lg"
                    >
                      {direction.title}
                    </CardTitle>
                    <CardDescription className="leading-relaxed">
                      {direction.description}
                    </CardDescription>
                  </CardHeader>
                  <CardContent>
                    <p className="border-border/70 text-muted-foreground border-t pt-4 text-sm leading-relaxed">
                      {direction.detail}
                    </p>
                  </CardContent>
                </Card>
              );
            })}
          </div>
        </div>
      </section>

      <section id="status" aria-labelledby="status-heading">
        <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-20 lg:px-8">
          <div className="max-w-2xl">
            <h2 id="status-heading" className="text-2xl font-semibold tracking-tight sm:text-3xl">
              Project status
            </h2>
            <p className="text-muted-foreground mt-3 text-sm leading-relaxed sm:text-base">
              This public interface is the first step of the platform. No admissions records,
              statistics or charts are displayed here.
            </p>
          </div>

          <Card className="mt-8 max-w-3xl">
            <CardHeader>
              <CardTitle role="heading" aria-level={3} className="text-base">
                What is available now
              </CardTitle>
              <CardDescription>
                A branded, responsive shell with an honest description of the project stage.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <dl className="grid gap-4 sm:grid-cols-2">
                <div className="border-border/70 bg-secondary/40 rounded-lg border p-4">
                  <dt className="text-muted-foreground text-xs font-medium tracking-wide uppercase">
                    Interface
                  </dt>
                  <dd className="text-foreground mt-1 text-sm">
                    Foundation scaffold and design system
                  </dd>
                </div>
                <div className="border-border/70 bg-secondary/40 rounded-lg border p-4">
                  <dt className="text-muted-foreground text-xs font-medium tracking-wide uppercase">
                    Data
                  </dt>
                  <dd className="text-foreground mt-1 text-sm">No admissions data published yet</dd>
                </div>
                <div className="border-border/70 bg-secondary/40 rounded-lg border p-4">
                  <dt className="text-muted-foreground text-xs font-medium tracking-wide uppercase">
                    Explorer
                  </dt>
                  <dd className="text-foreground mt-1 text-sm">Planned for a later phase</dd>
                </div>
                <div className="border-border/70 bg-secondary/40 rounded-lg border p-4">
                  <dt className="text-muted-foreground text-xs font-medium tracking-wide uppercase">
                    Analytics
                  </dt>
                  <dd className="text-foreground mt-1 text-sm">Planned for a later phase</dd>
                </div>
              </dl>
            </CardContent>
          </Card>
        </div>
      </section>
    </div>
  );
}
