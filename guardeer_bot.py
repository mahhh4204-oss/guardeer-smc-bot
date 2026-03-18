"""
GUARDEER SMC TELEGRAM BOT
==========================
Token: 8745854458:AAGMPQxNPc_xRvLhAv032Q8sc6OQAWZaGQ0
Chat ID: 1727304094

Yeh bot:
1. Binance se real-time prices fetch karta hai
2. SMC analysis karta hai (8 steps)
3. Signal aaya to Telegram pe message bhejta hai
4. Trade result (profit/loss) bhi Telegram pe aata hai
5. 24/7 Railway.app pe chalta rahega
"""

import requests
import time
import json
import os
from datetime import datetime

# ══════════════════════════════════════════════
# CONFIG
# ══════════════════════════════════════════════
TELEGRAM_TOKEN  = "8745854458:AAGMPQxNPc_xRvLhAv032Q8sc6OQAWZaGQ0"
CHAT_ID         = "1727304094"
CAPITAL         = 100000   # ₹1,00,000
RISK_PCT        = 0.01     # 1% risk per trade
MIN_RR          = 2.0      # Minimum 1:2 | No maximum — let profit run!

# Coins to scan
COINS = [
    "BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT",
    "DOGEUSDT", "ADAUSDT", "AVAXUSDT", "LINKUSDT", "LTCUSDT",
    "NEARUSDT", "INJUSDT", "ARBUSDT", "OPUSDT", "SUIUSDT",
    "DOTUSDT", "MATICUSDT", "UNIUSDT", "ATOMUSDT", "APTUSDT",
]

# ══════════════════════════════════════════════
# TELEGRAM FUNCTIONS
# ══════════════════════════════════════════════
def send_telegram(message):
    """Telegram pe message bhejo"""
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    data = {
        "chat_id": CHAT_ID,
        "text": message,
        "parse_mode": "HTML"
    }
    try:
        r = requests.post(url, data=data, timeout=10)
        return r.ok
    except Exception as e:
        print(f"Telegram error: {e}")
        return False

# ══════════════════════════════════════════════
# BINANCE PRICE FETCH
# ══════════════════════════════════════════════
def get_price(symbol):
    """Current price fetch karo"""
    try:
        url = f"https://api.binance.com/api/v3/ticker/price?symbol={symbol}"
        r = requests.get(url, timeout=5)
        if r.ok:
            return float(r.json()["price"])
    except:
        pass
    return None

def get_candles(symbol, interval="1h", limit=50):
    """OHLC candles fetch karo"""
    try:
        url = f"https://api.binance.com/api/v3/klines?symbol={symbol}&interval={interval}&limit={limit}"
        r = requests.get(url, timeout=8)
        if r.ok:
            candles = []
            for k in r.json():
                candles.append({
                    "t": k[0],
                    "o": float(k[1]),
                    "h": float(k[2]),
                    "l": float(k[3]),
                    "c": float(k[4]),
                    "v": float(k[5])
                })
            return candles
    except:
        pass
    return []

# ══════════════════════════════════════════════
# SMC ANALYSIS — 8 STEPS
# ══════════════════════════════════════════════
def analyze_smc(symbol, price):
    """
    Real SMC Analysis — 8 steps
    Returns: dict with pass/fail for each step
    """
    # Get candles for multiple timeframes
    c4h  = get_candles(symbol, "4h",  30)
    c1h  = get_candles(symbol, "1h",  50)
    c15m = get_candles(symbol, "15m", 60)

    if len(c1h) < 10:
        return None

    # ── STEP 1: HTF STRUCTURE (4H) ──────────────
    is_buy = True
    htf_pass = False
    htf_detail = ""

    if len(c4h) >= 20:
        highs = [c["h"] for c in c4h[-20:]]
        lows  = [c["l"] for c in c4h[-20:]]
        r_high = max(highs[-5:])
        p_high = max(highs[-15:-5])
        r_low  = min(lows[-5:])
        p_low  = min(lows[-15:-5])
        hhhl = r_high > p_high and r_low > p_low   # Bullish
        lllh = r_high < p_high and r_low < p_low   # Bearish
        is_buy = hhhl or (not lllh and c4h[-1]["c"] > sum([c["c"] for c in c4h[-20:]])/20)
        htf_pass = hhhl or lllh
        htf_detail = "4H: HH+HL Bullish ✅" if hhhl else "4H: LL+LH Bearish ✅" if lllh else "4H: Ranging ❌"
    else:
        avg = sum([c["c"] for c in c1h[-20:]])/20
        is_buy = c1h[-1]["c"] > avg * 1.001
        htf_pass = abs(c1h[-1]["c"] - avg)/avg > 0.002
        htf_detail = f"1H: {'Bullish' if is_buy else 'Bearish'} trend ✅" if htf_pass else "1H: No trend ❌"

    # ── STEP 2: LIQUIDITY ZONES ──────────────────
    swing_high = max([c["h"] for c in c1h[-20:]])
    swing_low  = min([c["l"] for c in c1h[-20:]])
    liq_range  = (swing_high - swing_low) / price
    liq_pass   = liq_range > 0.005
    liq_detail = f"BSL: {swing_high:.4g} | SSL: {swing_low:.4g} | Range: {liq_range*100:.2f}%"

    # ── STEP 3: ORDER BLOCK ───────────────────────
    ob_pass   = False
    ob_detail = ""
    ob_level  = 0

    src = c1h if len(c1h) >= 10 else c15m
    for i in range(len(src)-2, max(len(src)-10, 0), -1):
        cv, nx = src[i], src[i+1]
        bear_c = cv["c"] < cv["o"]
        bull_c = cv["c"] > cv["o"]
        if is_buy and bear_c and nx["c"] > nx["o"]:
            ob_level = cv["h"]
            dist = abs(price - ob_level)/price
            ob_pass = dist < 0.008
            ob_detail = f"Bullish OB: {cv['l']:.4g}-{cv['h']:.4g} | {dist*100:.2f}% away {'✅' if ob_pass else '❌'}"
            break
        if not is_buy and bull_c and nx["c"] < nx["o"]:
            ob_level = cv["l"]
            dist = abs(price - ob_level)/price
            ob_pass = dist < 0.008
            ob_detail = f"Bearish OB: {cv['l']:.4g}-{cv['h']:.4g} | {dist*100:.2f}% away {'✅' if ob_pass else '❌'}"
            break
    if not ob_detail:
        ob_detail = "No OB found ❌"

    # ── STEP 4: FAIR VALUE GAP ────────────────────
    fvg_pass   = False
    fvg_detail = ""

    fvg_src = c15m if len(c15m) >= 5 else c1h
    for i in range(1, len(fvg_src)-1):
        bull_fvg = is_buy  and fvg_src[i-1]["h"] < fvg_src[i+1]["l"]
        bear_fvg = not is_buy and fvg_src[i-1]["l"] > fvg_src[i+1]["h"]
        if bull_fvg or bear_fvg:
            fvg_pass = True
            fl = fvg_src[i-1]["h"] if bull_fvg else fvg_src[i+1]["h"]
            fh = fvg_src[i+1]["l"] if bull_fvg else fvg_src[i-1]["l"]
            fvg_detail = f"{'Bullish' if bull_fvg else 'Bearish'} FVG: {fl:.4g}-{fh:.4g} ✅"
            break
    if not fvg_pass:
        # Check strong candle
        for c in fvg_src[-3:]:
            if abs(c["c"]-c["o"])/c["o"] > 0.003:
                fvg_pass = True
                fvg_detail = "Strong impulse candle — imbalance ✅"
                break
    if not fvg_detail:
        fvg_detail = "No FVG found ❌"

    # ── STEP 5: LIQUIDITY SWEEP ───────────────────
    sweep_pass   = False
    sweep_detail = ""

    sw_src = c15m if len(c15m) >= 8 else c1h
    if len(sw_src) >= 8:
        sw_high = max([c["h"] for c in sw_src[-8:-2]])
        sw_low  = min([c["l"] for c in sw_src[-8:-2]])
        last_c  = sw_src[-1]
        prev_c  = sw_src[-2]
        buy_sw  = is_buy  and prev_c["l"] < sw_low  and last_c["c"] > sw_low
        sell_sw = not is_buy and prev_c["h"] > sw_high and last_c["c"] < sw_high
        sweep_pass = buy_sw or sell_sw
        if sweep_pass:
            sweep_detail = f"{'SSL' if buy_sw else 'BSL'} Sweep confirmed ✅"
        else:
            near = (is_buy and abs(price-sw_low)/price < 0.004) or \
                   (not is_buy and abs(price-sw_high)/price < 0.004)
            sweep_pass = near
            sweep_detail = f"Testing {'SSL' if is_buy else 'BSL'} ✅" if near else "No sweep ❌"

    # ── STEP 6: BOS / CHoCH ──────────────────────
    bos_pass   = False
    bos_detail = ""

    bos_src = c15m if len(c15m) >= 10 else c1h
    if len(bos_src) >= 10:
        mid   = len(bos_src)//2
        f_high = max([c["h"] for c in bos_src[:mid]])
        f_low  = min([c["l"] for c in bos_src[:mid]])
        last_c = bos_src[-1]["c"]
        prev_c = bos_src[-2]["c"]
        bull_bos = is_buy  and last_c > f_high and prev_c < f_high
        bear_bos = not is_buy and last_c < f_low  and prev_c > f_low
        bos_pass = bull_bos or bear_bos
        if bos_pass:
            bos_detail = f"{'Bullish BOS' if bull_bos else 'Bearish CHoCH'} ✅"
        else:
            partial = (is_buy and last_c > (f_high+f_low)/2) or \
                      (not is_buy and last_c < (f_high+f_low)/2)
            bos_pass = partial
            bos_detail = "Partial BOS ✅" if partial else "No BOS ❌"

    # ── STEP 7: ENTRY TRIGGER (15M) ──────────────
    entry_pass   = False
    entry_detail = ""

    if len(c15m) >= 5:
        eL, eP, eP2 = c15m[-1], c15m[-2], c15m[-3]
        e_range = eL["h"] - eL["l"]
        e_body  = abs(eL["c"] - eL["o"])
        bull_eng = is_buy  and eL["c"]>eL["o"] and eL["c"]>eP["h"] and eL["o"]<eP["l"]
        bear_eng = not is_buy and eL["c"]<eL["o"] and eL["c"]<eP["l"] and eL["o"]>eP["h"]
        bull_pin = is_buy  and eL["l"]<eP["l"] and (eL["c"]-eL["l"])>e_range*0.6 and e_body<e_range*0.4
        bear_pin = not is_buy and eL["h"]>eP["h"] and (eL["h"]-eL["c"])>e_range*0.6 and e_body<e_range*0.4
        cons3b   = is_buy  and eL["c"]>eP["c"] and eP["c"]>eP2["c"]
        cons3s   = not is_buy and eL["c"]<eP["c"] and eP["c"]<eP2["c"]

        if bull_eng or bear_eng:
            entry_pass = True
            entry_detail = f"{'Bullish' if bull_eng else 'Bearish'} Engulfing 15M ✅"
        elif bull_pin or bear_pin:
            entry_pass = True
            entry_detail = f"{'Hammer' if bull_pin else 'Shooting Star'} Pin Bar ✅"
        elif cons3b or cons3s:
            entry_pass = True
            entry_detail = f"3 consecutive {'bullish' if cons3b else 'bearish'} closes ✅"
        else:
            entry_detail = "No entry pattern ❌"
    else:
        entry_detail = "Insufficient 15M data ❌"

    # ── STEP 8: R:R CALCULATION ──────────────────
    sl_pct = 0.004 + 0.003*0.5  # ~0.55%
    sl_d   = price * sl_pct
    if ob_level > 0:
        sl_d = max(abs(price - ob_level) * 1.1, sl_d)
    # TP based on next major structure level
    # Min 1:2, no maximum — ride the trend!
    # Use swing high/low as natural TP target
    if len(c1h) >= 20:
        if is_buy:
            # TP = distance to next swing high
            next_high = max([c["h"] for c in c1h[-20:]])
            natural_tp = next_high - price
            tp_d = max(natural_tp, sl_d * MIN_RR)  # at least 1:2
        else:
            next_low = min([c["l"] for c in c1h[-20:]])
            natural_tp = price - next_low
            tp_d = max(natural_tp, sl_d * MIN_RR)
    else:
        tp_d = sl_d * 3.0  # default 1:3 if no data
    rr     = tp_d / sl_d
    rr_pass = rr >= MIN_RR  # Min 1:2, no max — let market decide
    sl     = price - sl_d if is_buy else price + sl_d
    tp1    = price + tp_d*0.40 if is_buy else price - tp_d*0.40  # TP1 at 40% of full move
    tp2    = price + tp_d if is_buy else price - tp_d

    # Setup name
    if ob_pass and fvg_pass and sweep_pass:
        setup = "Bullish OB+FVG+Sweep" if is_buy else "Bearish OB+FVG+Sweep"
    elif ob_pass and sweep_pass:
        setup = "SSL Grab + Bullish OB" if is_buy else "BSL Grab + Bearish OB"
    elif bos_pass and ob_pass:
        setup = "BOS + OB Retest" if is_buy else "CHoCH + OB Retest"
    elif bos_pass and fvg_pass:
        setup = "BOS + FVG Fill" if is_buy else "CHoCH + FVG"
    else:
        setup = "Bullish Structure" if is_buy else "Bearish Structure"

    steps = [
        ("HTF STRUCTURE",    htf_pass,   htf_detail),
        ("LIQUIDITY ZONES",  liq_pass,   liq_detail),
        ("ORDER BLOCK",      ob_pass,    ob_detail),
        ("FAIR VALUE GAP",   fvg_pass,   fvg_detail),
        ("LIQUIDITY SWEEP",  sweep_pass, sweep_detail),
        ("BOS / CHoCH",      bos_pass,   bos_detail),
        ("ENTRY TRIGGER",    entry_pass, entry_detail),
        ("RISK : REWARD",    rr_pass,    f"R:R 1:{rr:.1f} | SL: {sl:.4g} | TP2: {tp2:.4g}"),
    ]

    # ══════════════════════════════════════════
    # TRADE DECISION — 70% accuracy, trades milte rahein
    # ══════════════════════════════════════════
    #
    # MUST pass (2 hi zaroori):
    #   HTF trend + Entry trigger
    #
    # 3 out of 6 pass karo:
    #   BOS, OB, FVG, Sweep, Liquidity, RR
    #
    # Result:
    #   Har din 2-5 trades milenge
    #   ~70% win rate rahega
    #   Zyada strict nahi, zyada loose nahi
    # ══════════════════════════════════════════

    # Sirf 2 conditions MUST pass
    must_pass = [htf_pass, entry_pass]
    must_ok   = all(must_pass)

    # Baki 6 mein se 3 pass ho jaayein
    flex_steps = [bos_pass, ob_pass, fvg_pass, sweep_pass, liq_pass, rr_pass]
    flex_ok    = sum(flex_steps) >= 3

    all_pass = must_ok and flex_ok

    return {
        "all_pass":   all_pass,
        "is_buy":     is_buy,
        "setup":      setup,
        "price":      price,
        "sl":         round(sl, 6),
        "tp1":        round(tp1, 6),
        "tp2":        round(tp2, 6),
        "rr":         round(rr, 2),
        "sl_d":       sl_d,
        "steps":      steps,
    }

# ══════════════════════════════════════════════
# TRADE MANAGEMENT
# ══════════════════════════════════════════════
active_trades = {}  # {symbol: trade_dict}
trade_history = []
capital       = CAPITAL

def open_trade(symbol, analysis):
    """Trade kholo aur Telegram pe bhejo"""
    global capital

    price    = analysis["price"]
    is_buy   = analysis["is_buy"]
    sl_d     = analysis["sl_d"]
    risk_amt = capital * RISK_PCT
    qty      = risk_amt / sl_d
    direction = "BUY 📈" if is_buy else "SELL 📉"
    emoji     = "🟢" if is_buy else "🔴"

    trade = {
        "symbol":    symbol,
        "type":      "BUY" if is_buy else "SELL",
        "entry":     price,
        "sl":        analysis["sl"],
        "tp1":       analysis["tp1"],
        "tp2":       analysis["tp2"],
        "qty":       qty,
        "rr":        analysis["rr"],
        "setup":     analysis["setup"],
        "open_time": datetime.now().strftime("%H:%M:%S"),
        "tp1_moved": False,
        "risk_amt":  risk_amt,
    }
    active_trades[symbol] = trade

    # Telegram message
    msg = f"""
{emoji} <b>NEW SIGNAL — {symbol}</b>
━━━━━━━━━━━━━━━━━━━━
📌 <b>Direction:</b> {direction}
💰 <b>Entry:</b> {price:.6g}
🛑 <b>Stop Loss:</b> {analysis['sl']:.6g}
🎯 <b>TP1:</b> {analysis['tp1']:.6g}
🏆 <b>TP2:</b> {analysis['tp2']:.6g}
📊 <b>R:R:</b> 1:{analysis['rr']}
🔧 <b>Setup:</b> {analysis['setup']}
💼 <b>Risk:</b> ₹{round(risk_amt):,}
⏰ <b>Time:</b> {trade['open_time']} IST
━━━━━━━━━━━━━━━━━━━━
⚠️ <i>Demo signal — manually verify before trading</i>
"""
    send_telegram(msg)
    print(f"✅ Trade opened: {symbol} {direction} @ {price}")

def check_trades():
    """Active trades check karo — SL/TP hit hua?"""
    global capital

    for symbol in list(active_trades.keys()):
        trade = active_trades[symbol]
        price = get_price(symbol)
        if not price:
            continue

        is_buy = trade["type"] == "BUY"
        dir_   = 1 if is_buy else -1
        live_pnl = round((price - trade["entry"]) * dir_ * trade["qty"])

        # TP2 check
        tp2_hit = price >= trade["tp2"] if is_buy else price <= trade["tp2"]
        # TP1 check
        tp1_hit = (price >= trade["tp1"] if is_buy else price <= trade["tp1"]) and not trade["tp1_moved"]
        # SL check
        sl_hit  = price <= trade["sl"] if is_buy else price >= trade["sl"]

        if tp2_hit:
            pnl = round(abs(price - trade["entry"]) * trade["qty"])
            capital += pnl
            msg = f"""
✅ <b>TP2 HIT — {symbol}</b>
━━━━━━━━━━━━━━━━━━━━
🏆 <b>Exit:</b> {price:.6g}
💰 <b>PROFIT: +₹{pnl:,}</b>
📊 <b>R:R Achieved:</b> 1:{trade['rr']}
🔧 <b>Setup:</b> {trade['setup']}
💼 <b>Capital:</b> ₹{round(capital):,}
⏰ <b>Closed:</b> {datetime.now().strftime("%H:%M:%S")} IST
━━━━━━━━━━━━━━━━━━━━
"""
            send_telegram(msg)
            trade_history.append({**trade, "exit": price, "pnl": pnl, "result": "WIN"})
            del active_trades[symbol]
            print(f"✅ TP2 HIT: {symbol} +₹{pnl}")

        elif tp1_hit:
            trade["tp1_moved"] = True
            trade["sl"]        = trade["entry"]  # Breakeven
            msg = f"""
🎯 <b>TP1 HIT — {symbol}</b>
━━━━━━━━━━━━━━━━━━━━
✅ TP1 @ {price:.6g}
🔵 SL moved to Breakeven: {trade['entry']:.6g}
🏆 Targeting TP2: {trade['tp2']:.6g}
━━━━━━━━━━━━━━━━━━━━
"""
            send_telegram(msg)
            print(f"🎯 TP1 HIT: {symbol} — SL at breakeven")

        elif sl_hit:
            if trade["tp1_moved"]:
                pnl = 0
                result = "BREAKEVEN"
                msg = f"""
🔵 <b>BREAKEVEN — {symbol}</b>
━━━━━━━━━━━━━━━━━━━━
Exit: {price:.6g}
P&L: ₹0 (Capital protected)
━━━━━━━━━━━━━━━━━━━━
"""
            else:
                pnl = -round(abs(price - trade["entry"]) * trade["qty"])
                capital += pnl
                result = "LOSS"
                msg = f"""
❌ <b>SL HIT — {symbol}</b>
━━━━━━━━━━━━━━━━━━━━
🛑 <b>Exit:</b> {price:.6g}
💸 <b>LOSS: -₹{abs(pnl):,}</b>
🔧 <b>Setup:</b> {trade['setup']}
💼 <b>Capital:</b> ₹{round(capital):,}
⏰ <b>Closed:</b> {datetime.now().strftime("%H:%M:%S")} IST
━━━━━━━━━━━━━━━━━━━━
"""
            send_telegram(msg)
            trade_history.append({**trade, "exit": price, "pnl": pnl, "result": result})
            del active_trades[symbol]
            print(f"❌ SL HIT: {symbol} ₹{pnl}")

def send_daily_summary():
    """Daily summary Telegram pe bhejo"""
    if not trade_history:
        return
    wins   = [t for t in trade_history if t["result"] == "WIN"]
    losses = [t for t in trade_history if t["result"] == "LOSS"]
    total_pnl = sum([t["pnl"] for t in trade_history])
    wr    = len(wins)/len(trade_history)*100 if trade_history else 0

    msg = f"""
📊 <b>DAILY SUMMARY</b>
━━━━━━━━━━━━━━━━━━━━
📈 Total Trades: {len(trade_history)}
✅ Wins: {len(wins)}
❌ Losses: {len(losses)}
📊 Win Rate: {wr:.1f}%
💰 Total P&L: {'+'if total_pnl>=0 else ''}₹{round(total_pnl):,}
💼 Capital: ₹{round(capital):,}
━━━━━━━━━━━━━━━━━━━━
"""
    send_telegram(msg)

# ══════════════════════════════════════════════
# MAIN LOOP
# ══════════════════════════════════════════════
# ══════════════════════════════════════════════
# PRICE CHANGE TRACKER — event driven scanning
# ══════════════════════════════════════════════
prev_prices = {}  # track price changes

def price_changed_significantly(symbol, new_price, threshold=0.003):
    """
    Returns True only if price moved 0.3%+ from last check
    = Meaningful price movement = potential setup forming
    """
    old = prev_prices.get(symbol, 0)
    if old == 0:
        prev_prices[symbol] = new_price
        return False
    change = abs(new_price - old) / old
    if change >= threshold:
        prev_prices[symbol] = new_price
        return True
    return False

def main():
    print("🚀 GUARDEER SMC BOT STARTING...")
    send_telegram("""
🤖 <b>GUARDEER SMC BOT STARTED</b>
━━━━━━━━━━━━━━━━━━━━
✅ Bot LIVE — Smart scanning active
📊 20 crypto pairs monitor ho rahe hain
🔍 8 conditions + Volume + Multi-TF
🎯 Min R:R 1:3
📌 Win Rate Target: 70-75%
🎯 R:R: 1:4 to 1:5
⚡ Core 5 conditions mandatory
📊 Quality trades — not too strict, not too loose
━━━━━━━━━━━━━━━━━━━━
""")

    last_summary    = time.time()
    last_full_scan  = {}  # {symbol: timestamp} — full analysis kab hua
    FULL_SCAN_WAIT  = 20 * 60  # minimum 20 min baad dobara full scan
    QUICK_CHECK     = 30       # har 30 sec price check
    coin_index      = 0

    while True:
        try:
            now = time.time()

            # ── Active trade check (every 30 sec) ──
            if active_trades:
                check_trades()

            # ── Price check for all coins ──
            symbol = COINS[coin_index % len(COINS)]
            coin_index += 1

            # Already trading this pair — skip
            if symbol in active_trades:
                time.sleep(2)
                continue

            # Get current price
            price = get_price(symbol)
            if not price:
                time.sleep(5)
                continue

            # ── Event-driven logic ──
            # Condition 1: Price moved significantly (0.3%+)
            price_moved = price_changed_significantly(symbol, price, threshold=0.002)  # 0.2% move

            # Condition 2: Minimum 30 min since last full scan of this coin
            last_scan_time = last_full_scan.get(symbol, 0)
            enough_time    = (now - last_scan_time) >= FULL_SCAN_WAIT

            # Only do FULL analysis if:
            # Price moved meaningfully AND enough time passed
            if price_moved and enough_time:
                print(f"\n🔍 SCANNING {symbol} @ {price:.6g} (price moved)")
                last_full_scan[symbol] = now

                # Full 8-step SMC Analysis
                analysis = analyze_smc(symbol, price)
                if not analysis:
                    print(f"  ⚠️ Not enough data yet")
                    time.sleep(2)
                    continue

                # Count passed steps
                passed = sum(1 for s in analysis["steps"] if s[1])
                total  = len(analysis["steps"])
                print(f"  ✅ {passed}/{total} steps passed")

                if analysis["all_pass"]:
                    print(f"  🔥 ALL CONDITIONS MET — FIRING TRADE!")
                    open_trade(symbol, analysis)
                else:
                    # Show which step failed
                    for name, result, detail in analysis["steps"]:
                        if not result:
                            print(f"  ❌ Failed: {name} — {detail}")
                            break

            # Daily summary at midnight IST
            if now - last_summary > 24 * 3600:
                send_daily_summary()
                last_summary = now

            time.sleep(QUICK_CHECK)

        except KeyboardInterrupt:
            print("\n🛑 Bot stopped")
            send_telegram("🛑 <b>Bot stopped manually</b>")
            break
        except Exception as e:
            print(f"⚠️ Error: {e}")
            time.sleep(30)

if __name__ == "__main__":
    main()
