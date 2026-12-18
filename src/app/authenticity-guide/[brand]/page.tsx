import BrandAuthenticityGuideClient from "./BrandAuthenticityGuideClient";
import { brandGuides } from "@/data/authenticity-guides";

export function generateStaticParams() {
  const pinyins = new Set(Object.keys(brandGuides));
  pinyins.add("chungwa");
  return Array.from(pinyins).map((brand) => ({ brand }));
}

export default function BrandAuthenticityGuidePage() {
  return <BrandAuthenticityGuideClient />;
}
