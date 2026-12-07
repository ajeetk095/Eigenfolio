"""
Single source of truth for the page structure.

``app.py`` builds ``st.navigation`` from this, the home page builds its feature
cards from it, the header search indexes it and the footer links to it — so a
page is added or renamed in exactly one place.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PageSpec:
    key: str
    path: str            # relative to the entrypoint (app.py)
    title: str           # sidebar label, page title, breadcrumb
    icon: str            # Material Symbols name
    section: str         # sidebar group
    blurb: str           # one-line description (cards, search)
    default: bool = False

    @property
    def icon_md(self) -> str:
        return f':material/{self.icon}:'

    @property
    def url_path(self) -> str:
        return '' if self.default else self.key.replace('_', '-')


PAGES: tuple[PageSpec, ...] = (
    PageSpec('home', 'views/home.py', 'Overview', 'home', 'Overview',
             'Dashboard with key metrics, recent activity and insights.', default=True),
    PageSpec('live_simulation', 'views/live_simulation.py', 'Live Simulation', 'rocket_launch',
             'Simulation', 'Simulate portfolios on 48 exchanges: choose market, country, sector, company and period.'),
    PageSpec('market_dashboard', 'views/market_dashboard.py', 'Market Dashboard', 'monitoring',
             'Simulation', 'Prices, changes and correlations for the 12 research assets.'),
    PageSpec('portfolio_optimization', 'views/portfolio_optimization.py', 'Portfolio Optimization',
             'tune', 'Portfolio', 'Allocations, holdings and the efficient frontier.'),
    PageSpec('denoising_clustering', 'views/denoising_clustering.py', 'Denoising & Clustering',
             'hub', 'Portfolio', 'The machine-learning improvements, visualised.'),
    PageSpec('backtesting', 'views/backtesting.py', 'Backtesting & Performance', 'query_stats',
             'Analytics', 'Training vs. out-of-sample results and walk-forward tests.'),
    PageSpec('risk_analytics', 'views/risk_analytics.py', 'Risk Analytics', 'shield',
             'Analytics', 'VaR, expected shortfall, drawdown and risk contributions.'),
    PageSpec('investment_insights', 'views/investment_insights.py', 'Investment Insights',
             'lightbulb', 'Reports', 'Date-range-aware observations and recommendations.'),
    PageSpec('methodology', 'views/methodology.py', 'Methodology & Report', 'menu_book',
             'Reports', 'Technical report, notebook and reproducibility notes.'),
    PageSpec('settings', 'views/settings.py', 'Settings', 'settings', 'More',
             'Defaults, data cache and data-source information.'),
    PageSpec('about', 'views/about.py', 'About', 'person', 'More',
             'The developer and the project.'),
    PageSpec('contact', 'views/contact.py', 'Contact', 'mail', 'More',
             'Send a message to the developer.'),
    PageSpec('legal', 'views/legal.py', 'Terms & Privacy', 'gavel', 'More',
             'Terms of use, privacy and data-source notices.'),
)

BY_KEY = {p.key: p for p in PAGES}


def page(key: str) -> PageSpec:
    return BY_KEY[key]


def sections() -> dict[str, list[PageSpec]]:
    out: dict[str, list[PageSpec]] = {}
    for p in PAGES:
        out.setdefault(p.section, []).append(p)
    return out
