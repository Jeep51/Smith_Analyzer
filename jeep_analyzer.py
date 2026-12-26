python
#!/usr/bin/env python3
import sys
import yfinance as yf

def safe_get(df, row_names, col_idx):
    for name in row_names:
        if name in df.index and col_idx < len(df.columns):
            val = df.loc[name].iloc[col_idx]
            if val is not None and val == val:  # Check not NaN
                return float(val)
    return None

def calc_cagr(end_val, start_val, periods):
    if end_val is None or start_val is None or periods <= 0:
        return None
    if start_val <= 0 or end_val <= 0:
        return None
    return (((end_val / start_val) ** (1.0 / periods)) - 1.0) * 100.0

def fmt(val, decimals=1):
    if val is None:
        return "N/A"
    return f"{val:.{decimals}f}%"

def get_stock_metrics(ticker_symbol):
    stock = yf.Ticker(ticker_symbol)
    info = stock.info
    inc = stock.financials
    bal = stock.balance_sheet
    cf = stock.cashflow

    price = info.get("currentPrice") or info.get("regularMarketPrice")
    if not price or inc.empty or bal.empty or cf.empty:
        return None

    n_cols = min(len(inc.columns), len(bal.columns), len(cf.columns))
    if n_cols < 2:
        return None

    oldest_idx = n_cols - 1
    span_yrs = oldest_idx

    # 1. Multi-Year Avg ROCE (Terry Smith > 15%)
    roce_list = []
    for i in range(n_cols):
        ebit_i = safe_get(inc, ["Operating Income", "EBIT"], i)
        assets_i = safe_get(bal, ["Total Assets"], i)
        liab_i = safe_get(bal, ["Current Liabilities"], i)
        if ebit_i is not None and assets_i is not None and liab_i is not None:
            cap_emp = assets_i - liab_i
            if cap_emp > 0:
                roce_list.append((ebit_i / cap_emp) * 100.0)
    avg_roce = sum(roce_list) / len(roce_list) if roce_list else None

    # 2. Cash Conversion & FCF Yield (Terry Smith > 80% & > 4%)
    net_now = safe_get(inc, ["Net Income"], 0)
    fcf_now = safe_get(cf, ["Free Cash Flow"], 0)
    fcf_old = safe_get(cf, ["Free Cash Flow"], oldest_idx)
    market_cap = info.get("marketCap")

    cash_conv = (fcf_now / net_now) * 100.0 if (fcf_now is not None and net_now and net_now > 0) else None
    fcf_yield = (fcf_now / market_cap) * 100.0 if (fcf_now is not None and market_cap and market_cap > 0) else None

    # 3. Phil Town 4 Growth CAGRs (> 10%)
    sales_cagr = calc_cagr(safe_get(inc, ["Total Revenue"], 0), safe_get(inc, ["Total Revenue"], oldest_idx), span_yrs)
    eps_cagr   = calc_cagr(safe_get(inc, ["Diluted EPS", "Basic EPS"], 0), safe_get(inc, ["Diluted EPS", "Basic EPS"], oldest_idx), span_yrs)
    eq_cagr    = calc_cagr(safe_get(bal, ["Stockholders Equity", "Total Stockholder Equity"], 0), safe_get(bal, ["Stockholders Equity", "Total Stockholder Equity"], oldest_idx), span_yrs)
    fcf_cagr   = calc_cagr(fcf_now, fcf_old, span_yrs)

    checks = [
        (avg_roce is not None and avg_roce >= 15.0),
        (cash_conv is not None and cash_conv >= 80.0),
        (sales_cagr is not None and sales_cagr >= 10.0),
        (eps_cagr is not None and eps_cagr >= 10.0),
        (eq_cagr is not None and eq_cagr >= 10.0),
        (fcf_cagr is not None and fcf_cagr >= 10.0),
        (fcf_yield is not None and fcf_yield >= 4.0)
    ]

    return {
        "ticker": ticker_symbol.upper(),
        "price": price,
        "score": sum(checks),
        "roce": avg_roce,
        "conv": cash_conv,
        "sales": sales_cagr,
        "eps": eps_cagr,
        "eq": eq_cagr,
        "fcf": fcf_cagr,
        "yield": fcf_yield
    }

def print_table(results, errors):
    # Sort highest score first, then highest ROCE
    results.sort(key=lambda x: (x["score"], x["roce"] or -999), reverse=True)

    header = (
        f"{'TICKER':<7} | {'PRICE':>8} | {'SCORE':>5} | "
        f"{'ROCE':>6} | {'CONV':>6} | {'SALES':>6} | "
        f"{'EPS':>6} | {'EQUITY':>6} | {'FCF_G':>6} | {'FCFYld':>6}"
    )
    targets = (
        f"{'(Target)':<7} | {'':>8} | {'(/7)':>5} | "
        f"{'(>15%)':>6} | {'(>80%)':>6} | {'(>10%)':>6} | "
        f"{'(>10%)':>6} | {'(>10%)':>6} | {'(>10%)':>6} | {'(>4.0%)':>6}"
    )

    print("\n" + "=" * len(header))
    print(header)
    print(targets)
    print("-" * len(header))

    for r in results:
        row = (
            f"{r['ticker']:<7} | ${r['price']:>7.2f} | {r['score']:>3}/7 | "
            f"{fmt(r['roce']):>6} | {fmt(r['conv']):>6} | {fmt(r['sales']):>6} | "
            f"{fmt(r['eps']):>6} | {fmt(r['eq']):>6} | {fmt(r['fcf']):>6} | {fmt(r['yield'], 2):>6}"
        )
        print(row)

    print("=" * len(header))
    if errors:
        print(f"Skipped (missing data): {', '.join(errors)}")
    print()

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: jeep_analyzer <TICKER1> <TICKER2> ...")
        print("Example: jeep_analyzer MSFT V KO MO BMY AAPL")
        sys.exit(1)

    print("Fetching data from Yahoo Finance...")
    valid_results = []
    skipped = []

    for t in sys.argv[1:]:
        data = get_stock_metrics(t)
        if data:
            valid_results.append(data)
        else:
            skipped.append(t.upper())

    if valid_results:
        print_table(valid_results, skipped)
    else:
        print("No valid stock data retrieved.")
