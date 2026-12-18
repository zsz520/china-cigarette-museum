"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";

// 旧路径 /manufacturers 在静态导出下跳转到 /makers
export default function ManufacturersCompatibilityPage() {
  const router = useRouter();

  useEffect(() => {
    router.replace("/makers/");
  }, [router]);

  return null;
}
