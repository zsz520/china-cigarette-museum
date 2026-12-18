import BrandDetailClient from "./BrandDetailClient";
import { brands } from "@/data/brand-catalog";

export function generateStaticParams() {
  return brands.map((brand) => ({ pinyin: brand.pinyin }));
}

export default function BrandDetailPage() {
  return <BrandDetailClient />;
}
