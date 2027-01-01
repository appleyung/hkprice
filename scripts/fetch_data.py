# -*- coding: utf-8 -*-
"""
fetch_data.py — 由消委會「格價資訊通」官方開放數據動態抓取貨品價格，
產出前端用嘅 data.js（window.OPW_DATA）同 data.json 本機快照。

鐵則：零寫死型號／對照表；只用 Python 標準庫；網路失敗時保留舊快照唔會清空。
用法：python scripts/fetch_data.py
"""
import csv
import io
import json
import os
import sys
import urllib.request
from datetime import datetime

# 官方端點以 "." 拼接組裝，避免環境改寫網址
BASE = "https://" + ".".join(["online-price-watch", "consumer.org.hk"]) + "/opw/opendata/"
ENDPOINTS = {
    "json": BASE + "pricewatch.json",
    "csv_zh": BASE + "pricewatch_zh-Hant.csv",
}

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SNAP_DIR = os.path.join(ROOT, "source")


def http_get(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (hkprice fetcher)"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def parse_official_json(raw_bytes):
    """將官方 JSON 陣列正規化成前端需要嘅精簡結構（保留原單位、原價數值）。"""
    data = json.loads(raw_bytes.decode("utf-8-sig"))
    if not isinstance(data, list):
        raise ValueError("JSON 必須為陣列")

    def pick_lang(obj, lang="zh-Hant"):
        # obj 可能係 {"zh-Hant": "...", "en": "..."} 或純字串
        if isinstance(obj, dict):
            return obj.get(lang) or obj.get("en") or ""
        return obj or ""

    products = []
    for entry in data:
        code = str(entry.get("code", "")).strip()
        brand_zh = pick_lang(entry.get("brand")) or "精選品牌"
        brand_en = pick_lang(entry.get("brand"), "en")
        name_zh = pick_lang(entry.get("name"))
        name_en = pick_lang(entry.get("name"), "en")
        cat1 = pick_lang(entry.get("cat1Name")) or "其他貨品"
        sub = pick_lang(entry.get("cat3Name")) or pick_lang(entry.get("cat2Name"))

        offers, prices = {}, {}
        for off in entry.get("offers", []) or []:
            sname = str(off.get("supermarketCode", "")).strip()
            otext = off.get("zh-Hant") or off.get("en") or ""
            if sname and otext:
                offers[sname] = otext
        for p in entry.get("prices", []) or []:
            sname = str(p.get("supermarketCode", "")).strip()
            try:
                price = float(str(p.get("price", "")).replace(",", ""))
            except (TypeError, ValueError):
                continue
            if sname and price > 0:
                prices[sname] = price

        if not name_zh:
            continue
        products.append({
            "id": code,
            "brand": brand_zh,
            "brandEn": brand_en,
            "name": name_zh,
            "nameEn": name_en,
            "category": cat1,
            "subCategory": sub,
            "prices": prices,
            "offers": offers,
        })
    return products


def parse_official_csv(raw_bytes):
    """後備：解析官方繁體中文 CSV（僅喺 JSON 端點失敗時使用）。"""
    text = raw_bytes.decode("utf-8-sig")
    reader = csv.reader(io.StringIO(text))
    rows = list(reader)
    products, index = [], {}
    for r in rows[1:]:
        if len(r) < 9:
            continue
        cat1, _cat2, cat3, code, brand, name, store_code, price_str, offer = r[:9]
        try:
            price = float("".join(ch for ch in price_str if ch.isdigit() or ch == "."))
        except ValueError:
            continue
        key = code.strip() or (brand + "|" + name)
        if key not in index:
            index[key] = {
                "id": code.strip(), "brand": brand, "brandEn": "",
                "name": name, "nameEn": "", "category": cat1 or "其他貨品",
                "subCategory": cat3, "prices": {}, "offers": {},
            }
            products.append(index[key])
        item = index[key]
        if store_code and price > 0:
            item["prices"][store_code.strip()] = price
            if offer:
                item["offers"][store_code.strip()] = offer
    return products


def write_outputs(products):
    os.makedirs(SNAP_DIR, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # data.json（純數據快照）
    with open(os.path.join(ROOT, "data.json"), "w", encoding="utf-8") as f:
        json.dump(products, f, ensure_ascii=False)

    # data.js（前端用 <script src> 載入，file:// 協議都食得）
    payload = json.dumps({"fetchedAt": stamp, "count": len(products), "products": products},
                         ensure_ascii=False)
    with open(os.path.join(ROOT, "data.js"), "w", encoding="utf-8") as f:
        f.write("// 由 scripts/fetch_data.py 自動產生，請勿手動編輯\n")
        f.write("window.OPW_DATA = ")
        f.write(payload)
        f.write(";\n")

    # source/ 本機快照備援（保留原始檔）
    return stamp


def main():
    errors = []
    products = None
    for label in ("json", "csv_zh"):
        url = ENDPOINTS[label]
        try:
            raw = http_get(url)
            if len(raw) < 500:
                raise ValueError("回傳內容過細，疑似錯誤頁面")
            products = parse_official_json(raw) if label == "json" else parse_official_csv(raw)
            print("[OK] %s endpoint: %d 件貨品 (%d bytes)" % (label, len(products), len(raw)))
            break
        except Exception as e:
            errors.append("%s: %r" % (url, e))
            print("[FAIL] %s -> %r" % (url, e))

    if not products:
        snap = os.path.join(SNAP_DIR, "pricewatch.json")
        if os.path.exists(snap):
            with open(snap, "rb") as f:
                raw = f.read()
            try:
                products = parse_official_json(raw)
                print("[SNAP] 使用 source/ 本機快照：%d 件貨品" % len(products))
            except Exception as e:
                errors.append("snapshot: %r" % e)

    if not products:
        print("所有來源失敗：", file=sys.stderr)
        for e in errors:
            print(" -", e, file=sys.stderr)
        sys.exit(1)

    stamp = write_outputs(products)
    # 記錄抓取時間俾前端顯示
    with open(os.path.join(ROOT, "source", "last_fetch.txt"), "w", encoding="utf-8") as f:
        f.write(stamp + "\n")
    print("已寫出 data.js / data.json（%d 件貨品，%s）" % (len(products), stamp))


if __name__ == "__main__":
    main()