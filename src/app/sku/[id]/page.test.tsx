import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({ params: {} as Record<string, string> }));

vi.mock("next/navigation", async (importOriginal) => {
  const actual = await importOriginal<typeof import("next/navigation")>();
  return { ...actual, useParams: () => mocks.params };
});

import SkuDetailClient from "@/app/sku/[id]/SkuDetailClient";

vi.mock("@/data/product-catalog", () => ({
  getProductById: (id: number | string) => {
    return {
      id,
      brand: "Test Brand",
      name: "sku detail " + id,
      nameEn: "sku detail en " + id,
      brandPinyin: "test",
    };
  },
}));
vi.mock("@/data/brand-catalog", () => ({
  getBrandByPinyin: () => ({ name: "test", pinyin: "test" }),
  brands: []
}));

describe("Sku detail route", () => {
  it("passes the dynamic id param into the sku detail page", () => {
    mocks.params = { id: "3424" };

    render(<SkuDetailClient />);

    expect(screen.getAllByText(/Test Brand/)[0]).toBeInTheDocument();
  });
});
