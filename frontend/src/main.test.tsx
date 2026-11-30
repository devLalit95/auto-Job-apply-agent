import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import "@testing-library/jest-dom/vitest";

describe("foundation", () => {
  it("renders the application name", () => {
    render(
      <main>
        <h1>JobApply AI</h1>
      </main>,
    );
    expect(screen.getByRole("heading", { name: "JobApply AI" })).toBeVisible();
  });
});

