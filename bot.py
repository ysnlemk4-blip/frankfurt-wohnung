import logging
import requests
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
ApplicationBuilder, CommandHandler,
CallbackQueryHandler, MessageHandler,
filters, ContextTypes
)

TELEGTELEGRAM_TOKEN = "8637146979:AAHJJifuCJaxrQSTWCybRTGj8ZsHUI4Rgrk"
APIFY_TOKEN = "apify_api_a3naowcuiNl2xJV8dGwSTq6kghfLtp0wGd34"

MAX_PRICE = 550
CITY      = “Frankfurt am Main”
RADIUS_KM = 18

logging.basicConfig(format=”%(asctime)s - %(levelname)s - %(message)s”, level=logging.INFO)

SEARCH_URLS = {
“immoscout”: (
“https://www.immobilienscout24.de/Suche/de/hessen/frankfurt-am-main/”
“wohnung-mieten?price=-550.00&radius=18&enteredFrom=one_step_search”
),
“wg_gesucht”: (
“https://www.wg-gesucht.de/wg-zimmer-und-1-zimmer-wohnungen-in-Frankfurt-am-Main.41.0+1.1.0.0.550.html”
),
“kleinanzeigen”: (
“https://www.kleinanzeigen.de/s-wohnungen-mieten/frankfurt-am-main/preis::550/k0c203l6458”
),
}

APIFY_ACTORS = {
“immoscout”:     “rigelbytes~immobilienscout24”,
“wg_gesucht”:    “ecomscrape~wg-gesucht-property-search-scraper”,
“kleinanzeigen”: “crawlerbros~kleinanzeigen-scraper”,
}

SOURCE_NAMES = {
“immoscout”:     “🏢 ImmoScout24”,
“wg_gesucht”:    “🏠 WG-Gesucht”,
“kleinanzeigen”: “📋 Kleinanzeigen”,
}

def fetch_from_apify(source: str) -> list:
actor_id = APIFY_ACTORS[source]
url = (
f”https://api.apify.com/v2/acts/{actor_id}”
f”/run-sync-get-dataset-items?token={APIFY_TOKEN}&timeout=90”
)
payload = {“startUrls”: [{“url”: SEARCH_URLS[source]}], “maxItems”: 8}
if source == “kleinanzeigen”:
payload[“proxyConfiguration”] = {
“useApifyProxy”: True,
“apifyProxyGroups”: [“RESIDENTIAL”],
“apifyProxyCountry”: “DE”
}
try:
resp = requests.post(url, json=payload, timeout=120)
resp.raise_for_status()
data = resp.json()
return data if isinstance(data, list) else []
except Exception as e:
logging.error(f”خطأ في {source}: {e}”)
return []

def format_result(item: dict, source: str):
title     = item.get(“title”) or item.get(“name”) or item.get(“heading”) or “—”
price_raw = item.get(“price”) or item.get(“baseRent”) or item.get(“totalRent”) or “”
size      = item.get(“livingSpace”) or item.get(“area”) or item.get(“size”) or “—”
rooms     = item.get(“numberOfRooms”) or item.get(“rooms”) or “—”
address   = item.get(“address”) or item.get(“location”) or item.get(“district”) or “Frankfurt”
listing_id = item.get(“id”) or item.get(“scoutId”) or item.get(“itemId”) or “”
link = (
item.get(“url”) or item.get(“link”) or item.get(“itemUrl”) or
(f”https://www.immobilienscout24.de/expose/{listing_id}”
if source == “immoscout” and listing_id else None)
)
try:
price_num = float(
str(price_raw).replace(“€”,””).replace(”.”,””)
.replace(”,”,”.”).replace(“VB”,””).strip()
)
if price_num > MAX_PRICE:
return None
price_str = f”{price_num:.0f} €”
except Exception:
price_str = str(price_raw) if price_raw else “غير محدد”

```
lines = [
    f"{SOURCE_NAMES[source]}",
    f"📌 *{title}*",
    f"💶 الإيجار: {price_str}",
    f"📐 المساحة: {size} m²" if size != "—" else "📐 المساحة: —",
    f"🚪 الغرف: {rooms}",
    f"📍 {address}",
]
if link:
    lines.append(f"🔗 [عرض الإعلان]({link})")
return "\n".join(lines)
```

def main_keyboard():
return InlineKeyboardMarkup([
[
InlineKeyboardButton(“🏢 ImmoScout24”,   callback_data=“immoscout”),
InlineKeyboardButton(“🏠 WG-Gesucht”,    callback_data=“wg_gesucht”),
],
[
InlineKeyboardButton(“📋 Kleinanzeigen”, callback_data=“kleinanzeigen”),
InlineKeyboardButton(“🔍 البحث في الكل”, callback_data=“all”),
],
])

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
text = (
“👋 *مرحباً! أنا بوت البحث عن شقق في فرانكفورت* 🇩🇪\n\n”
f”📍 المدينة: {CITY}\n”
f”🗺 النطاق: {RADIUS_KM} كم\n”
f”💶 أقصى سعر: {MAX_PRICE} €\n\n”
“اختر الموقع الذي تريد البحث فيه:”
)
await update.message.reply_text(text, parse_mode=“Markdown”, reply_markup=main_keyboard())

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
await update.message.reply_text(“اختر الموقع:”, reply_markup=main_keyboard())

async def handle_search(update: Update, context: ContextTypes.DEFAULT_TYPE):
query  = update.callback_query
choice = query.data
await query.answer()

```
sources = ["immoscout", "wg_gesucht", "kleinanzeigen"] if choice == "all" else [choice]
msg = "⏳ جاري البحث في الثلاثة مواقع..." if choice == "all" else f"⏳ جاري البحث في {SOURCE_NAMES[choice]}..."
await query.edit_message_text(msg)

total = 0
for source in sources:
    listings = fetch_from_apify(source)
    if not listings:
        await query.message.reply_text(f"⚠️ {SOURCE_NAMES[source]}: لم أتمكن من جلب النتائج.")
        continue
    results = [format_result(i, source) for i in listings]
    results = [r for r in results if r]
    if not results:
        await query.message.reply_text(f"😔 {SOURCE_NAMES[source]}: لا توجد نتائج ضمن {MAX_PRICE}€.")
        continue
    total += len(results)
    await query.message.reply_text(f"✅ *{SOURCE_NAMES[source]}* — {len(results)} نتيجة:", parse_mode="Markdown")
    for r in results:
        await query.message.reply_text(r, parse_mode="Markdown", disable_web_page_preview=True)

await query.message.reply_text(
    f"🎯 إجمالي النتائج: *{total}* إعلان",
    parse_mode="Markdown",
    reply_markup=main_keyboard()
)
```

def main():
print(“✅ البوت يعمل…”)
app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
app.add_handler(CommandHandler(“start”, start))
app.add_handler(CallbackQueryHandler(handle_search, pattern=”^(immoscout|wg_gesucht|kleinanzeigen|all)$”))
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
app.run_polling()

if **name** == “**main**”:
main()
