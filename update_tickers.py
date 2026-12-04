"""BIST hisse kodlarini otomatik gunceller ve tickers.txt'ye yazar.
Kaynaklar sirayla denenir; hicbiri guvenilir sonuc vermezse mevcut tickers.txt korunur."""
import re, sys
from pathlib import Path

ROOT = Path(__file__).parent
OUT = ROOT / "tickers.txt"
CODE = re.compile(r"^[A-Z][A-Z0-9]{2,5}$")
MIN_N, MAX_N = 350, 900   # makul hisse sayisi araligi

def clean(codes):
    seen, out = set(), []
    for c in codes:
        c = c.strip().upper().split(".")[0]
        if CODE.match(c) and not c.startswith("XU") and c not in seen:
            seen.add(c); out.append(c)
    return sorted(out)

def parse_borsa_csv(text):
    """Borsa Istanbul hisse-endeks CSV'si: her satirin ilk hucresi hisse kodu."""
    codes = []
    for line in text.splitlines()[1:]:
        first = re.split(r"[;,]", line, maxsplit=1)[0].strip().strip('"')
        codes.append(first)
    return clean(codes)

def from_borsa():
    import requests
    r = requests.get("https://www.borsaistanbul.com/datum/hisse_endeks_ds.csv",
                     headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
    r.raise_for_status()
    return parse_borsa_csv(r.content.decode("utf-8", errors="ignore"))

def from_yahoo_screener():
    import yfinance as yf
    q = yf.EquityQuery("eq", ["exchange", "IST"])
    codes, offset = [], 0
    while offset < 1500:
        res = yf.screen(q, size=250, offset=offset, sortField="intradaymarketcap", sortAsc=False)
        quotes = res.get("quotes", [])
        if not quotes:
            break
        codes += [x["symbol"] for x in quotes if x.get("symbol", "").endswith(".IS")]
        offset += 250
    return clean(codes)

def main():
    for name, fn in (("Borsa Istanbul", from_borsa), ("Yahoo screener", from_yahoo_screener)):
        try:
            codes = fn()
            print(f"{name}: {len(codes)} kod")
            if MIN_N <= len(codes) <= MAX_N:
                OUT.write_text("# Otomatik uretildi (update_tickers.py). Elle degistirmeyin.\n"
                               + "\n".join(codes) + "\n", encoding="utf-8")
                print(f"tickers.txt guncellendi ({name})")
                return
        except Exception as e:
            print(f"{name} basarisiz: {e}")
    print("UYARI: otomatik liste alinamadi, mevcut tickers.txt korundu.")

if __name__ == "__main__":
    main()

