"""Global exchange directory for Eigenfolio Live Simulation.

Each entry is a *metadata* record (identity, country, region, asset classes,
data-provider compatibility, coverage status). It does NOT fabricate market
data — actual instrument lists and prices are fetched at runtime from the
configured providers (see src/market_data.py) and clearly labelled by status.

Status values:
  - 'full'      : equity universe + prices available via Yahoo Finance
  - 'partial'   : limited coverage (e.g. indices/ETFs only, or delayed EOD)
  - 'unavailable': no reliable free data source identified yet (documented)

The 48 entries below are the required initial universe (see project spec).
Additional exchanges can be appended without changing consumers.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Exchange:
    id: str
    name: str
    operator: str
    country: str
    region: str
    asset_classes: list[str] = field(default_factory=list)
    sectors: list[str] = field(default_factory=list)
    data_provider: str = 'Yahoo Finance (yfinance)'
    status: str = 'partial'
    website: str = ''
    notes: str = ''


# Common sector taxonomy used where an equity exchange has corporate listings.
_EQUITY_SECTORS = [
    'Technology', 'Semiconductors', 'Financials', 'Healthcare', 'Consumer Discretionary',
    'Consumer Staples', 'Energy', 'Materials', 'Industrials', 'Utilities',
    'Real Estate', 'Communication Services',
]

# Macro/asset-class labels (not corporate sectors) used for non-equity venues.
_COMMODITY_CLASSES = ['Commodities', 'Energy', 'Precious Metals', 'Base Metals',
                      'Agriculture', 'Futures', 'Options']
_FX_RATES = ['Foreign Exchange', 'Interest Rates', 'Government Bonds']


EXCHANGES: list[Exchange] = [
    # --- North America / Global ---
    Exchange('ICE', 'Intercontinental Exchange (ICE)', 'ICE Inc.', 'United States / UK / Europe', 'North America',
             ['Equities', 'Futures', 'Energy', 'Commodities', 'Carbon', 'Power'], _EQUITY_SECTORS,
             status='partial', website='https://www.ice.com',
             notes='NYSE-related equities + ICE Futures (Brent, gas, power, carbon, softs). Equity prices via Yahoo Finance; futures coverage partial.'),
    Exchange('CME', 'CME Group', 'CME Group', 'United States', 'North America',
             ['Futures', 'Equity Indices', 'Interest Rates', 'FX', 'Energy', 'Metals', 'Agriculture'], [],
             status='partial', website='https://www.cmegroup.com',
             notes='CME/CBOT/NYMEX/COMEX. Futures symbols available on Yahoo Finance (e.g. CL=F, GC=F) with delayed EOD data.'),
    Exchange('NASDAQ', 'Nasdaq', 'Nasdaq Inc.', 'United States / Nordics', 'North America',
             ['Equities', 'ETFs', 'Equity Indices', 'Nordic Power/Gas/Carbon'], _EQUITY_SECTORS,
             status='full', website='https://www.nasdaq.com'),
    Exchange('B3', 'B3 (Brasil, Bolsa, Balcão)', 'B3 S.A.', 'Brazil', 'Latin America',
             ['Equities', 'Futures', 'Agriculture', 'Energy'], _EQUITY_SECTORS,
             status='partial', website='https://www.b3.com.br',
             notes='Brazilian equities available on Yahoo Finance with .SA suffix (e.g. PETR4.SA).'),
    Exchange('TMX', 'TMX Group', 'TMX Group', 'Canada', 'North America',
             ['Equities', 'Derivatives', 'Energy', 'Mining'], _EQUITY_SECTORS,
             status='partial', website='https://www.tmx.com',
             notes='TSX equities available on Yahoo Finance with .TO suffix.'),
    Exchange('BMV', 'Bolsa Mexicana de Valores (BMV)', 'BMV Group', 'Mexico', 'Latin America',
             ['Equities', 'Materials', 'Telecom', 'Consumer', 'Energy', 'Financials'], _EQUITY_SECTORS,
             status='partial', website='https://www.bmv.com.mx',
             notes='Mexican equities available on Yahoo Finance with .MX suffix.'),
    # --- India / Asia-Pacific ---
    Exchange('NSE', 'National Stock Exchange of India (NSE)', 'NSE India', 'India', 'Asia-Pacific',
             ['Equities', 'Indices', 'Currency', 'Debt', 'Equity Derivatives', 'Commodity Derivatives'], _EQUITY_SECTORS,
             status='full', website='https://www.nseindia.com',
             notes='NSE equities available on Yahoo Finance with .NS suffix.'),
    Exchange('BSE', 'BSE (Bombay Stock Exchange)', 'BSE Ltd.', 'India', 'Asia-Pacific',
             ['Equities', 'Indices', 'Equity Derivatives', 'Currency', 'Commodities'], _EQUITY_SECTORS,
             status='full', website='https://www.bseindia.com',
             notes='BSE equities available on Yahoo Finance with .BO suffix.'),
    Exchange('MCX', 'Multi Commodity Exchange of India (MCX)', 'MCX', 'India', 'Asia-Pacific',
             ['Bullion', 'Base Metals', 'Crude Oil', 'Natural Gas', 'Agriculture'], [],
             status='partial', website='https://www.mcxindia.com',
             notes='MCX futures partially available on Yahoo Finance; coverage limited.'),
    Exchange('JPX', 'Japan Exchange Group (JPX)', 'JPX', 'Japan', 'Asia-Pacific',
             ['Equities', 'Financial Derivatives', 'Metals', 'Rubber', 'Energy'], _EQUITY_SECTORS,
             status='partial', website='https://www.jpx.co.jp',
             notes='TSE equities available on Yahoo Finance with .T suffix.'),
    Exchange('HKEX', 'Hong Kong Exchanges and Clearing (HKEX)', 'HKEX', 'Hong Kong', 'Asia-Pacific',
             ['Equities', 'Financial Derivatives', 'LME Metals'], _EQUITY_SECTORS,
             status='partial', website='https://www.hkex.com.hk',
             notes='HK equities available on Yahoo Finance with .HK suffix.'),
    Exchange('SGX', 'Singapore Exchange (SGX)', 'SGX', 'Singapore', 'Asia-Pacific',
             ['Equities', 'Iron Ore', 'Rubber', 'Freight', 'Energy', 'FX Derivatives'], _EQUITY_SECTORS,
             status='partial', website='https://www.sgx.com',
             notes='SGX equities available on Yahoo Finance with .SI suffix.'),
    Exchange('BURSA', 'Bursa Malaysia', 'Bursa Malaysia', 'Malaysia', 'Asia-Pacific',
             ['Equities', 'Crude Palm Oil Futures'], _EQUITY_SECTORS,
             status='partial', website='https://www.bursamalaysia.com',
             notes='Malaysian equities available on Yahoo Finance with .KL suffix.'),
    Exchange('ASX', 'Australian Securities Exchange (ASX)', 'ASX Ltd.', 'Australia', 'Asia-Pacific',
             ['Equities', 'Mining', 'Energy', 'Electricity', 'Grain', 'Interest Rates'], _EQUITY_SECTORS,
             status='full', website='https://www.asx.com.au',
             notes='ASX equities available on Yahoo Finance with .AX suffix.'),
    Exchange('KRX', 'Korea Exchange (KRX)', 'KRX', 'South Korea', 'Asia-Pacific',
             ['KOSPI', 'KOSDAQ', 'Gold', 'Oil', 'Financial Derivatives'], _EQUITY_SECTORS,
             status='partial', website='https://www.krx.co.kr',
             notes='Korean equities available on Yahoo Finance with .KS/.KQ suffix.'),
    Exchange('SSE', 'Shanghai Stock Exchange (SSE)', 'SSE', 'China', 'Asia-Pacific',
             ['Equities', 'Energy', 'Banking', 'Materials', 'Manufacturing'], _EQUITY_SECTORS,
             status='partial', website='http://www.sse.com.cn',
             notes='Shanghai A-shares available on Yahoo Finance with .SS suffix.'),
    Exchange('SZSE', 'Shenzhen Stock Exchange (SZSE)', 'SZSE', 'China', 'Asia-Pacific',
             ['Manufacturing', 'Technology', 'Materials', 'Consumer'], _EQUITY_SECTORS,
             status='partial', website='http://www.szse.cn',
             notes='Shenzhen A-shares available on Yahoo Finance with .SZ suffix.'),
    Exchange('DCE', 'Dalian Commodity Exchange (DCE)', 'DCE', 'China', 'Asia-Pacific',
             _COMMODITY_CLASSES, [], status='unavailable', website='http://www.dce.com.cn',
             notes='No reliable free data source identified; futures data requires exchange/licensed feed.'),
    Exchange('ZCE', 'Zhengzhou Commodity Exchange (ZCE)', 'ZCE', 'China', 'Asia-Pacific',
             _COMMODITY_CLASSES, [], status='unavailable', website='http://www.czce.com.cn',
             notes='No reliable free data source identified.'),
    Exchange('SHFE', 'Shanghai Futures Exchange (SHFE) / INE', 'SHFE', 'China', 'Asia-Pacific',
             _COMMODITY_CLASSES, [], status='unavailable', website='http://www.shfe.com.cn',
             notes='No reliable free data source identified.'),
    Exchange('TWSE', 'Taiwan Stock Exchange (TWSE)', 'TWSE', 'Taiwan', 'Asia-Pacific',
             ['Semiconductors', 'Electronics', 'Shipping', 'Plastics'], _EQUITY_SECTORS,
             status='partial', website='https://www.twse.com.tw',
             notes='Taiwan equities available on Yahoo Finance with .TW suffix.'),
    Exchange('IDX', 'Indonesia Stock Exchange (IDX)', 'IDX', 'Indonesia', 'Asia-Pacific',
             ['Coal', 'Energy', 'Palm Oil', 'Agriculture', 'Banking', 'Infrastructure'], _EQUITY_SECTORS,
             status='partial', website='https://www.idx.co.id',
             notes='Indonesian equities available on Yahoo Finance with .JK suffix.'),
    Exchange('SET', 'Stock Exchange of Thailand (SET)', 'SET', 'Thailand', 'Asia-Pacific',
             ['Energy', 'Petrochemicals', 'Banking', 'Tourism', 'Agribusiness'], _EQUITY_SECTORS,
             status='partial', website='https://www.set.or.th',
             notes='Thai equities available on Yahoo Finance with .BK suffix.'),
    Exchange('PSE', 'Philippine Stock Exchange (PSE)', 'PSE', 'Philippines', 'Asia-Pacific',
             ['Power', 'Utilities', 'Conglomerates', 'Banking', 'Property'], _EQUITY_SECTORS,
             status='partial', website='https://www.pse.com.ph',
             notes='Philippine equities available on Yahoo Finance with .PS suffix.'),
    Exchange('HOSE', 'Hochiminh Stock Exchange (HOSE)', 'HOSE', 'Vietnam', 'Asia-Pacific',
             _EQUITY_SECTORS, _EQUITY_SECTORS,
             status='partial', website='https://www.hsx.vn',
             notes='Vietnamese equities available on Yahoo Finance with .VN suffix (limited).'),
    # --- Europe / UK ---
    Exchange('EURONEXT', 'Euronext', 'Euronext N.V.', 'Pan-European', 'Europe',
             ['Equities', 'Commodities', 'Derivatives'], _EQUITY_SECTORS,
             status='partial', website='https://www.euronext.com',
             notes='Paris/Amsterdam/Brussels/Dublin/Lisbon/Milan/Oslo listings; Yahoo Finance suffixes .PA/.AS/.BR/.IR/.LS/.MI/.OL.'),
    Exchange('DB', 'Deutsche Börse Group', 'Deutsche Börse', 'Germany', 'Europe',
             ['Equities', 'Derivatives', 'Power', 'Gas'], _EQUITY_SECTORS,
             status='partial', website='https://www.deutsche-boerse.com',
             notes='Xetra equities available on Yahoo Finance with .DE suffix; EEX power/gas not freely available.'),
    Exchange('LSEG', 'London Stock Exchange Group (LSEG)', 'LSEG', 'United Kingdom', 'Europe',
             ['Equities', 'Fixed Income', 'FX'], _EQUITY_SECTORS,
             status='partial', website='https://www.lseg.com',
             notes='LSE equities available on Yahoo Finance with .L suffix.'),
    Exchange('SIX', 'SIX Swiss Exchange', 'SIX Group', 'Switzerland', 'Europe',
             ['Healthcare', 'Financials', 'Materials', 'Consumer'], _EQUITY_SECTORS,
             status='partial', website='https://www.six-group.com',
             notes='Swiss equities available on Yahoo Finance with .SW suffix.'),
    Exchange('GPW', 'Warsaw Stock Exchange (GPW)', 'GPW', 'Poland', 'Europe',
             ['Energy', 'Mining', 'Banking', 'Retail'], _EQUITY_SECTORS,
             status='partial', website='https://www.gpw.pl',
             notes='Polish equities available on Yahoo Finance with .WA suffix.'),
    Exchange('TASE', 'Tel Aviv Stock Exchange (TASE)', 'TASE', 'Israel', 'Middle East',
             ['Technology', 'Energy', 'Natural Gas', 'Banking', 'Derivatives'], _EQUITY_SECTORS,
             status='partial', website='https://www.tase.co.il',
             notes='Israeli equities available on Yahoo Finance with .TA suffix.'),
    Exchange('ATHEX', 'Athens Stock Exchange (ATHEX)', 'ATHEX', 'Greece', 'Europe',
             ['Energy', 'Banking', 'Industrials', 'Shipping'], _EQUITY_SECTORS,
             status='partial', website='https://www.athexgroup.gr'),
    Exchange('VIE', 'Vienna Stock Exchange (Wiener Börse)', 'Wiener Börse', 'Austria', 'Europe',
             ['Energy', 'Banking', 'Industrials'], _EQUITY_SECTORS,
             status='partial', website='https://www.wienerborse.at'),
    Exchange('BME', 'Bolsa de Madrid (BME)', 'BME', 'Spain', 'Europe',
             ['Utilities', 'Renewable Energy', 'Banking', 'Infrastructure'], _EQUITY_SECTORS,
             status='partial', website='https://www.bolsasymercados.es',
             notes='Spanish equities available on Yahoo Finance with .MC suffix.'),
    # --- Middle East ---
    Exchange('TADAWUL', 'Saudi Exchange (Tadawul)', 'Saudi Tadawul Group', 'Saudi Arabia', 'Middle East',
             ['Energy', 'Petrochemicals', 'Banking', 'Utilities'], _EQUITY_SECTORS,
             status='partial', website='https://www.saudiexchange.sa',
             notes='Saudi equities partially available on Yahoo Finance with .SR suffix.'),
    Exchange('ADX', 'Abu Dhabi Securities Exchange (ADX)', 'ADX', 'United Arab Emirates', 'Middle East',
             ['Energy', 'Utilities', 'Financials'], _EQUITY_SECTORS,
             status='partial', website='https://www.adx.ae'),
    Exchange('DFM', 'Dubai Financial Market (DFM)', 'DFM', 'United Arab Emirates', 'Middle East',
             ['Real Estate', 'Banking', 'Utilities', 'Logistics'], _EQUITY_SECTORS,
             status='partial', website='https://www.dfm.ae'),
    Exchange('KSE', 'Boursa Kuwait', 'Boursa Kuwait', 'Kuwait', 'Middle East',
             ['Banking', 'Energy Services', 'Telecom', 'Industrials'], _EQUITY_SECTORS,
             status='partial', website='https://www.boursakuwait.com.kw'),
    Exchange('QSE', 'Qatar Stock Exchange (QSE)', 'QSE', 'Qatar', 'Middle East',
             ['Banking', 'Energy', 'Petrochemicals', 'Industrials', 'Transport'], _EQUITY_SECTORS,
             status='partial', website='https://www.qe.com.qa'),
    # --- Africa ---
    Exchange('JSE', 'Johannesburg Stock Exchange (JSE)', 'JSE Ltd.', 'South Africa', 'Africa',
             ['Equities', 'Agriculture', 'Metals', 'Energy Derivatives'], _EQUITY_SECTORS,
             status='partial', website='https://www.jse.co.za',
             notes='JSE equities available on Yahoo Finance with .JO suffix.'),
    Exchange('EGX', 'Egyptian Exchange (EGX)', 'EGX', 'Egypt', 'Africa',
             ['Banking', 'Real Estate', 'Basic Resources', 'Industrials'], _EQUITY_SECTORS,
             status='partial', website='https://www.egx.com.eg'),
    Exchange('NGX', 'Nigerian Exchange (NGX)', 'NGX Group', 'Nigeria', 'Africa',
             ['Oil & Gas', 'Banking', 'Cement', 'Materials', 'Consumer Goods'], _EQUITY_SECTORS,
             status='partial', website='https://ngxgroup.com'),
    Exchange('CSE', 'Casablanca Stock Exchange', 'CSE', 'Morocco', 'Africa',
             ['Mining', 'Banking', 'Telecommunications', 'Construction'], _EQUITY_SECTORS,
             status='partial', website='https://www.casablanca-bourse.com'),
    # --- Central Asia ---
    Exchange('KASE', 'Kazakhstan Stock Exchange (KASE)', 'KASE', 'Kazakhstan', 'Central Asia',
             ['Oil & Gas', 'Uranium', 'Metals', 'Banking', 'FX'], _EQUITY_SECTORS,
             status='partial', website='https://kase.kz'),
    # --- Latin America ---
    Exchange('BCS', 'Santiago Stock Exchange (Bolsa de Santiago)', 'BCS', 'Chile', 'Latin America',
             ['Mining', 'Utilities', 'Retail', 'Banking'], _EQUITY_SECTORS,
             status='partial', website='https://www.bolsadesantiago.com'),
    Exchange('BVC', 'Bolsa de Valores de Colombia (BVC)', 'BVC', 'Colombia', 'Latin America',
             ['Oil & Gas', 'Banking', 'Utilities', 'Construction'], _EQUITY_SECTORS,
             status='partial', website='https://www.bvc.com.co'),
    Exchange('BVL', 'Bolsa de Valores de Lima (BVL)', 'BVL', 'Peru', 'Latin America',
             ['Mining', 'Metals', 'Banking', 'Consumer'], _EQUITY_SECTORS,
             status='partial', website='https://www.bvl.com.pe'),
]


def by_id(exchange_id: str) -> Exchange | None:
    for e in EXCHANGES:
        if e.id == exchange_id:
            return e
    return None


def countries() -> list[str]:
    seen = set()
    out = []
    for e in EXCHANGES:
        if e.country not in seen:
            seen.add(e.country)
            out.append(e.country)
    return sorted(out)


def regions() -> list[str]:
    return sorted({e.region for e in EXCHANGES})


def for_region(region: str) -> list[Exchange]:
    return [e for e in EXCHANGES if e.region == region]


def for_country(country: str) -> list[Exchange]:
    return [e for e in EXCHANGES if e.country == country]


def search(query: str) -> list[Exchange]:
    q = (query or '').strip().lower()
    if not q:
        return list(EXCHANGES)
    out = []
    for e in EXCHANGES:
        hay = ' '.join([e.id, e.name, e.operator, e.country, e.region] + e.asset_classes).lower()
        if q in hay:
            out.append(e)
    return out


def status_counts() -> dict[str, int]:
    from collections import Counter
    return dict(Counter(e.status for e in EXCHANGES))


def unique_count() -> int:
    return len({e.id for e in EXCHANGES})
