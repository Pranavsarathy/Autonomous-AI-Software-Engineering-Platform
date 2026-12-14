import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import App from "./App";

describe("DevMind AI App", () => {
  it("renders authentication screen when unauthenticated", () => {
    render(<App />);
    expect(screen.getByText("DevMind AI")).toBeDefined();
    expect(screen.getByText("Autonomous Software Engineering Platform")).toBeDefined();
  });
});
