import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({ params: {} as Record<string, string> }));

vi.mock("next/navigation", async (importOriginal) => {
  const actual = await importOriginal<typeof import("next/navigation")>();
  return { ...actual, useParams: () => mocks.params };
});

import BrandDetailClient from "@/app/brand/[pinyin]/BrandDetailClient";

vi.mock("@/data/brand-catalog", () => ({
  getBrandByPinyin: (id: string) => ({ pinyin: id, name: "brand detail " + id, region: "CN" }),
  getBrandById: (id: number) => ({ pinyin: String(id), name: "brand detail " + id, region: "CN" }),
  brands: []
}));
vi.mock("@/data/region-labels", () => ({
  regionLabels: { "CN": { en: "China", zh: "中国" } }
}));

describe("Brand detail route", () => {
  beforeEach(() => {
    mocks.params = {};
  });

  it("passes the dynamic pinyin param into the brand detail page", () => {
    mocks.params = { pinyin: "huangshan" };

    render(<BrandDetailClient />);

    expect(screen.getAllByText("brand detail huangshan")[0]).toBeInTheDocument();
  });

  it("passes numeric brand ids through the same dynamic route", () => {
    mocks.params = { pinyin: "23" };

    render(<BrandDetailClient />);

    expect(screen.getAllByText("brand detail 23")[0]).toBeInTheDocument();
  });
});
