import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { StatusBadge } from "./StatusBadge";

describe("StatusBadge", () => {
  it("renders verification status text", () => {
    render(<StatusBadge status="PASS" />);
    expect(screen.getByText("PASS")).toBeInTheDocument();
  });
});
