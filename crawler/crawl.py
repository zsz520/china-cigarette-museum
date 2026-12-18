#!/usr/bin/env python3
"""
ciggies.app 数据同步爬虫（中国香烟博物馆 · 每周更新）

功能：
  1. 读取 https://www.ciggies.app/sitemap.xml 获取全量 SKU / 品牌 ID；
  2. 抓取 /brands 与每个品牌页，解析品牌中文名、英文名、公司、地区、数量、Logo、简介；
  3. 抓取产品详情页（JSON-LD + 服务端渲染 DOM），解析名称、价格、规格、条码、评分、图集、中英文说明；
  4. 生成网页所需的全部数据文件：
       src/data/products.json
       src/data/brands.json
       src/data/brand-catalog.ts
       src/data/home-products.json
       src/data/gallery-products.json
       src/data/manufacturers.json
       crawler/brand_pinyin.json
  5. 中文补全：产品/品牌说明优先取源站中文；源站没有中文时按规格生成中文说明，保证每个条目都有中文字段。

用法：
  python crawler/crawl.py                 # 全量刷新（默认，每周定时任务使用）
  python crawler/crawl.py --mode incremental   # 只抓新增 SKU，其余沿用本地数据
  python crawler/crawl.py --limit 5 --out-dir .tmp-data  # 小样本测试并输出到指定目录
"""

import argparse
import concurrent.futures
import json
import os
import random
import re
import sys
import threading
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import urljoin, urlparse, parse_qs

import requests
from bs4 import BeautifulSoup

try:
    from pypinyin import lazy_pinyin
except ImportError:  # pragma: no cover
    lazy_pinyin = None

BASE_URL = "https://www.ciggies.app"
SITEMAP_URL = f"{BASE_URL}/sitemap.xml"
BRANDS_URL = f"{BASE_URL}/brands"

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATA_DIR = ROOT / "src" / "data"
PINYIN_FILE = Path(__file__).resolve().parent / "brand_pinyin.json"

CST = timezone(timedelta(hours=8))

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}

REGION_BY_CATEGORY = {
    "mainland": "大陆·Mainland China",
    "hk_macau_taiwan": "港澳台·HK · Macau · Taiwan",
    "foreign": "国外·International",
    "historical": "历史·Historical",
}

BRAND_REGION_BY_TEXT = {
    "mainland china": "mainland",
    "mainland": "mainland",
    "hk · macau · taiwan": "hkmo",
    "hong kong · macau · taiwan": "hkmo",
    "hk, macau & taiwan": "hkmo",
    "international": "international",
    "foreign": "international",
    "historical": "historical",
}

PRODUCT_REGION_KEYS = {
    "大陆·Mainland China": "mainland",
    "港澳台·HK · Macau · Taiwan": "hkmo",
    "国外·International": "international",
    "历史·Historical": "historical",
}

_thread_local = threading.local()


def get_session():
    sess = getattr(_thread_local, "session", None)
    if sess is None:
        sess = requests.Session()
        sess.headers.update(HEADERS)
        adapter = requests.adapters.HTTPAdapter(pool_connections=4, pool_maxsize=4)
        sess.mount("https://", adapter)
        sess.mount("http://", adapter)
        _thread_local.session = sess
    return sess


def fetch(url, retries=4, timeout=30):
    """带重试的 GET；404 返回 None，其他失败抛异常。"""
    last_err = None
    for attempt in range(retries):
        try:
            time.sleep(random.uniform(0.05, 0.15))
            resp = get_session().get(url, timeout=timeout)
            if resp.status_code == 404:
                return None
            if resp.status_code in (403, 429, 500, 502, 503, 504):
                last_err = f"HTTP {resp.status_code}"
                time.sleep(1.5 * (2 ** attempt) + random.random())
                continue
            resp.raise_for_status()
            return resp.text
        except Exception as exc:  # noqa: BLE001
            last_err = str(exc)
            time.sleep(1.0 * (2 ** attempt) + random.random())
    raise RuntimeError(f"fetch failed: {url}: {last_err}")


def norm_url(value):
    if not value:
        return ""
    url = urljoin(BASE_URL + "/", value)
    if url.startswith("https://ciggies.app/"):
        url = "https://www.ciggies.app/" + url[len("https://ciggies.app/"):]
    return url


def strip_unit(value, unit):
    if value is None:
        return None
    text = value.strip()
    if unit:
        text = re.sub(r"\s*" + re.escape(unit) + r"\s*$", "", text, flags=re.I).strip()
    m = re.search(r"-?\d+(?:\.\d+)?", text)
    return m.group(0) if m else (text or None)


def to_number(value):
    if value is None:
        return None
    try:
        num = float(str(value).replace(",", "").strip())
    except ValueError:
        return None
    return int(num) if num.is_integer() else num


def split_languages(lines):
    """按中文字符占比把文本行分为英文/中文两组。"""
    en_parts, cn_parts = [], []
    for raw in lines:
        line = raw.strip()
        if len(line) < 2:
            continue
        cjk = sum(1 for ch in line if "\u4e00" <= ch <= "\u9fff")
        latin = sum(1 for ch in line.lower() if "a" <= ch <= "z")
        if cjk >= 2 and cjk >= latin * 0.25:
            cn_parts.append(line)
        else:
            en_parts.append(line)
    return "\n\n".join(en_parts), "\n\n".join(cn_parts)


def parse_jsonld_product(html):
    blocks = re.findall(
        r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', html, flags=re.S
    )
    for block in blocks:
        try:
            data = json.loads(block.strip())
        except Exception:  # noqa: BLE001
            continue
        items = data if isinstance(data, list) else [data]
        for item in items:
            if isinstance(item, dict) and item.get("@type") == "Product":
                return item
    return {}


def details_lines(details):
    for summary in details.find_all("summary"):
        summary.decompose()
    return [line.strip() for line in details.get_text("\n", strip=True).split("\n") if line.strip()]


def parse_product(html, sku_id, brand_id=None, brand_name=None, crawled_at=None):
    ld = parse_jsonld_product(html)
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "template"]):
        tag.decompose()

    main = soup.select_one("main") or soup
    header = soup.select_one("div.pack-info header") or main.find("header")

    # 名称
    h1 = header.find("h1") if header else None
    name = h1.get_text(" ", strip=True) if h1 else (ld.get("name") or "")
    name_en = ""
    if isinstance(ld.get("alternateName"), str):
        name_en = ld["alternateName"].strip()
    if not name_en and header:
        for p in header.find_all("p"):
            text = p.get_text(" ", strip=True)
            if text and text != name and not re.search(r"[\u4e00-\u9fff]", text):
                name_en = text
                break

    # 品牌
    brand = ""
    if isinstance(ld.get("brand"), dict):
        brand = (ld["brand"].get("name") or "").strip()
    elif isinstance(ld.get("brand"), str):
        brand = ld["brand"].strip()
    if not brand:
        brand = brand_name or ""
    if brand_id is None:
        for a in soup.select('a[href^="/brand/"]'):
            m = re.search(r"/brand/(\d+)", a.get("href", ""))
            if m:
                brand_id = int(m.group(1))
                break

    # 地区
    region = ""
    region_el = header.select_one('a[href*="category="]') if header else None
    if region_el:
        qs = parse_qs(urlparse(region_el.get("href", "")).query)
        category = (qs.get("category") or [""])[0]
        region = REGION_BY_CATEGORY.get(category, "")
        if not region:
            text = region_el.get_text(" ", strip=True).lower()
            for key, val in REGION_BY_CATEGORY.items():
                if key.replace("_", " ") in text:
                    region = val
                    break
    if not region:
        region = "大陆·Mainland China"

    # 公司 / 价格
    company = ""
    if header:
        for p in header.find_all("p"):
            text = p.get_text(" ", strip=True)
            if not text or text == name or text == name_en:
                continue
            if re.search(r"(公司|集团|厂|有限责任公司|烟草)", text):
                company = text
                break
    price = None
    if header:
        for span in header.find_all("span"):
            m = re.fullmatch(r"¥\s*([\d,]+)", span.get_text(strip=True))
            if m:
                price = int(m.group(1).replace(",", ""))
                break
    if price is None:
        m = re.search(r"¥\s*([\d,]+)", header.get_text(" ", strip=True)) if header else None
        if m:
            price = int(m.group(1).replace(",", ""))

    # 图集：优先缩略图按钮，其次 pack view 主图，再退回 JSON-LD
    images = []
    seen = set()

    def add_image(url):
        url = norm_url(url)
        if url and url not in seen and "/api/img/products/" in url:
            seen.add(url)
            images.append(url)

    for img in main.select("button.pack-photo-thumbnail img"):
        add_image(img.get("src"))
    if not images:
        for img in main.select("img"):
            alt = img.get("alt") or ""
            src = img.get("src") or ""
            if "/api/img/products/" in src and "pack view" in alt:
                add_image(src)
    if not images:
        ld_images = ld.get("image")
        if isinstance(ld_images, str):
            ld_images = [ld_images]
        for url in ld_images or []:
            add_image(url)
    if not images:
        for m in re.finditer(r"/api/img/products/[A-Za-z0-9._-]+\.(?:png|jpg|jpeg|gif|webp)", html, flags=re.I):
            add_image(m.group(0))
            if len(images) >= 1:
                break
    image = images[0] if images else ""

    # 规格 / 价格 / 条码 / 评分
    specs = {}
    pricing = {}
    barcodes = {}
    rating_values = {}
    for dt, dd in zip(soup.select("dt"), soup.select("dd")):
        key = dt.get_text(" ", strip=True)
        val = dd.get_text(" ", strip=True)
        if not key or not val:
            continue
        if key == "Tobacco":
            specs["Tobacco Type"] = val
        elif key == "Format":
            specs["Format"] = val
        elif key == "Length":
            number = strip_unit(val, "mm")
            if number:
                specs["Length"] = number
        elif key == "Per pack":
            number = strip_unit(val, None)
            if number:
                specs["Count/Box"] = number
        elif key == "Packs per carton":
            number = strip_unit(val, None)
            if number:
                specs["Boxes/Carton"] = number
        elif key in ("Tar", "Nicotine", "CO"):
            number = strip_unit(val, "mg")
            if number:
                specs[key] = number
        elif key in ("Carton", "Wholesale", "Pack price"):
            m = re.search(r"¥\s*([\d,]+(?:\.\d+)?)", val)
            if m:
                pricing_key = {"Carton": "carton", "Wholesale": "wholesale", "Pack price": "pack"}[key]
                pricing[pricing_key] = f"¥{m.group(1).replace(',', '')}"
        elif key == "Pack barcode":
            m = re.search(r"\d{8,14}", val)
            if m:
                barcodes["box_barcode"] = m.group(0)
        elif key == "Carton barcode":
            m = re.search(r"\d{8,14}", val)
            if m:
                barcodes["carton_barcode"] = m.group(0)
        elif key in ("Taste", "Pack", "Value", "Overall"):
            m = re.search(r"([\d.]+)", val)
            if m:
                rating_values[key.lower()] = to_number(m.group(1))

    if price is not None:
        pricing["pack"] = f"¥{price}"

    # 评分票数
    votes = 0
    for details in soup.find_all("details"):
        summary = details.find("summary")
        if summary and "Archive ratings" in summary.get_text(" ", strip=True):
            text = details.get_text(" ", strip=True)
            m = re.search(r"([\d,]+)\s*votes", text)
            if m:
                votes = int(m.group(1).replace(",", ""))
            break
    ratings = {"votes": votes}
    ratings.update(rating_values)

    # 说明文字（About this pack / Catalog notes）
    desc_en_parts, desc_cn_parts = [], []
    for details in soup.find_all("details"):
        summary = details.find("summary")
        if not summary:
            continue
        title = summary.get_text(" ", strip=True)
        if title not in ("About this pack", "Catalog notes"):
            continue
        en, cn = split_languages(details_lines(details))
        if en:
            desc_en_parts.append(en)
        if cn:
            desc_cn_parts.append(cn)
    description_en = "\n\n".join(desc_en_parts) or (ld.get("description") or "")
    description_cn = "\n\n".join(desc_cn_parts)

    record = {
        "sku_id": int(sku_id),
        "url": f"{BASE_URL}/sku/{sku_id}",
        "crawled_at": crawled_at or datetime.now(CST).isoformat(),
        "name": name,
        "name_en": name_en,
        "brand": brand,
        "image": image,
    }
    if price is not None:
        record["price"] = price
        record["currency"] = "CNY"
    record["description_en"] = description_en
    record["description_cn"] = description_cn
    record["region"] = region
    if company:
        record["manufacturer"] = company
    if images:
        record["images"] = [{"type": f"gallery_{i + 1}", "url": url} for i, url in enumerate(images)]
        record["image_count"] = len(images)
    if specs:
        record["specifications"] = specs
    if pricing:
        record["pricing"] = pricing
    if barcodes:
        record["barcodes"] = barcodes
    record["ratings"] = ratings
    if brand_id is not None:
        record["brand_id"] = int(brand_id)
        record["brand_name"] = brand
    return record


def parse_brand(html, brand_id, crawled_at=None):
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "template"]):
        tag.decompose()
    main = soup.select_one("main") or soup
    header = main.find("header") or main

    h1 = header.find("h1")
    name, name_en = "", ""
    if h1:
        spans = h1.find_all("span", recursive=False)
        if spans:
            name = spans[0].get_text(" ", strip=True)
            if len(spans) > 1:
                name_en = spans[1].get_text(" ", strip=True)
        if not name:
            name = h1.get_text(" ", strip=True)

    region = "mainland"
    count = 0
    company = ""
    for p in header.find_all("p"):
        text = p.get_text(" ", strip=True)
        if not text:
            continue
        m = re.match(r"^(.*?)\s*·\s*([\d,]+)\s*packs$", text)
        if m:
            count = int(m.group(2).replace(",", ""))
            reg_text = m.group(1).strip().lower()
            region = BRAND_REGION_BY_TEXT.get(reg_text, "mainland")
            continue
        classes = p.get("class") or []
        # 公司行：短文本、带 text-sm 样式、不含句号；避免把简介段落误当公司
        if (
            "text-sm" in classes
            and len(text) <= 40
            and "。" not in text
            and text != name_en
            and text != name
            and re.search(r"(公司|集团|厂|有限责任公司|烟草)", text)
        ):
            company = text

    logo = ""
    logo_img = main.select_one('img[src*="/api/img/brands/"]')
    if logo_img:
        logo = norm_url(logo_img.get("src"))

    desc_en, desc_cn = "", ""
    for details in main.find_all("details"):
        summary = details.find("summary")
        if summary and "About the brand" in summary.get_text(" ", strip=True):
            desc_en, desc_cn = split_languages(details_lines(details))
            break
    if not desc_en and not desc_cn:
        # 部分品牌页没有折叠的 About the brand，简介直接放在 header 的 <p> 中
        extra_lines = []
        for p in header.find_all("p"):
            text = p.get_text(" ", strip=True)
            if not text or text == company or text == name or text == name_en:
                continue
            if re.match(r"^.*?\s*·\s*[\d,]+\s*packs$", text):
                continue
            extra_lines.append(text)
        desc_en, desc_cn = split_languages(extra_lines)

    product_ids = []
    seen = set()
    for a in main.select('a[href^="/sku/"]'):
        m = re.search(r"/sku/(\d+)", a.get("href", ""))
        if m:
            sid = int(m.group(1))
            if sid not in seen:
                seen.add(sid)
                product_ids.append(sid)

    return {
        "id": int(brand_id),
        "name": name,
        "name_en": name_en,
        "product_count": count,
        "url": f"{BASE_URL}/brand/{brand_id}",
        "logo": logo,
        "description_en": desc_en,
        "description_cn": desc_cn,
        "company": company,
        "region": region,
        "product_ids": product_ids,
        "crawled_at": crawled_at or datetime.now(CST).isoformat(),
    }


def build_cn_fallback(product):
    """源站缺少中文说明时，按规格拼出准确的中文说明。"""
    specs = product.get("specifications") or {}
    tobacco = specs.get("Tobacco Type") or ""
    fmt = specs.get("Format") or ""
    length = specs.get("Length")
    per_box = specs.get("Count/Box")
    boxes = specs.get("Boxes/Carton")
    head = f"{tobacco}卷烟" if tobacco else "卷烟"
    if fmt:
        head += f"（{fmt}）"
    details = []
    if length:
        details.append(f"长{length}毫米")
    if per_box:
        details.append(f"每盒{per_box}支")
    if boxes:
        details.append(f"每条{boxes}盒")
    if details:
        return f"{head}，" + "，".join(details) + "。"
    extra = []
    if specs.get("Tar"):
        extra.append(f"焦油量{specs['Tar']}mg")
    if specs.get("Nicotine"):
        extra.append(f"烟碱量{specs['Nicotine']}mg")
    if specs.get("CO"):
        extra.append(f"一氧化碳量{specs['CO']}mg")
    if extra:
        return f"{head}，" + "，".join(extra) + "。"
    brand = product.get("brand") or ""
    return f"{brand}旗下{product.get('name') or '卷烟'}产品档案。"


def build_brand_cn_fallback(brand):
    name = brand.get("name") or "该品牌"
    company = brand.get("company") or ""
    if company:
        return f"「{name}」是{company}旗下的卷烟品牌。"
    return f"「{name}」卷烟品牌档案。"


def slugify_pinyin(name):
    if lazy_pinyin is None:
        return ""
    parts = lazy_pinyin(name)
    slug = "".join(ch for ch in "".join(parts).lower() if ch.isalnum())
    return slug


def load_pinyin_map():
    if PINYIN_FILE.exists():
        return json.loads(PINYIN_FILE.read_text(encoding="utf-8"))
    return {}


def save_pinyin_map(mapping):
    PINYIN_FILE.write_text(
        json.dumps(dict(sorted(mapping.items())), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def ensure_pinyin(name, brand_id, mapping, used):
    existing = mapping.get(name)
    if existing:
        used.add(existing)
        return existing
    slug = slugify_pinyin(name) or f"brand-{brand_id}"
    candidate = slug
    n = 2
    while candidate in used:
        candidate = f"{slug}-{brand_id}" if n == 2 else f"{slug}-{brand_id}-{n}"
        n += 1
    mapping[name] = candidate
    used.add(candidate)
    return candidate


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n",
        encoding="utf-8",
    )


def compact_product_for_catalog(product):
    """生成 home-products / gallery-products 所需的精简结构。"""
    name = re.sub(r"^[^（]*（", "", product["name"])
    name = re.sub(r"）$", "", name) or product["name"]
    return name


def generate_outputs(products, brands, data_dir, pinyin_map, mode="full"):
    data_dir = Path(data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)
    used = set()
    brand_by_id = {b["id"]: b for b in brands}
    brand_by_name = {b["name"]: b for b in brands}

    # 产品按品牌顺序聚合（品牌页顺序 = 站内展示顺序），未归属的按 sku 倒序补在末尾
    ordered = []
    seen = set()
    for brand in brands:
        for sid in brand.get("product_ids", []):
            p = products.get(sid)
            if p and sid not in seen:
                seen.add(sid)
                ordered.append(p)
    for sid in sorted(products.keys(), reverse=True):
        if sid not in seen:
            seen.add(sid)
            ordered.append(products[sid])

    # 品牌计数以实际产品数为准
    count_by_brand = {}
    for p in ordered:
        bid = p.get("brand_id")
        if bid is not None:
            count_by_brand[bid] = count_by_brand.get(bid, 0) + 1
    for brand in brands:
        if brand["id"] in count_by_brand:
            brand["product_count"] = count_by_brand[brand["id"]]

    # 产品补充：manufacturer、中文说明、品牌名
    for p in ordered:
        brand = brand_by_id.get(p.get("brand_id")) or brand_by_name.get(p.get("brand"))
        if brand:
            p["brand_id"] = brand["id"]
            p["brand_name"] = brand["name"]
            p["brand"] = brand["name"]
            if not p.get("manufacturer") and brand.get("company"):
                p["manufacturer"] = brand["company"]
        if not p.get("description_cn"):
            p["description_cn"] = build_cn_fallback(p)

    for brand in brands:
        if not brand.get("description_cn"):
            brand["description_cn"] = build_brand_cn_fallback(brand)

    # 1) products.json
    write_json(data_dir / "products.json", ordered)

    # 2) brands.json（原始结构）
    brands_raw = []
    for brand in brands:
        item = {
            "id": brand["id"],
            "name": brand["name"],
            "product_count": brand["product_count"],
            "url": brand["url"],
            "logo": brand["logo"],
            "description_en": brand.get("description_en", ""),
            "description_cn": brand.get("description_cn", ""),
        }
        if brand.get("company"):
            item["company"] = brand["company"]
        brands_raw.append(item)
    write_json(data_dir / "brands.json", brands_raw)

    # 3) brand-catalog.ts
    catalog_items = []
    pinyin_by_name = {}
    for brand in brands:
        pinyin = ensure_pinyin(brand["name"], brand["id"], pinyin_map, used)
        pinyin_by_name[brand["name"]] = pinyin
        item = {
            "id": brand["id"],
            "name": brand["name"],
            "pinyin": pinyin,
            "logo": brand.get("logo", ""),
            "count": brand["product_count"],
            "region": brand.get("region", "mainland"),
            "url": brand["url"],
        }
        if brand.get("description_en"):
            item["descriptionEn"] = brand["description_en"]
        if brand.get("description_cn"):
            item["descriptionCn"] = brand["description_cn"]
        if brand.get("company"):
            item["company"] = brand["company"]
        catalog_items.append(item)

    catalog_src = (
        "export interface BrandItem {\n"
        "  id: number;\n"
        "  name: string;\n"
        "  pinyin: string;\n"
        "  logo: string;\n"
        "  count: number;\n"
        "  region: string;\n"
        "  url?: string;\n"
        "  descriptionEn?: string;\n"
        "  descriptionCn?: string;\n"
        "  company?: string;\n"
        "}\n\n"
        "export const brands: BrandItem[] = "
        + json.dumps(catalog_items, ensure_ascii=False, indent=2)
        + " as BrandItem[];\n\n"
        "export const totalBrands = brands.length;\n\n"
        "const brandByPinyin = new Map(brands.map((brand) => [brand.pinyin, brand] as const));\n"
        "const brandById = new Map(brands.map((brand) => [brand.id, brand] as const));\n\n"
        "export function getBrandByPinyin(pinyin: string): BrandItem | undefined {\n"
        "  return brandByPinyin.get(pinyin);\n"
        "}\n\n"
        "export function getBrandById(id: number): BrandItem | undefined {\n"
        "  return brandById.get(id);\n"
        "}\n"
    )
    (data_dir / "brand-catalog.ts").write_text(catalog_src, encoding="utf-8")

    # 4) home-products.json / gallery-products.json
    home_products = []
    gallery_products = []
    for p in ordered:
        short_name = compact_product_for_catalog(p)
        brand_pinyin = pinyin_by_name.get(p["brand"], f"brand-{p.get('brand_id') or 0}")
        region_key = PRODUCT_REGION_KEYS.get(p.get("region", ""), "mainland")
        home_item = {
            "id": p["sku_id"],
            "brand": p["brand"],
            "name": short_name,
            "nameEn": p.get("name_en", ""),
            "image": p.get("image", ""),
            "brandPinyin": brand_pinyin,
            "region": region_key,
        }
        if p.get("price") is not None:
            home_item["price"] = p["price"]
            home_item["packPrice"] = p["price"]
        home_products.append(home_item)
        gallery_products.append(
            {
                "id": p["sku_id"],
                "brand": p["brand"],
                "name": short_name,
                "nameEn": p.get("name_en", ""),
                "image": p.get("image", ""),
            }
        )
    write_json(data_dir / "home-products.json", home_products)
    write_json(data_dir / "gallery-products.json", gallery_products)

    # 5) manufacturers.json（按品牌所属公司聚合）
    mfr_map = {}
    mfr_order = []
    for brand in brands:
        company = brand.get("company") or ""
        if not company:
            continue
        if company not in mfr_map:
            mfr_map[company] = {"name": company, "brands": [], "productIds": []}
            mfr_order.append(company)
        mfr_map[company]["brands"].append(brand["name"])
        for sid in brand.get("product_ids", []):
            if sid in products:
                mfr_map[company]["productIds"].append(sid)
    manufacturers = [mfr_map[name] for name in mfr_order]
    manufacturers.sort(key=lambda x: len(x["productIds"]), reverse=True)
    write_json(data_dir / "manufacturers.json", manufacturers)

    save_pinyin_map(pinyin_map)
    return {
        "products": len(ordered),
        "brands": len(brands),
        "manufacturers": len(manufacturers),
        "home_products": len(home_products),
        "cn_desc_products": sum(1 for p in ordered if p.get("description_cn")),
        "cn_desc_brands": sum(1 for b in brands if b.get("description_cn")),
    }


def crawl(mode="full", workers=6, limit=None, out_dir=None, data_dir=None):
    data_dir = Path(data_dir or out_dir or DEFAULT_DATA_DIR)
    source_dir = DEFAULT_DATA_DIR
    crawled_at = datetime.now(CST).isoformat(timespec="seconds")

    # 读取已有数据（增量模式与失败兜底用）
    existing_products = {}
    existing_brands = {}
    if (source_dir / "products.json").exists():
        for item in json.loads((source_dir / "products.json").read_text(encoding="utf-8")):
            existing_products[item["sku_id"]] = item
    if (source_dir / "brands.json").exists():
        for item in json.loads((source_dir / "brands.json").read_text(encoding="utf-8")):
            existing_brands[item["id"]] = item

    print(f"[1/5] 读取 sitemap ...", flush=True)
    sitemap = fetch(SITEMAP_URL)
    if not sitemap:
        raise SystemExit("无法读取 sitemap")
    live_skus = sorted({int(x) for x in re.findall(r"<loc>[^<]*/sku/(\d+)</loc>", sitemap)})
    live_brand_ids = sorted({int(x) for x in re.findall(r"<loc>[^<]*/brand/(\d+)</loc>", sitemap)})
    print(f"      sitemap: {len(live_skus)} 个 SKU, {len(live_brand_ids)} 个品牌", flush=True)

    print(f"[2/5] 抓取品牌列表与品牌页（{len(live_brand_ids)} 个）...", flush=True)
    brands_html = fetch(BRANDS_URL) or ""
    brand_order = []
    seen = set()
    for href in re.findall(r'href="(/brand/(\d+))"', brands_html):
        bid = int(href[1])
        if bid in live_brand_ids and bid not in seen:
            seen.add(bid)
            brand_order.append(bid)
    for bid in live_brand_ids:
        if bid not in seen:
            seen.add(bid)
            brand_order.append(bid)
    if limit:
        brand_order = brand_order[: max(3, min(len(brand_order), limit))]

    brand_results = {}

    def crawl_brand(bid):
        try:
            html = fetch(f"{BASE_URL}/brand/{bid}")
            if not html:
                return bid, None, "404"
            return bid, parse_brand(html, bid, crawled_at), None
        except Exception as exc:  # noqa: BLE001
            return bid, None, str(exc)

    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(crawl_brand, bid) for bid in brand_order]
        for i, fut in enumerate(concurrent.futures.as_completed(futures), 1):
            bid, data, err = fut.result()
            if data:
                brand_results[bid] = data
            else:
                print(f"      ! 品牌 {bid} 抓取失败: {err}", flush=True)
            if i % 25 == 0 or i == len(futures):
                print(f"      品牌进度 {i}/{len(futures)}", flush=True)

    brands = []
    for bid in brand_order:
        data = brand_results.get(bid)
        if data and data.get("name"):
            brands.append(data)
        elif bid in existing_brands:
            old = existing_brands[bid]
            brands.append(
                {
                    "id": bid,
                    "name": old.get("name", ""),
                    "name_en": "",
                    "product_count": old.get("product_count", 0),
                    "url": old.get("url", f"{BASE_URL}/brand/{bid}"),
                    "logo": old.get("logo", ""),
                    "description_en": old.get("description_en", ""),
                    "description_cn": old.get("description_cn", ""),
                    "company": old.get("company", ""),
                    "region": "mainland",
                    "product_ids": [],
                }
            )
    print(f"      品牌解析成功 {len(brand_results)}/{len(brand_order)}", flush=True)

    # 产品抓取清单
    brand_of_sku = {}
    for brand in brands:
        for sid in brand.get("product_ids", []):
            brand_of_sku[sid] = brand["id"]
    if mode == "incremental":
        todo_skus = [sid for sid in live_skus if sid not in existing_products]
    else:
        todo_skus = list(live_skus)
    if limit:
        todo_skus = todo_skus[:limit]
    print(f"[3/5] 抓取产品详情（模式 {mode}，待抓 {len(todo_skus)} / 在线 {len(live_skus)}）...", flush=True)

    product_results = {}
    failures = []

    def crawl_product(sid):
        try:
            html = fetch(f"{BASE_URL}/sku/{sid}")
            if not html:
                return sid, None, "404"
            return sid, parse_product(html, sid, brand_id=brand_of_sku.get(sid), crawled_at=crawled_at), None
        except Exception as exc:  # noqa: BLE001
            return sid, None, str(exc)

    start = time.time()
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(crawl_product, sid) for sid in todo_skus]
        for i, fut in enumerate(concurrent.futures.as_completed(futures), 1):
            sid, data, err = fut.result()
            if data and data.get("name"):
                product_results[sid] = data
            else:
                failures.append((sid, err))
            if i % 100 == 0 or i == len(futures):
                elapsed = time.time() - start
                rate = i / elapsed if elapsed else 0
                print(f"      产品进度 {i}/{len(futures)}  ({rate:.1f} 个/秒，失败 {len(failures)})", flush=True)

    if failures:
        print(f"      ! 失败 {len(failures)} 个，样例: {failures[:5]}", flush=True)

    # 内容完全一致的产品沿用旧 crawled_at，避免每周仅因时间戳产生无意义提交
    unchanged = 0
    for sid, new_item in product_results.items():
        old = existing_products.get(sid)
        if not old:
            continue
        old_cmp = {k: v for k, v in old.items() if k != "crawled_at"}
        new_cmp = {k: v for k, v in new_item.items() if k != "crawled_at"}
        if old_cmp == new_cmp:
            new_item["crawled_at"] = old.get("crawled_at", new_item.get("crawled_at"))
            unchanged += 1
    if unchanged:
        print(f"      内容未变化、沿用旧 crawled_at 的产品: {unchanged}", flush=True)

    # 合并数据
    products = {}
    if mode == "incremental":
        for sid, item in existing_products.items():
            if sid in set(live_skus):
                products[sid] = item
    else:
        # 全量模式下，抓取失败的旧 SKU 沿用旧记录，避免数据丢失
        for sid, err in failures:
            if sid in existing_products and sid in set(live_skus):
                products[sid] = existing_products[sid]
    products.update(product_results)

    # 品牌 product_ids 只保留线上存在的 SKU；页面抓取失败时用旧数据兜底
    live_set = set(live_skus)
    for brand in brands:
        pids = [sid for sid in brand.get("product_ids", []) if sid in live_set]
        if not pids:
            pids = sorted([sid for sid, p in products.items() if p.get("brand_id") == brand["id"]], reverse=True)
        brand["product_ids"] = pids

    # 补全：没有归属品牌的产品按品牌名匹配
    brand_by_name = {b["name"]: b for b in brands}
    for p in products.values():
        if p.get("brand_id") is None and p.get("brand") in brand_by_name:
            p["brand_id"] = brand_by_name[p["brand"]]["id"]

    print(f"[4/5] 生成数据文件 -> {data_dir}", flush=True)
    pinyin_map = load_pinyin_map()
    stats = generate_outputs(products, brands, data_dir, pinyin_map, mode=mode)
    print(f"[5/5] 完成: {json.dumps(stats, ensure_ascii=False)}", flush=True)
    if limit:
        print("      (测试模式：已限制抓取数量，不要提交测试产物)", flush=True)
    return stats


def main():
    parser = argparse.ArgumentParser(description="ciggies.app 数据同步爬虫")
    parser.add_argument("--mode", choices=["full", "incremental"], default="full", help="full=全量刷新，incremental=仅抓新增 SKU")
    parser.add_argument("--workers", type=int, default=6, help="并发线程数（默认 6）")
    parser.add_argument("--limit", type=int, default=None, help="仅抓取 N 个产品（测试用，会同时限制品牌数）")
    parser.add_argument("--out-dir", default=None, help="输出目录（默认写入 src/data）")
    args = parser.parse_args()
    crawl(mode=args.mode, workers=args.workers, limit=args.limit, out_dir=args.out_dir)


if __name__ == "__main__":
    main()
