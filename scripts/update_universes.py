"""Normalise a CSV of companies into the universe format used by the app.

Usage: python scripts/update_universes.py INPUT.csv {US|IN} [--as-of YYYY-MM-DD]
INPUT needs columns: symbol, name, sector, market_cap_bn_usd. Rows are ranked by market cap,
trimmed to 100, and written to data/universes/. Update meta.json (sources, as_of) by hand.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

OUT = Path(__file__).resolve().parents[1] / 'data' / 'universes'
FILES = {'US': 'nasdaq_top100.csv', 'IN': 'nse_top100.csv'}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument('input'); ap.add_argument('market', choices=FILES)
    args = ap.parse_args()
    df = pd.read_csv(args.input)
    df['symbol'] = df['symbol'].str.strip().str.upper()
    df = df.drop_duplicates('symbol').sort_values('market_cap_bn_usd', ascending=False).head(100)
    df['yahoo'] = df['symbol'] + ('.NS' if args.market == 'IN' else '')
    df.insert(0, 'rank', range(1, len(df) + 1))
    df[['rank', 'symbol', 'yahoo', 'name', 'sector', 'market_cap_bn_usd']].to_csv(
        OUT / FILES[args.market], index=False)
    print(f'wrote {len(df)} rows to {OUT / FILES[args.market]}')


if __name__ == '__main__':
    main()
