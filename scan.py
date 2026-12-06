"""BIST tavan sonrasi momentum - gunluk tarama.
Yahoo Finance gunluk verisiyle calisir; docs/data.json uretir."""
import json, os, sys
from datetime import datetime, timezone, timedelta
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).parent
HL, M = 75, 3                 # yari omur (gun), Bayesian agirlik
LOOKBACK_DAYS = 365
MIN_TURNOVER = 50e6           # 20 gunluk ort. gunluk hacim (TL)
TAVAN_PCT = 9.5               # tavan sayilma esigi (%)
GAP_LIMIT = 9.5               # bu gap ve ustu: alinamaz
TENHA = 5                     # toplam tavan <= 5: pas

def read_list(name):
    p = ROOT / name
    if not p.exists():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        s = line.split("#")[0].strip().upper()
        if s:
            out.append(s.replace(".IS", ""))
    return out

def download(tickers, period="5y"):
    import yfinance as yf
    frames = {}
    for i in range(0, len(tickers), 100):
        chunk = tickers[i:i + 100]
        raw = yf.download([t + ".IS" for t in chunk], period=period, interval="1d",
                          group_by="ticker", auto_adjust=False, threads=True, progress=False)
        for t in chunk:
            try:
                df = raw[t + ".IS"][["Open", "High", "Low", "Close", "Volume"]].dropna()
                if len(df) > 30:
                    frames[t] = df
            except Exception:
                pass
    return frames

def tavan_flags(df):
    c, h = df["Close"].values, df["High"].values
    pct = np.zeros(len(df))
    pct[1:] = (c[1:] / c[:-1] - 1) * 100
    return (pct >= TAVAN_PCT) & (c >= h * 0.998), pct

def events(df, last_date):
    """Gecmis tavan -> ertesi gun: (agirlik, basari). Giris=acilis, basari=+%3 gun ici."""
    tv, _ = tavan_flags(df)
    o, h, c = df["Open"].values, df["High"].values, df["Close"].values
    idx = df.index
    ev = []
    for i in np.where(tv)[0]:
        if i + 1 >= len(df):
            continue
        age = (last_date - idx[i + 1]).days
        if age < 0 or age > LOOKBACK_DAYS:
            continue
        gap = (o[i + 1] / c[i] - 1) * 100
        if gap >= GAP_LIMIT:
            continue
        ev.append((0.5 ** (age / HL), 1.0 if h[i + 1] >= o[i + 1] * 1.03 else 0.0))
    return ev

def history(df, last_date):
    """Son 1 yildaki her tavan olayi: ertesi gun acilis, gun ici max, gun sonu ve sonuc."""
    tv, _ = tavan_flags(df)
    o, h, c = df["Open"].values, df["High"].values, df["Close"].values
    idx = df.index
    out = []
    for i in np.where(tv)[0]:
        if i + 1 >= len(df):
            continue
        age = (last_date - idx[i + 1]).days
        if age < 0 or age > LOOKBACK_DAYS:
            continue
        gap = (o[i + 1] / c[i] - 1) * 100
        out.append(dict(
            d=idx[i].strftime("%Y-%m-%d"), n=idx[i + 1].strftime("%Y-%m-%d"), age=int(age),
            tc=round(float(c[i]), 2), o=round(float(o[i + 1]), 2),
            h=round(float(h[i + 1]), 2), c=round(float(c[i + 1]), 2),
            gap=round(float(gap), 2),
            hp=round(float((h[i + 1] / o[i + 1] - 1) * 100), 2),
            cp=round(float((c[i + 1] / o[i + 1] - 1) * 100), 2),
            ok=bool(h[i + 1] >= o[i + 1] * 1.03), skip=bool(gap >= GAP_LIMIT),
            w=int(round(0.5 ** (age / HL) * 100))))
    out.sort(key=lambda e: e["n"], reverse=True)
    return out

def summarize(hist, base):
    """Duz pencere ozetleri ve skor dokumu."""
    st = {}
    for key, win in (("w60", 60), ("w180", 180), ("w365", 365)):
        el = [e for e in hist if not e["skip"] and e["age"] <= win]
        st[key] = dict(win=sum(e["ok"] for e in el), tot=len(el),
                       acan=sum(1 for e in hist if e["skip"] and e["age"] <= win),
                       avgmax=round(float(np.mean([e["hp"] for e in el])), 1) if el else None)
    el = [e for e in hist if not e["skip"]]
    def sc(hl):
        w = [0.5 ** (e["age"] / hl) for e in el]
        s_ = sum(wi * (1.0 if e["ok"] else 0.0) for wi, e in zip(w, el))
        return round((s_ + M * base) / (sum(w) + M) * 100, 1)
    sw = sum(0.5 ** (e["age"] / HL) for e in el)
    ss = sum(0.5 ** (e["age"] / HL) for e in el if e["ok"])
    st["calc"] = dict(ss=round(ss, 4), sw=round(sw, 4), base=round(base * 100, 3), m=M,
                      hl60=sc(60), hl120=sc(120))
    return st

def total4(df, last_date, days=1461):
    """Son ~4 yildaki tum tavanlar: duz basari ozeti."""
    tv, _ = tavan_flags(df)
    o, h, c = df["Open"].values, df["High"].values, df["Close"].values
    idx = df.index
    n_tv = win = tot = acan = 0
    mx = []
    for i in np.where(tv)[0]:
        if i + 1 >= len(df):
            continue
        age = (last_date - idx[i + 1]).days
        if age < 0 or age > days:
            continue
        n_tv += 1
        if (o[i + 1] / c[i] - 1) * 100 >= GAP_LIMIT:
            acan += 1
            continue
        tot += 1
        win += int(h[i + 1] >= o[i + 1] * 1.03)
        mx.append((h[i + 1] / o[i + 1] - 1) * 100)
    return dict(win=win, tot=tot, acan=acan, tavan=n_tv,
                avgmax=round(float(np.mean(mx)), 1) if mx else None)

def regime(xu):
    if xu is None or len(xu) < 50:
        return "unknown"
    c = xu["Close"]
    last, m20, m50 = c.iloc[-1], c.tail(20).mean(), c.tail(50).mean()
    if last > m20 and m20 > m50:
        return "green"
    if last < m20 and last < m50:
        return "red"
    return "yellow"

def build(frames, flagged, xu=None):
    dates = pd.Series([df.index[-1] for df in frames.values()])
    data_date = dates.mode().iloc[0]
    # tum hisselerin olaylari -> piyasa baz orani
    per, allw, alls = {}, [], []
    for t, df in frames.items():
        ev = events(df, data_date)
        per[t] = ev
        for w, s in ev:
            allw.append(w); alls.append(s)
    base = float(np.average(alls, weights=allw)) if allw else 0.65
    rows = []
    for t, df in frames.items():
        if df.index[-1] != data_date:
            continue
        tv, pct = tavan_flags(df)
        if not tv[-1]:
            continue
        ev = per[t]
        sw = sum(w for w, _ in ev); ss = sum(w * s for w, s in ev)
        score = (ss + M * base) / (sw + M)
        n = len(ev)
        wr = (sum(s for _, s in ev) / n) if n else None
        turnover = float((df["Close"] * df["Volume"]).tail(20).mean())
        streak = 0
        for k in range(len(tv) - 1, -1, -1):
            if tv[k]: streak += 1
            else: break
        o, l, c = df["Open"].iloc[-1], df["Low"].iloc[-1], df["Close"].iloc[-1]
        lock = bool(o >= c * 0.998 and l >= c * 0.998)
        hist = history(df, data_date)
        stats = summarize(hist, base)
        stats["t4"] = total4(df, data_date)
        rows.append(dict(ticker=t, hist=hist, stats=stats, close=round(float(c), 2), pct=round(float(pct[-1]), 2),
                         score=round(score * 100, 1), n=n,
                         wr=None if wr is None else round(wr * 100, 1),
                         turnover_m=round(turnover / 1e6, 1), liquid=turnover >= MIN_TURNOVER,
                         lock=lock, streak=streak, flagged=t in flagged))
    rows.sort(key=lambda r: -r["score"])
    rank = 0
    for r in rows:
        if r["liquid"] and not r["flagged"]:
            rank += 1
            r["rank"] = rank
        else:
            r["rank"] = None
    total = len(rows)
    return dict(
        data_date=data_date.strftime("%Y-%m-%d"),
        generated=datetime.now(timezone(timedelta(hours=3))).strftime("%Y-%m-%d %H:%M"),
        total_tavan=total, liquid_count=sum(r["liquid"] for r in rows),
        tenha=total <= TENHA, base_rate=round(base * 100, 2),
        regime=regime(xu), rows=rows)

def telegram(out):
    import requests
    tok, chat = os.getenv("TELEGRAM_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if not tok or not chat:
        return
    top = [r for r in out["rows"] if r["rank"]][:4]
    lines = [f"BIST tavan taramasi {out['data_date']}",
             f"Toplam tavan: {out['total_tavan']} (likit {out['liquid_count']})"]
    if out["tenha"]:
        lines.append("TENHA GUN: yarin pas gec")
    for r in top:
        k = " KILIT" if r["lock"] else ""
        lines.append(f"#{r['rank']} {r['ticker']} skor {r['score']} kapanis {r['close']}{k}")
    lines.append("Yatirim tavsiyesi degildir.")
    requests.post(f"https://api.telegram.org/bot{tok}/sendMessage",
                  data={"chat_id": chat, "text": "\n".join(lines)}, timeout=20)

def main():
    tickers = read_list("tickers.txt")
    if not tickers:
        sys.exit("tickers.txt bos")
    frames = download(tickers)
    if not frames:
        sys.exit("Veri indirilemedi")
    try:
        import yfinance as yf
        xu = yf.download("XU100.IS", period="6mo", interval="1d", auto_adjust=False, progress=False)
        if isinstance(xu.columns, pd.MultiIndex):
            xu.columns = xu.columns.get_level_values(0)
    except Exception:
        xu = None
    out = build(frames, set(read_list("flags.txt")), xu)
    out["scanned"] = len(frames)
    (ROOT / "docs").mkdir(exist_ok=True)
    (ROOT / "docs" / "data.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{out['data_date']}: {out['total_tavan']} tavan, {out['scanned']} hisse tarandi")
    try:
        telegram(out)
    except Exception as e:
        print("Telegram gonderilemedi:", e)

if __name__ == "__main__":
    main()
