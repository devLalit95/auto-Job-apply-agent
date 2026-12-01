import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import "@testing-library/jest-dom/vitest";
import { AuthPage } from "./main";

afterEach(cleanup);

describe("foundation", () => {
  it("renders the login screen", () => {
    render(<AuthPage onAuthenticated={() => undefined} />);

    expect(screen.getByRole("heading", { name: "Welcome back" })).toBeVisible();
  });

  it("can switch to registration", async () => {
    render(<AuthPage onAuthenticated={() => undefined} />);

    fireEvent.click(
      screen.getByRole("button", { name: "New here? Create an account" }),
    );
    await waitFor(() => {
      expect(
        screen.getByRole("heading", { name: "Create your account" }),
      ).toBeVisible();
    });
  });
});

