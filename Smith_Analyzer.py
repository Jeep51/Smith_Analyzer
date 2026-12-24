#!/usr/bin/env python3
import sys
import yfinance as yf

def analyze_terry_smith(ticker_symbol):
    stock = yf.Ticker(ticker_symbol)
    info = stock.info
    inc = stock.financials
    bal = stock.balance_sheet
    cf = stock.cashflow

    current_price = info.get("currentPrice") or info.get("regularMarketPrice")
    if not current_price or inc.empty or bal.empty or cf.empty:
        print(f"\n[{ticker_symbol.upper()}] Error: Missing financial data.")
        return

    try:
        ebit = inc.loc["Operating Income"].iloc[0]
        gross_profit = inc.loc["Gross Profit"].iloc[0]
        revenue = inc.loc["Total Revenue"].iloc[0]
        net_income = inc.loc["Net Income"].iloc[0]

        total_assets = bal.loc["Total Assets"].iloc[0]
        curr_liab = bal.loc["Current Liabilities"].iloc[0]
        capital_employed = total_assets - curr_liab

        fcf = cf.loc["Free Cash Flow"].iloc[0]
        market_cap = info.get("marketCap")

        roce = (ebit / capital_employed) * 100
        gross_margin = (gross_profit / revenue) * 100
        cash_conv = (fcf / net_income) * 100 if net_income > 0 else 0
        fcf_yield = (fcf / market_cap) * 100 if market_cap else 0

        checks = [
            roce >= 15.0,
            gross_margin >= 40.0,
            cash_conv >= 80.0,
            fcf_yield >= 4.0
        ]
        passed = sum(checks)

        print("\n" + "=" * 50)
        print(f" {ticker_symbol.upper()} | Price: ${current_price:,.2f} | Score: {passed}/4")
        print("=" * 50)
        print(f"  ROCE:             {roce:6.1f}%   (Target: > 15.0%) {'[PASS]' if checks[0] else '[FAIL]'}")
        print(f"  Gross Margin:     {gross_margin:6.1f}%   (Target: > 40.0%) {'[PASS]' if checks[1] else '[FAIL]'}")
        print(f"  Cash Conversion:  {cash_conv:6.1f}%   (Target: > 80.0%) {'[PASS]' if checks[2] else '[FAIL]'}")
        print(f"  FCF Yield:        {fcf_yield:6.2f}%  (Target: >  4.0%) {'[PASS]' if checks[3] else '[FAIL]'}")
        print("=" * 50)

    except KeyError as e:
        print(f"\n[{ticker_symbol.upper()}] Missing accounting line item: {e}")
    except Exception as e:
        print(f"\n[{ticker_symbol.upper()}] Calculation error: {e}")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: Smith_Analyzer <TICKER1> <TICKER2> ...")
        print("Example: Smith_Analyzer MSFT KO V AAPL")
        sys.exit(1)

    for ticker in sys.argv[1:]:
        analyze_terry_smith(ticker)
