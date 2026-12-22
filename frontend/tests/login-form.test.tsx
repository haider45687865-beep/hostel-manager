import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  replace: vi.fn(),
  refresh: vi.fn(),
  signIn: vi.fn(),
}));

vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: mocks.replace, refresh: mocks.refresh }),
}));

vi.mock("@/services/api", () => ({
  signIn: mocks.signIn,
}));

import LoginForm from "../src/components/auth/login-form";

describe("LoginForm", () => {
  beforeEach(() => {
    mocks.replace.mockReset();
    mocks.refresh.mockReset();
    mocks.signIn.mockReset();
  });

  it("trims the username and opens the portal after successful login", async () => {
    const user = userEvent.setup();
    mocks.signIn.mockResolvedValue({});
    render(<LoginForm />);

    await user.type(screen.getByLabelText("Username"), "  manager  ");
    await user.type(screen.getByLabelText("Password"), "password");
    await user.click(screen.getByRole("button", { name: /sign in/i }));

    await waitFor(() => {
      expect(mocks.signIn).toHaveBeenCalledWith("manager", "password");
      expect(mocks.replace).toHaveBeenCalledWith("/portal");
    });
    expect(mocks.refresh).toHaveBeenCalledOnce();
  });

  it("shows a sign-in error without navigating away", async () => {
    const user = userEvent.setup();
    mocks.signIn.mockRejectedValue(new Error("Incorrect username or password"));
    render(<LoginForm />);

    await user.type(screen.getByLabelText("Username"), "manager");
    await user.type(screen.getByLabelText("Password"), "wrong");
    await user.click(screen.getByRole("button", { name: /sign in/i }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Incorrect username or password",
    );
    expect(mocks.replace).not.toHaveBeenCalled();
  });
});
