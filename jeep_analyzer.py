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

def get_metric_cagr(df, row_names):
    """Finds the newest and oldest valid non-NaN columns for a metric and computes CAGR."""
    valid_points = []
    for i in range(len(df.columns)):
        val = safe_get(df, row_names, i)
        if val is not None:
            valid_points.append((i, val))

    if len(valid_points) < 2:
        return None

    newest_idx, end_val = valid_points[0]
    oldest_idx, start_val = valid_points[-1]
    periods = oldest_idx - newest_idx

    if periods <= 0 or start_val <= 0 or end_val <= 0:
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

    # 1. Multi-Year Avg ROCE (Terry Smith > 15%) & ROIC (Phil Town > 10%)
    roce_list = []
    roic_list = []
    for i in range(n_cols):
        ebit_i = safe_get(inc, ["Operating Income", "EBIT"], i)
        pretax_i = safe_get(inc, ["Pretax Income"], i)
        tax_i = safe_get(inc, ["Tax Provision"], i)
        assets_i = safe_get(bal, ["Total Assets"], i)
        liab_i = safe_get(bal, ["Current Liabilities"], i)
        debt_i = safe_get(bal, ["Total Debt"], i) or 0.0
        eq_i = safe_get(bal, ["Stockholders Equity", "Total Stockholder Equity"], i)
        cash_i = safe_get(bal, ["Cash And Cash Equivalents", "Cash Cash Equivalents And Short Term Investments"], i) or 0.0

        # ROCE
        if ebit_i is not None and assets_i is not None and liab_i is not None:
            cap_emp = assets_i - liab_i
            if cap_emp > 0:
                roce_list.append((ebit_i / cap_emp) * 100.0)

        # ROIC (NOPAT / Invested Capital)
        if ebit_i is not None and eq_i is not None:
            if pretax_i and pretax_i > 0 and tax_i is not None:
                tax_rate = max(0.0, min(tax_i / pretax_i, 0.50))
            else:
                tax_rate = 0.21
            nopat = ebit_i * (1.0 - tax_rate)
            invested_cap = debt_i + eq_i - cash_i
            if invested_cap > 0:
                roic_list.append((nopat / invested_cap) * 100.0)

    avg_roce = sum(roce_list) / len(roce_list) if roce_list else None
    avg_roic = sum(roic_list) / len(roic_list) if roic_list else None

    # 2. Cash Conversion & FCF Yield (Terry Smith > 80% & > 4%)
    net_now = safe_get(inc, ["Net Income"], 0)
    ebit_now = safe_get(inc, ["Operating Income", "EBIT"], 0)
    fcf_now = safe_get(cf, ["Free Cash Flow"], 0)
    market_cap = info.get("marketCap")
    ev = info.get("enterpriseValue")

    cash_conv = (fcf_now / net_now) * 100.0 if (fcf_now is not None and net_now and net_now > 0) else None
    fcf_yield = (fcf_now / market_cap) * 100.0 if (fcf_now is not None and market_cap and market_cap > 0) else None

    # 3. Magic Formula Earnings Yield (EBIT / Enterprise Value > 6.0%)
    earnings_yield = (ebit_now / ev) * 100.0 if (ebit_now is not None and ev and ev > 0) else None

    # 4. Phil Town 4 Growth CAGRs (> 10%)
    sales_cagr = get_metric_cagr(inc, ["Total Revenue"])
    eps_cagr   = get_metric_cagr(inc, ["Diluted EPS", "Basic EPS"])
    eq_cagr    = get_metric_cagr(bal, ["Stockholders Equity", "Total Stockholder Equity"])
    fcf_cagr   = get_metric_cagr(cf, ["Free Cash Flow"])

    return {
        "ticker": ticker_symbol.upper(),
        "price": price,
        "roce": avg_roce,
        "roic": avg_roic,
        "conv": cash_conv,
        "sales": sales_cagr,
        "eps": eps_cagr,
        "eq": eq_cagr,
        "fcf": fcf_cagr,
        "yield": fcf_yield,
        "ey": earnings_yield
    }

def assign_magic_ranks(results):
    """Calculates Joel Greenblatt's Magic Rank (MR) across the entered batch."""
    by_roic = sorted(results, key=lambda x: x["roic"] if x["roic"] is not None else -999, reverse=True)
    roic_ranks = {r["ticker"]: idx + 1 for idx, r in enumerate(by_roic)}

    by_ey = sorted(results, key=lambda x: x["ey"] if x["ey"] is not None else -999, reverse=True)
    ey_ranks = {r["ticker"]: idx + 1 for idx, r in enumerate(by_ey)}

    for r in results:
        r["mf_combined"] = roic_ranks[r["ticker"]] + ey_ranks[r["ticker"]]

    by_magic = sorted(results, key=lambda x: (x["mf_combined"], -(x["ey"] or -999)))
    for idx, r in enumerate(by_magic):
        r["mr"] = f"#{idx + 1}"

def print_table(results, errors):
    assign_magic_ranks(results)

    # Sort table from #1 Magic Rank downward
    results.sort(key=lambda x: (x["mf_combined"], -(x["ey"] or -999)))

    header = (
        f"{'TICKER':<6} | {'PRICE':>9} | "
        f"{'ROCE':>7} | {'ROIC':>7} | {'CONV':>7} | {'SALES':>7} | "
        f"{'EPS':>7} | {'EQUITY':>7} | {'FCF_G':>7} | {'FCFYld':>7} | {'EY':>7} | {'MR':>4}"
    )
    targets = (
        f"{'Target':<6} | {'':>9} | "
        f"{'(>15%)':>7} | {'(>10%)':>7} | {'(>80%)':>7} | {'(>10%)':>7} | "
        f"{'(>10%)':>7} | {'(>10%)':>7} | {'(>10%)':>7} | {'(>4.0%)':>7} | {'(>6.0%)':>7} | {'':>4}"
    )

    print("\n" + "=" * len(header))
    print(header)
    print(targets)
    print("-" * len(header))

    for r in results:
        price_str = f"${r['price']:,.2f}"
        row = (
            f"{r['ticker']:<6} | {price_str:>9} | "
            f"{fmt(r['roce']):>7} | {fmt(r['roic']):>7} | {fmt(r['conv']):>7} | {fmt(r['sales']):>7} | "
            f"{fmt(r['eps']):>7} | {fmt(r['eq']):>7} | {fmt(r['fcf']):>7} | {fmt(r['yield'], 2):>7} | "
            f"{fmt(r['ey'], 2):>7} | {r['mr']:>4}"
        )
        print(row)

    print("=" * len(header))
    if errors:
        print(f"Skipped (missing data): {', '.join(errors)}")
    print()

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: jeep_analyzer <TICKER1> <TICKER2> ...")
        print("Example: jeep_analyzer MSFT V KO MO BMY AAPL ELV")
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
