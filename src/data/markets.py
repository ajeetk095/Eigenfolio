"""Catalogue of the 48 trading venues the simulator can target.

Each :class:`Venue` records what is *actually obtainable from free sources*:

* ``screener`` — Yahoo Finance screener exchange codes used to list **every** listed
  company on that venue at runtime (no API key needed);
* ``kind``     — ``equity`` (companies), ``futures`` (commodity / financial futures
  contracts, listed in ``data/universes/futures.csv``) or ``mixed``;
* ``coverage`` — ``full`` (equities priced by Yahoo), ``partial`` (some instruments only)
  or ``none`` (no free price source: use the *Custom data* upload on the simulation page).

Trading hours are approximate and holidays are not modelled; they are shown for orientation.
Nothing here is investment advice.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

REGIONS = ('North America', 'Latin America', 'Europe', 'Asia-Pacific', 'Middle East & Africa')
MON_FRI = (0, 1, 2, 3, 4)
SUN_THU = (6, 0, 1, 2, 3)


@dataclass(frozen=True)
class Venue:
    id: str
    n: int                       # position in the requirements list (1-48)
    name: str
    short: str
    countries: tuple[str, ...]
    region: str
    currency: str                # primary trading currency (rows carry their own)
    kind: str                    # 'equity' | 'futures' | 'mixed'
    screener: tuple[str, ...]    # Yahoo screener exchange codes
    benchmark: str | None        # Yahoo index symbol (None = no free benchmark)
    coverage: str                # 'full' | 'partial' | 'none'
    tz: str
    open: str                    # local HH:MM
    close: str
    weekdays: tuple[int, ...] = MON_FRI
    note: str = ''

    @property
    def label(self) -> str:
        return f'{self.short} — {", ".join(self.countries)}'

    @property
    def has_equities(self) -> bool:
        return self.kind in ('equity', 'mixed') and bool(self.screener)

    @property
    def has_futures(self) -> bool:
        return self.kind in ('futures', 'mixed')


def _v(n, vid, name, short, countries, region, ccy, kind, screener, bench, cov, tz, o, c,
       weekdays=MON_FRI, note=''):
    return Venue(vid, n, name, short, tuple(countries), region, ccy, kind, tuple(screener), bench,
                 cov, tz, o, c, tuple(weekdays), note)


_NA, _LA, _EU, _AP, _MEA = REGIONS

VENUES: tuple[Venue, ...] = (
    _v(1, 'ICE', 'Intercontinental Exchange (NYSE + ICE Futures)', 'ICE / NYSE',
       ['United States', 'United Kingdom'], _NA, 'USD', 'mixed', ['NYQ', 'ASE'], '^NYA', 'full',
       'America/New_York', '09:30', '16:00',
       note='Equities = NYSE and NYSE American listings. Futures = Brent, softs and the dollar index.'),
    _v(2, 'CME', 'CME Group (CME, CBOT, NYMEX, COMEX)', 'CME Group', ['United States'], _NA, 'USD',
       'futures', [], '^GSPC', 'partial', 'America/Chicago', '00:00', '23:59',
       note='Continuous front-month futures from Yahoo (roll gaps are not back-adjusted). Nearly 24h.'),
    _v(3, 'NSE', 'National Stock Exchange of India', 'NSE', ['India'], _AP, 'INR', 'equity', ['NSI'],
       '^NSEI', 'full', 'Asia/Kolkata', '09:15', '15:30'),
    _v(4, 'BSE', 'BSE (Bombay Stock Exchange)', 'BSE', ['India'], _AP, 'INR', 'equity', ['BSE'],
       '^BSESN', 'full', 'Asia/Kolkata', '09:15', '15:30',
       note='Many BSE companies are dual-listed on NSE; they appear on both venues with different symbols.'),
    _v(5, 'JPX', 'Japan Exchange Group (Tokyo Stock Exchange)', 'JPX / TSE', ['Japan'], _AP, 'JPY',
       'equity', ['JPX'], '^N225', 'full', 'Asia/Tokyo', '09:00', '15:30',
       note='Osaka and TOCOM derivatives are not available from free sources.'),
    _v(6, 'EURONEXT', 'Euronext (Paris, Amsterdam, Brussels, Dublin, Lisbon, Milan, Oslo)', 'Euronext',
       ['France', 'Netherlands', 'Belgium', 'Ireland', 'Portugal', 'Italy', 'Norway'], _EU, 'EUR',
       'equity', ['PAR', 'AMS', 'BRU', 'ISE', 'LIS', 'MIL', 'OSL'], '^N100', 'full',
       'Europe/Paris', '09:00', '17:30'),
    _v(7, 'DB', 'Deutsche Börse Group (Xetra / Frankfurt)', 'Deutsche Börse', ['Germany'], _EU, 'EUR',
       'equity', ['GER'], '^GDAXI', 'full', 'Europe/Berlin', '09:00', '17:30',
       note='Xetra listings; Eurex / EEX derivatives are not available from free sources.'),
    _v(8, 'LSEG', 'London Stock Exchange Group', 'LSE', ['United Kingdom'], _EU, 'GBP', 'equity',
       ['LSE'], '^FTSE', 'full', 'Europe/London', '08:00', '16:30',
       note='London prices are quoted in pence (GBp); the app converts them correctly.'),
    _v(9, 'HKEX', 'Hong Kong Exchanges and Clearing', 'HKEX', ['Hong Kong'], _AP, 'HKD', 'equity',
       ['HKG'], '^HSI', 'full', 'Asia/Hong_Kong', '09:30', '16:00',
       note='London Metal Exchange (LME) contracts are not available from free sources.'),
    _v(10, 'SGX', 'Singapore Exchange', 'SGX', ['Singapore'], _AP, 'SGD', 'equity', ['SES'], '^STI',
       'full', 'Asia/Singapore', '09:00', '17:00'),
    _v(11, 'B3', 'B3 (Brasil, Bolsa, Balcão)', 'B3', ['Brazil'], _LA, 'BRL', 'equity', ['SAO'],
       '^BVSP', 'full', 'America/Sao_Paulo', '10:00', '17:00'),
    _v(12, 'TMX', 'TMX Group (Toronto Stock Exchange, TSX Venture)', 'TMX', ['Canada'], _NA, 'CAD',
       'equity', ['TOR', 'VAN'], '^GSPTSE', 'full', 'America/Toronto', '09:30', '16:00'),
    _v(13, 'NASDAQ', 'Nasdaq (US and Nordic/Baltic)', 'Nasdaq',
       ['United States', 'Sweden', 'Denmark', 'Finland', 'Iceland', 'Estonia', 'Latvia', 'Lithuania'],
       _NA, 'USD', 'equity', ['NMS', 'NGM', 'NCM', 'STO', 'CPH', 'HEL', 'ICE', 'TAL', 'RIS', 'LIT'],
       '^IXIC', 'full', 'America/New_York', '09:30', '16:00',
       note='Nordic power / gas / carbon contracts are not available from free sources.'),
    _v(14, 'BURSA', 'Bursa Malaysia', 'Bursa Malaysia', ['Malaysia'], _AP, 'MYR', 'equity', ['KLS'],
       '^KLSE', 'full', 'Asia/Kuala_Lumpur', '09:00', '17:00',
       note='Crude palm oil futures (FCPO) are not available from free sources.'),
    _v(15, 'BIST', 'Borsa Istanbul', 'Borsa Istanbul', ['Turkey'], _EU, 'TRY', 'equity', ['IST'],
       'XU100.IS', 'full', 'Europe/Istanbul', '10:00', '18:00'),
    _v(16, 'JSE', 'Johannesburg Stock Exchange', 'JSE', ['South Africa'], _MEA, 'ZAR', 'equity',
       ['JNB'], '^J203.JO', 'full', 'Africa/Johannesburg', '09:00', '17:00',
       note='JSE prices are quoted in cents (ZAc); the app converts them correctly.'),
    _v(17, 'ASX', 'Australian Securities Exchange', 'ASX', ['Australia'], _AP, 'AUD', 'equity',
       ['ASX'], '^AXJO', 'full', 'Australia/Sydney', '10:00', '16:00'),
    _v(18, 'KRX', 'Korea Exchange (KOSPI / KOSDAQ)', 'KRX', ['South Korea'], _AP, 'KRW', 'equity',
       ['KSC', 'KOE'], '^KS11', 'full', 'Asia/Seoul', '09:00', '15:30'),
    _v(19, 'SSE', 'Shanghai Stock Exchange', 'SSE', ['China'], _AP, 'CNY', 'equity', ['SHH'],
       '000001.SS', 'full', 'Asia/Shanghai', '09:30', '15:00'),
    _v(20, 'SZSE', 'Shenzhen Stock Exchange', 'SZSE', ['China'], _AP, 'CNY', 'equity', ['SHZ'],
       '399001.SZ', 'full', 'Asia/Shanghai', '09:30', '15:00'),
    _v(21, 'TADAWUL', 'Saudi Exchange (Tadawul)', 'Tadawul', ['Saudi Arabia'], _MEA, 'SAR', 'equity',
       ['SAU'], '^TASI.SR', 'full', 'Asia/Riyadh', '10:00', '15:00', SUN_THU),
    _v(22, 'SIX', 'SIX Swiss Exchange', 'SIX', ['Switzerland'], _EU, 'CHF', 'equity', ['EBS'],
       '^SSMI', 'full', 'Europe/Zurich', '09:00', '17:30'),
    _v(23, 'TWSE', 'Taiwan Stock Exchange', 'TWSE', ['Taiwan'], _AP, 'TWD', 'equity', ['TAI'],
       '^TWII', 'full', 'Asia/Taipei', '09:00', '13:30'),
    _v(24, 'BMV', 'Bolsa Mexicana de Valores', 'BMV', ['Mexico'], _LA, 'MXN', 'equity', ['MEX'],
       '^MXX', 'full', 'America/Mexico_City', '08:30', '15:00'),
    _v(25, 'IDX', 'Indonesia Stock Exchange', 'IDX', ['Indonesia'], _AP, 'IDR', 'equity', ['JKT'],
       '^JKSE', 'full', 'Asia/Jakarta', '09:00', '16:00'),
    _v(26, 'SET', 'Stock Exchange of Thailand', 'SET', ['Thailand'], _AP, 'THB', 'equity', ['SET'],
       '^SET.BK', 'full', 'Asia/Bangkok', '10:00', '16:30'),
    _v(27, 'ADX', 'Abu Dhabi Securities Exchange', 'ADX', ['United Arab Emirates'], _MEA, 'AED', 'equity',
       [], None, 'none', 'Asia/Dubai', '10:00', '15:00',
       note='No free price source covers ADX; use the Custom data upload.'),
    _v(28, 'DFM', 'Dubai Financial Market', 'DFM', ['United Arab Emirates'], _MEA, 'AED', 'equity',
       [], None, 'none', 'Asia/Dubai', '10:00', '15:00',
       note='No free price source covers DFM; use the Custom data upload.'),
    _v(29, 'GPW', 'Warsaw Stock Exchange (GPW)', 'GPW', ['Poland'], _EU, 'PLN', 'equity', ['WSE'],
       'WIG20.WA', 'full', 'Europe/Warsaw', '09:00', '17:00'),
    _v(30, 'TASE', 'Tel Aviv Stock Exchange', 'TASE', ['Israel'], _MEA, 'ILS', 'equity', ['TLV'],
       '^TA125.TA', 'full', 'Asia/Jerusalem', '09:59', '17:25',
       note='TASE prices are quoted in agorot (ILA); the app converts them correctly.'),
    _v(31, 'KUWAIT', 'Boursa Kuwait', 'Boursa Kuwait', ['Kuwait'], _MEA, 'KWD', 'equity', ['KUW'],
       None, 'partial', 'Asia/Kuwait', '09:00', '12:40', SUN_THU),
    _v(32, 'QSE', 'Qatar Stock Exchange', 'QSE', ['Qatar'], _MEA, 'QAR', 'equity', ['DOH'], None,
       'partial', 'Asia/Qatar', '09:30', '13:15', SUN_THU),
    _v(33, 'SANTIAGO', 'Santiago Stock Exchange (Bolsa de Santiago)', 'Bolsa de Santiago', ['Chile'],
       _LA, 'CLP', 'equity', ['SGO'], '^IPSA', 'full', 'America/Santiago', '09:30', '16:00'),
    _v(34, 'BVC', 'Bolsa de Valores de Colombia', 'BVC', ['Colombia'], _LA, 'COP', 'equity', ['BVC'],
       None, 'partial', 'America/Bogota', '09:30', '16:00'),
    _v(35, 'BVL', 'Bolsa de Valores de Lima', 'BVL', ['Peru'], _LA, 'PEN', 'equity', [], None, 'none',
       'America/Lima', '09:00', '16:00',
       note='No free price source covers Lima-listed shares; use the Custom data upload.'),
    _v(36, 'PSE', 'Philippine Stock Exchange', 'PSE', ['Philippines'], _AP, 'PHP', 'equity',
       ['PHP', 'PHS'], 'PSEI.PS', 'partial', 'Asia/Manila', '09:30', '15:30'),
    _v(37, 'HOSE', 'Hochiminh Stock Exchange', 'HOSE', ['Vietnam'], _AP, 'VND', 'equity', [], None,
       'none', 'Asia/Ho_Chi_Minh', '09:00', '15:00',
       note='No free price source covers HOSE; use the Custom data upload.'),
    _v(38, 'EGX', 'Egyptian Exchange', 'EGX', ['Egypt'], _MEA, 'EGP', 'equity', ['CAI'], '^CASE30',
       'partial', 'Africa/Cairo', '10:00', '14:30', SUN_THU),
    _v(39, 'NGX', 'Nigerian Exchange', 'NGX', ['Nigeria'], _MEA, 'NGN', 'equity', [], None, 'none',
       'Africa/Lagos', '10:00', '14:30', note='No free price source covers NGX; use the Custom data upload.'),
    _v(40, 'CASABLANCA', 'Casablanca Stock Exchange', 'Casablanca SE', ['Morocco'], _MEA, 'MAD', 'equity',
       [], None, 'none', 'Africa/Casablanca', '09:30', '15:30',
       note='No free price source covers Casablanca; use the Custom data upload.'),
    _v(41, 'ATHEX', 'Athens Stock Exchange (ATHEX)', 'ATHEX', ['Greece'], _EU, 'EUR', 'equity', ['ATH'],
       None, 'full', 'Europe/Athens', '10:00', '17:20'),
    _v(42, 'VIENNA', 'Vienna Stock Exchange (Wiener Börse)', 'Wiener Börse', ['Austria'], _EU, 'EUR',
       'equity', ['VIE'], '^ATX', 'full', 'Europe/Vienna', '09:00', '17:30'),
    _v(43, 'BME', 'Bolsa de Madrid (BME)', 'BME Madrid', ['Spain'], _EU, 'EUR', 'equity', ['MCE'],
       '^IBEX', 'full', 'Europe/Madrid', '09:00', '17:30'),
    _v(44, 'KASE', 'Kazakhstan Stock Exchange', 'KASE', ['Kazakhstan'], _AP, 'KZT', 'equity', [], None,
       'none', 'Asia/Almaty', '11:00', '17:00',
       note='No free price source covers KASE; use the Custom data upload.'),
    _v(45, 'MCX', 'Multi Commodity Exchange of India', 'MCX', ['India'], _AP, 'INR', 'futures', [],
       None, 'none', 'Asia/Kolkata', '09:00', '23:30',
       note='MCX contracts are not on Yahoo. Global COMEX/NYMEX proxies are listed under CME Group; '
            'use the Custom data upload for MCX prices.'),
    _v(46, 'DCE', 'Dalian Commodity Exchange', 'DCE', ['China'], _AP, 'CNY', 'futures', [], None,
       'none', 'Asia/Shanghai', '09:00', '15:00', note='Use the Custom data upload (no free price source).'),
    _v(47, 'ZCE', 'Zhengzhou Commodity Exchange', 'ZCE', ['China'], _AP, 'CNY', 'futures', [], None,
       'none', 'Asia/Shanghai', '09:00', '15:00', note='Use the Custom data upload (no free price source).'),
    _v(48, 'SHFE', 'Shanghai Futures Exchange & INE', 'SHFE / INE', ['China'], _AP, 'CNY', 'futures', [],
       None, 'none', 'Asia/Shanghai', '09:00', '15:00',
       note='Use the Custom data upload (no free price source).'),
)

BY_ID: dict[str, Venue] = {v.id: v for v in VENUES}
assert len(BY_ID) == len(VENUES) == 48, 'venue ids must be unique and there must be 48 venues'

# Yahoo screener exchange code -> country of listing (used to tag every company row)
EXCHANGE_COUNTRY = {
    'NYQ': 'United States', 'ASE': 'United States', 'NMS': 'United States', 'NGM': 'United States',
    'NCM': 'United States', 'NSI': 'India', 'BSE': 'India', 'JPX': 'Japan', 'PAR': 'France',
    'AMS': 'Netherlands', 'BRU': 'Belgium', 'ISE': 'Ireland', 'LIS': 'Portugal', 'MIL': 'Italy',
    'OSL': 'Norway', 'GER': 'Germany', 'LSE': 'United Kingdom', 'HKG': 'Hong Kong',
    'SES': 'Singapore', 'SAO': 'Brazil', 'TOR': 'Canada', 'VAN': 'Canada', 'STO': 'Sweden',
    'CPH': 'Denmark', 'HEL': 'Finland', 'ICE': 'Iceland', 'TAL': 'Estonia', 'RIS': 'Latvia',
    'LIT': 'Lithuania', 'KLS': 'Malaysia', 'IST': 'Turkey', 'JNB': 'South Africa',
    'ASX': 'Australia', 'KSC': 'South Korea', 'KOE': 'South Korea', 'SHH': 'China', 'SHZ': 'China',
    'SAU': 'Saudi Arabia', 'EBS': 'Switzerland', 'TAI': 'Taiwan', 'MEX': 'Mexico', 'JKT': 'Indonesia',
    'SET': 'Thailand', 'WSE': 'Poland', 'TLV': 'Israel', 'KUW': 'Kuwait', 'DOH': 'Qatar',
    'SGO': 'Chile', 'BVC': 'Colombia', 'PHP': 'Philippines', 'PHS': 'Philippines', 'CAI': 'Egypt',
    'ATH': 'Greece', 'VIE': 'Austria', 'MCE': 'Spain',
}

# Yahoo symbol suffix -> trading currency (fallback when a listing does not state one).
# 'GBp', 'ILA' and 'ZAc' are *sub-units* (pence, agorot, cents).
SUFFIX_CURRENCY = {
    '.NS': 'INR', '.BO': 'INR', '.T': 'JPY', '.PA': 'EUR', '.AS': 'EUR', '.BR': 'EUR', '.IR': 'EUR',
    '.LS': 'EUR', '.MI': 'EUR', '.OL': 'NOK', '.DE': 'EUR', '.L': 'GBp', '.HK': 'HKD', '.SI': 'SGD',
    '.SA': 'BRL', '.TO': 'CAD', '.V': 'CAD', '.KL': 'MYR', '.IS': 'TRY', '.JO': 'ZAc', '.AX': 'AUD',
    '.KS': 'KRW', '.KQ': 'KRW', '.SS': 'CNY', '.SZ': 'CNY', '.SR': 'SAR', '.SW': 'CHF', '.TW': 'TWD',
    '.MX': 'MXN', '.JK': 'IDR', '.BK': 'THB', '.WA': 'PLN', '.TA': 'ILA', '.KW': 'KWD', '.QA': 'QAR',
    '.SN': 'CLP', '.CL': 'COP', '.PS': 'PHP', '.CA': 'EGP', '.AT': 'EUR', '.VI': 'EUR', '.MC': 'EUR',
    '.ST': 'SEK', '.CO': 'DKK', '.HE': 'EUR', '.IC': 'ISK', '.TL': 'EUR', '.RG': 'EUR', '.VS': 'EUR',
    '=F': 'USD',
}
# sub-unit currency -> (major currency, divisor)
SUBUNITS = {'GBp': ('GBP', 100.0), 'GBX': ('GBP', 100.0), 'ILA': ('ILS', 100.0), 'ZAc': ('ZAR', 100.0),
            'ZAC': ('ZAR', 100.0)}


def currency_for_symbol(yahoo: str, default: str = 'USD') -> str:
    """Trading currency implied by a Yahoo symbol's suffix (``default`` for US-style symbols)."""
    for suffix in sorted(SUFFIX_CURRENCY, key=len, reverse=True):
        if yahoo.upper().endswith(suffix.upper()):
            return SUFFIX_CURRENCY[suffix]
    return default


def major_currency(code: str) -> str:
    """Major currency for a (possibly sub-unit) quote currency code."""
    return SUBUNITS.get(code, (code, 1.0))[0]


def venue(venue_id: str) -> Venue:
    return BY_ID[venue_id]


def venues_in(regions=None, countries=None) -> list[Venue]:
    out = []
    for v in VENUES:
        if regions and v.region not in regions:
            continue
        if countries and not set(countries) & set(v.countries):
            continue
        out.append(v)
    return out


def all_countries(regions=None) -> list[str]:
    return sorted({c for v in venues_in(regions) for c in v.countries})


def venue_status(v: Venue, now: datetime | None = None) -> dict:
    """Approximate open/closed state ('Open', 'Closed', 'Weekend'). Holidays are not modelled."""
    tz = ZoneInfo(v.tz)
    local = (now.astimezone(tz) if now else datetime.now(tz))
    hhmm = local.strftime('%H:%M')
    if local.weekday() not in v.weekdays:
        label, is_open = 'Closed (weekend)', False
    elif v.open <= hhmm < v.close:
        label, is_open = 'Open', True
    else:
        label, is_open = 'Closed', False
    return {'open': is_open, 'label': label, 'local_time': local.strftime('%a %H:%M'), 'tz': v.tz}
