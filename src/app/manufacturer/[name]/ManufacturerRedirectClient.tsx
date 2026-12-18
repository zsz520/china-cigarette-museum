"use client";

import { useEffect } from "react";
import { useParams, useRouter } from "next/navigation";

// /manufacturer/:name 为旧路径，静态导出下统一跳转到 /maker/:name
export default function ManufacturerCompatibilityPage() {
  const router = useRouter();
  const params = useParams<{ name: string }>();
  const name = typeof params?.name === "string" ? params.name : "";

  useEffect(() => {
    if (name) router.replace(`/maker/${name}/`);
  }, [name, router]);

  return null;
}
