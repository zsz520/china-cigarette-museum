import SkuDetailClient from "./SkuDetailClient";
import { products } from "@/data/product-catalog";

export function generateStaticParams() {
  return products.map((product) => ({ id: String(product.sku_id) }));
}

export default function SkuDetailPage() {
  return <SkuDetailClient />;
}
