#!/usr/bin/env python3
import sys
import yfinance as yf

def phil_town_valuation(ticker_symbol, growth_rate_pct, manual_pe=None):
    stock = yf.Ticker(ticker_symbol)
    info = stock.info

    current_price = info.get("currentPrice") or info.get("regularMarketPrice")
    eps = info.get("trailingEps")
    current_pe = info.get("trailingPE")

    if not current_price or not eps or eps <= 0:
        print(f"{ticker_symbol.upper()}: Cannot calculate (Missing price or negative/zero EPS).")
        return

    g = growth_rate_pct / 100.0
    marr = 0.15  # Phil Town's fixed 15% required return

    # Step 1: Project EPS 10 years out
    future_eps = eps * ((1 + g) ** 10)

    # Step 2: Determine Future P/E (Rule #1 uses 2x growth rate, or historical PE if lower)
    rule1_pe = 2 * growth_rate_pct
    if manual_pe:
        future_pe = min(rule1_pe, manual_pe)
    elif current_pe and current_pe > 0:
        future_pe = min(rule1_pe, current_pe)
    else:
        future_pe = rule1_pe

    # Step 3: Future Stock Price in 10 years
    future_price = future_eps * future_pe

    # Step 4: Discount back 10 years at 15% to get Sticker Price
    sticker_price = future_price / ((1 + marr) ** 10)

    # Step 5: 50% Margin of Safety Buy Price
    mos_price = sticker_price * 0.50

    print(f"\n--- {ticker_symbol.upper()} (Phil Town Rule #1) ---")
    print(f"Current Price:    ${current_price:,.2f}")
    print(f"Trailing EPS:     ${eps:,.2f}")
    print(f"Growth Estimate:  {growth_rate_pct:.1f}%")
    print(f"Future P/E Used:  {future_pe:.1f}x")
    print(f"10-Yr Target:     ${future_price:,.2f}")
    print("-" * 35)
    print(f"Sticker Price:    ${sticker_price:,.2f}")
    print(f"Buy Price (MOS):  ${mos_price:,.2f}")

    if current_price <= mos_price:
        print("Status:           ON SALE (Below Margin of Safety)")
    elif current_price <= sticker_price:
        print("Status:           FAIRLY PRICED (Below Sticker, Above MOS)")
    else:
        print("Status:           OVERPRICED (Above Sticker Price)")

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: Town_Analyzer <TICKER> <GROWTH_PCT>")
        print("Example: Town_Analyzer AAPL 12")
        sys.exit(1)

    ticker = sys.argv[1]
    growth = float(sys.argv[2])
    phil_town_valuation(ticker, growth)
