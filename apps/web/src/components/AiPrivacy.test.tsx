import { render, screen } from "@testing-library/react";
import { expect, test } from "vitest";
import Privacy from "@/app/privacy/page";
import { ACTIVE_LLM_PROVIDER, AiPrivacy } from "./AiPrivacy";

test("by default the privacy page says no text goes to an outside AI company", () => {
  expect(ACTIVE_LLM_PROVIDER).toBe("fake");
  render(<Privacy />);
  expect(screen.getByText(/not sent to an outside AI company/)).toBeDefined();
  expect(screen.queryByText(/Anthropic/)).toBeNull();
});

test("the Anthropic text appears only when the real LLM is switched on", () => {
  render(
    <ul>
      <AiPrivacy provider="anthropic" />
    </ul>,
  );
  expect(screen.getByText(/masked copy of your message, never the original/)).toBeDefined();
  expect(screen.getByText(/does not use data sent through its API to train/)).toBeDefined();
  expect(screen.getByText(/fixed rules alone/)).toBeDefined();
  expect(screen.queryByText(/not sent to an outside AI company/)).toBeNull();
});
