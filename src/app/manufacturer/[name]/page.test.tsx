import { render } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  replace: vi.fn(),
  params: { name: "Anhui%20Tobacco" } as Record<string, string>,
}));

vi.mock("next/navigation", async (importOriginal) => {
  const actual = await importOriginal<typeof import("next/navigation")>();
  return { ...actual, useParams: () => mocks.params, useRouter: () => ({ replace: mocks.replace }) };
});

import ManufacturerRedirectClient from "@/app/manufacturer/[name]/ManufacturerRedirectClient";

describe("Manufacturer detail compatibility route", () => {
  it("redirects the legacy manufacturer route to the maker route", () => {
    render(<ManufacturerRedirectClient />);

    expect(mocks.replace).toHaveBeenCalledWith("/maker/Anhui%20Tobacco/");
  });
});
