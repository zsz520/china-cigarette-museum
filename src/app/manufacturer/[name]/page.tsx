import ManufacturerRedirectClient from "./ManufacturerRedirectClient";
import { makers } from "@/data/maker-catalog";

export function generateStaticParams() {
  const params: Array<{ name: string }> = [];
  const seen = new Set<string>();

  for (const maker of makers) {
    for (const value of [maker.slug, maker.name, String(maker.id)]) {
      if (!value || seen.has(value)) continue;
      seen.add(value);
      params.push({ name: value });
    }
  }

  return params;
}

export default function ManufacturerCompatibilityPage() {
  return <ManufacturerRedirectClient />;
}
