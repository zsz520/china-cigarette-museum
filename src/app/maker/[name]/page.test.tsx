import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({ params: {} as Record<string, string> }));

vi.mock("next/navigation", async (importOriginal) => {
  const actual = await importOriginal<typeof import("next/navigation")>();
  return { ...actual, useParams: () => mocks.params };
});

import MakerDetailClient from "@/app/maker/[name]/MakerDetailClient";

vi.mock("@/data/maker-catalog", () => ({
  getMakerByIdentifier: (id: string) => ({ identifier: id, englishName: "maker detail " + id, name: "maker detail " + id })
}));

describe("Maker detail route", () => {
  it("passes the dynamic name param into the maker detail page", () => {
    mocks.params = { name: "Anhui%20Tobacco" };

    render(<MakerDetailClient />);

    expect(screen.getAllByText("maker detail Anhui%20Tobacco")[0]).toBeInTheDocument();
  });
});
