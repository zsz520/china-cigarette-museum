import rawHomeProducts from "./home-products.json";
import { totalBrands } from "./brand-catalog";

export interface HomeProductSummary {
  id: number;
  brand: string;
  name: string;
  nameEn?: string;
  image: string;
  brandPinyin: string;
  region?: string;
  price?: number;
  packPrice?: number;
}

export const homeProducts = rawHomeProducts as HomeProductSummary[];

// 统计数字由数据文件自动推导，每周爬虫更新数据后无需手改
export const homeProductStats = {
  totalBrands,
  totalProducts: homeProducts.length,
} as const;
