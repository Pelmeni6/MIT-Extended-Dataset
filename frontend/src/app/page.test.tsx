import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { PageShell } from "@/components/page-shell";

import HomePage from "./page";

function renderHomePage() {
  return render(
    <PageShell>
      <HomePage />
    </PageShell>,
  );
}

describe("HomePage", () => {
  it("shows the platform name, subtitle and independence disclaimer", () => {
    renderHomePage();

    expect(
      screen.getByRole("heading", { level: 1, name: "MIT EXTENDED DATASET" }),
    ).toBeInTheDocument();
    expect(screen.getAllByText("MIT ADMISSIONS RESEARCH PLATFORM").length).toBeGreaterThan(0);
    expect(
      screen.getAllByText("Independent research project. Not affiliated with MIT.").length,
    ).toBeGreaterThan(0);
  });

  it("provides accessible landmarks, a skip link and labelled navigation", () => {
    renderHomePage();

    const skipLink = screen.getByRole("link", { name: /skip to main content/i });
    expect(skipLink).toHaveAttribute("href", "#main-content");

    const main = screen.getByRole("main");
    expect(main).toHaveAttribute("id", "main-content");

    expect(screen.getByRole("banner")).toBeInTheDocument();
    expect(screen.getByRole("contentinfo")).toBeInTheDocument();
    expect(screen.getByRole("navigation", { name: "Primary" })).toBeInTheDocument();
  });

  it("exposes the primary calls to action as real links", () => {
    renderHomePage();

    const main = screen.getByRole("main");

    const directionsLink = within(main).getByRole("link", { name: "Planned directions" });
    expect(directionsLink).toHaveAttribute("href", "#directions");

    const statusLink = within(main).getByRole("link", { name: "Project status" });
    expect(statusLink).toHaveAttribute("href", "#status");
  });

  it("labels planned directions as not yet available", () => {
    renderHomePage();

    const main = screen.getByRole("main");

    expect(
      within(main).getByRole("heading", { level: 3, name: "Admissions Research" }),
    ).toBeInTheDocument();
    expect(
      within(main).getByRole("heading", { level: 3, name: "Applicant Profiles" }),
    ).toBeInTheDocument();
    expect(within(main).getAllByText("Planned")).toHaveLength(2);
    expect(within(main).getByText(/do not contain admissions data yet/i)).toBeInTheDocument();
    expect(within(main).getByText(/no admissions records/i)).toBeInTheDocument();
    expect(
      within(main).getByText(/applicant explorer and analytics are not available yet/i),
    ).toBeInTheDocument();
  });

  it("renders no fabricated numeric metrics", () => {
    const { container } = renderHomePage();

    expect(container.querySelector("[data-metric]")).toBeNull();

    const directionsSection = container.querySelector("#directions");
    expect(directionsSection).not.toBeNull();
    expect(directionsSection?.textContent ?? "").not.toMatch(/\d/);

    const statusSection = container.querySelector("#status");
    expect(statusSection).not.toBeNull();
    expect(statusSection?.textContent ?? "").not.toMatch(/\d/);

    const pageText = container.textContent ?? "";
    expect(pageText).not.toMatch(/\b\d+(?:[.,]\d+)?\s*(?:%|percent)\b/i);
    expect(pageText).not.toMatch(
      /\b(?:average|median|mean|admit rate|acceptance rate|sample size|applicants|admitted)\b/i,
    );
  });
});
