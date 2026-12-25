#!/usr/bin/env python3
"""Check Costco Taiwan product availability and update the public status history."""

from __future__ import annotations

import json
import os
import smtplib
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from pathlib import Path


PRODUCT_CODE = "1935078"
PRODUCT_NAME = "酒瓶造型貓抓柱"
PRODUCT_URL = "https://www.costco.com.tw/p/1935078"
API_ROOT = "https://www.costco.com.tw/rest/v2/taiwan"
TAIPEI = timezone(timedelta(hours=8), name="Taipei")
ROOT = Path(__file__).resolve().parent.parent
PUBLIC_DATA = ROOT / "site" / "data"
PRIVATE_STATE = ROOT / "data" / "monitor-state.json"
HISTORY_LIMIT = 365


class MonitorError(Exception):
    """Raised when Costco returns a response that cannot be trusted."""


def fetch_json(url: str) -> dict:
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/json",
            "Accept-Language": "zh-TW,zh;q=0.9",
            "Referer": PRODUCT_URL,
            "User-Agent": "CostcoProductMonitor/1.0 (+GitHub Actions)",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            if response.status != 200:
                raise MonitorError(f"Costco API returned HTTP {response.status}")
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        if error.code == 404:
            raise
        raise MonitorError(f"Costco API returned HTTP {error.code}") from error
    except (urllib.error.URLError, TimeoutError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise MonitorError(f"Costco API request failed ({type(error).__name__})") from error
    if not isinstance(payload, dict):
        raise MonitorError("Costco API response was not a JSON object")
    return payload


def find_product() -> dict:
    product_url = (
        f"{API_ROOT}/products/{PRODUCT_CODE}"
        "?fields=FULL&lang=zh_TW&curr=TWD"
    )
    try:
        product = fetch_json(product_url)
        if product.get("code") != PRODUCT_CODE:
            raise MonitorError("Costco returned a different product code")
        return product
    except urllib.error.HTTPError as error:
        if error.code != 404:
            raise

    query = urllib.parse.urlencode(
        {
            "query": "酒瓶:relevance",
            "fields": "FULL",
            "pageSize": "100",
            "currentPage": "0",
            "lang": "zh_TW",
            "curr": "TWD",
        }
    )
    results = fetch_json(f"{API_ROOT}/products/search?{query}")
    products = results.get("products")
    if not isinstance(products, list):
        raise MonitorError("Costco search response did not contain a product list")
    for product in products:
        if not isinstance(product, dict):
            continue
        if product.get("code") == PRODUCT_CODE or PRODUCT_NAME in str(product.get("name", "")):
            return product
    raise MonitorError("Target product was not found in Costco's current catalog")


def evaluate_product(product: dict) -> tuple[str, str]:
    stock = product.get("stock")
    if not isinstance(stock, dict):
        return "unknown", "Costco did not provide stock information"

    stock_status = stock.get("stockLevelStatus")
    purchasable = product.get("purchasable")
    if stock_status in {"inStock", "lowStock"} and purchasable is not False:
        return "available", "Costco reports the product is in stock"
    if stock_status == "outOfStock" or purchasable is False:
        return "unavailable", "Costco reports the product is not currently purchasable"
    return "unknown", f"Unrecognized Costco stock status: {stock_status or 'missing'}"


def should_send_notification(status: str, state: dict) -> bool:
    if status == "unavailable":
        state["notified_available"] = False
    return status == "available" and not state.get("notified_available", False)


def read_json(path: Path, default: dict) -> dict:
    try:
        with path.open(encoding="utf-8") as source:
            value = json.load(source)
    except FileNotFoundError:
        return default
    if not isinstance(value, dict):
        raise MonitorError(f"{path.name} must contain a JSON object")
    return value


def write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def send_notification(record: dict) -> None:
    host = os.environ.get("SMTP_HOST")
    username = os.environ.get("SMTP_USERNAME")
    password = os.environ.get("SMTP_PASSWORD")
    recipient = os.environ.get("NOTIFY_EMAIL")
    if not all((host, username, password, recipient)):
        raise MonitorError("Email secrets are not fully configured")

    port = int(os.environ.get("SMTP_PORT") or "587")
    message = EmailMessage()
    message["Subject"] = f"Costco 商品有貨通知：{PRODUCT_NAME}"
    message["From"] = username
    message["To"] = recipient
    message.set_content(
        f"Costco Taiwan 商品「{PRODUCT_NAME}」（商品編號 {PRODUCT_CODE}）目前顯示有貨。\n"
        f"檢查時間：{record['checked_at_taipei']}\n"
        f"商品頁：{PRODUCT_URL}\n"
    )

    if port == 465:
        with smtplib.SMTP_SSL(host, port, timeout=30) as smtp:
            smtp.login(username, password)
            smtp.send_message(message)
    else:
        with smtplib.SMTP(host, port, timeout=30) as smtp:
            smtp.starttls()
            smtp.login(username, password)
            smtp.send_message(message)


def check() -> dict:
    now = datetime.now(timezone.utc)
    record = {
        "checked_at_utc": now.isoformat(timespec="seconds").replace("+00:00", "Z"),
        "checked_at_taipei": now.astimezone(TAIPEI).isoformat(timespec="seconds"),
        "product_code": PRODUCT_CODE,
        "product_name": PRODUCT_NAME,
        "product_url": PRODUCT_URL,
        "status": "unknown",
        "message": "",
        "price": None,
        "notification": "not_sent",
    }

    try:
        product = find_product()
        if product.get("code") != PRODUCT_CODE and PRODUCT_NAME not in str(product.get("name", "")):
            raise MonitorError("Costco returned a product that did not match the target")
        status, message = evaluate_product(product)
        record["status"] = status
        record["message"] = message
        price = product.get("price")
        if isinstance(price, dict):
            record["price"] = price.get("formattedValue")
    except (MonitorError, urllib.error.HTTPError) as error:
        record["message"] = str(error) if isinstance(error, MonitorError) else f"Costco returned HTTP {error.code}"

    state = read_json(PRIVATE_STATE, {"notified_available": False})
    if should_send_notification(record["status"], state):
        if all(os.environ.get(key) for key in ("SMTP_HOST", "SMTP_USERNAME", "SMTP_PASSWORD", "NOTIFY_EMAIL")):
            try:
                send_notification(record)
                state["notified_available"] = True
                record["notification"] = "sent"
            except (OSError, smtplib.SMTPException, ValueError) as error:
                record["notification"] = "failed"
                print(f"::warning::Email notification failed ({type(error).__name__})", file=sys.stderr)
        else:
            record["notification"] = "not_configured"

    history = read_json(PUBLIC_DATA / "history.json", {"checks": []})
    checks = history.get("checks")
    if not isinstance(checks, list):
        raise MonitorError("history.json must contain a checks array")
    checks.append(record)
    write_json(PUBLIC_DATA / "history.json", {"checks": checks[-HISTORY_LIMIT:]})
    write_json(PUBLIC_DATA / "status.json", record)
    write_json(PRIVATE_STATE, state)
    return record


if __name__ == "__main__":
    latest = check()
    print(json.dumps(latest, ensure_ascii=True))
