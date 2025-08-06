from keep_alive import keep_alive
keep_alive()

import MetaTrader5 as mt5
import pandas as pd
import numpy as np
import pytz
from datetime import datetime, timedelta
import time
from telegram import Bot, Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes
import asyncio
import nest_asyncio
import os

nest_asyncio.apply()

# إعدادات تيليغرام
TELEGRAM_TOKEN = os.getenv("BOT_TOKEN")
TELEGRAM_CHAT_ID = "-1002249020164"

# التوقيت المحلي
timezone = pytz.timezone("Africa/Algiers")

app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
bot = Bot(token=TELEGRAM_TOKEN)

async def start1_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    strong_message = (
        "🔥 بوت CRT للتداول يعمل الآن وبقوة! 🔥\n\n"
        "📈 نحن نراقب الشموع بدقة عالية.\n"
        "🚀 استعد لأفضل إشارات البيع والشراء الذهبية.\n"
        "💪 معنا، تداولك سيكون متفوقًا ومبنيًا على استراتيجيات دقيقة.\n"
        "تابعنا دائمًا ولا تفوت أي إشارة!"
    )
    await update.message.reply_text(strong_message)

def get_4H_candle():
    candles = mt5.copy_rates_from_pos("XAUUSD", mt5.TIMEFRAME_H4, 1, 2)
    if candles is None or len(candles) == 0:
        return pd.DataFrame()
    df = pd.DataFrame(candles)
    if 'time' not in df.columns:
        return pd.DataFrame()
    df['time'] = pd.to_datetime(df['time'], unit='s')
    df = df.set_index('time')
    return df

def is_CRT_candle(df):
    crt = df.iloc[-1]
    prev = df.iloc[-2]

    wick_pull = crt['high'] >= prev['high'] or crt['low'] <= prev['low']
    close_inside = prev['low'] < crt['close'] < prev['high']

    crt_time = crt.name.tz_localize('UTC').astimezone(timezone).time()
    valid_times = [datetime.strptime(t, "%I%p").time() for t in ["1AM", "5AM", "9AM"]]
    valid_hour = crt_time in valid_times

    return wick_pull and close_inside and valid_hour

def in_zone(crt_price):
    fvg_range = (crt_price - 2, crt_price + 2)
    ob_range = (crt_price - 3, crt_price + 3)
    return fvg_range, ob_range

def confirmation_on_1M():
    candles = mt5.copy_rates_from_pos("XAUUSD", mt5.TIMEFRAME_M1, 0, 10)
    if candles is None or len(candles) == 0:
        return False
    df = pd.DataFrame(candles)
    df['body'] = abs(df['close'] - df['open'])
    avg_body = df['body'][:-1].mean()
    last_candle = df.iloc[-1]
    return last_candle['body'] > avg_body * 1.5

async def send_alert(entry_price, direction):
    now = datetime.now(timezone).strftime("%Y-%m-%d %H:%M:%S")
    msg = (
        f"🚨 إشارة CRT جديدة ({direction}) على XAUUSD\n"
        f"🕐 {now}\n"
        f"📍 نقطة الدخول: {entry_price:.2f}\n"
        f"🎯 TP1: منتصف الشمعة\n"
        f"🎯 TP2: أعلى/أدنى الشمعة\n"
        f"🛑 وقف الخسارة: خارج نطاق الشمعة\n"
        f"⚠️ حساب Investor - قراءة فقط"
    )
    await bot.send_message(chat_id=TELEGRAM_CHAT_ID, text=msg)

last_alert_time = None

async def monitor_candles():
    global last_alert_time
    while True:
        df = get_4H_candle()
        if df.empty:
            print("❌ لم يتم جلب بيانات الشموع")
            await asyncio.sleep(10)
            continue

        crt = df.iloc[-1]
        candle_time = crt.name

        if last_alert_time == candle_time:
            await asyncio.sleep(10)
            continue

        if is_CRT_candle(df):
            price = crt['close']
            direction = "شراء" if crt['close'] > crt['open'] else "بيع"
            fvg_range, ob_range = in_zone(price)

            if (fvg_range[0] <= price <= fvg_range[1]) or (ob_range[0] <= price <= ob_range[1]):
                if confirmation_on_1M():
                    await send_alert(entry_price=price, direction=direction)
                    last_alert_time = candle_time
                else:
                    print("❌ لا توجد تأكيدات على فريم 1M")
            else:
                print("❌ الشمعة ليست داخل منطقة اهتمام")
        else:
            print("❌ لا توجد شمعة CRT صالحة")

        await asyncio.sleep(10)

app.add_handler(CommandHandler("START1", start1_command))

async def main():
    asyncio.create_task(monitor_candles())
    await app.run_polling()

if __name__ == "__main__":
    asyncio.run(main())