"""Typed configuration and result containers for the live market simulation."""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import date

import pandas as pd

# strategy key -> (label, one-line description, uses covariance?)
STRATEGIES: dict[str, dict] = {
    'equal_weight': {
        'label': 'Equal weight',
        'help': 'Every selected stock gets the same weight. A strong, assumption-free baseline.',
        'uses_cov': False},
    'inverse_vol': {
        'label': 'Inverse volatility',
        'help': 'Calmer stocks get larger weights (weight ∝ 1/volatility). Simple risk balancing.',
        'uses_cov': False},
    'min_variance': {
        'label': 'Minimum variance',
        'help': 'Finds the long-only mix with the lowest historical volatility.',
        'uses_cov': True},
    'max_sharpe': {
        'label': 'Maximum Sharpe (MVO)',
        'help': 'Mean-variance optimisation for the best historical return per unit of risk. '
                'Sensitive to noisy return estimates — see the shrinkage setting.',
        'uses_cov': True},
    'cluster_rp': {
        'label': 'Cluster risk parity (K-Medoids)',
        'help': 'Groups stocks by correlation, gives each cluster an equal budget, then '
                'weights inside clusters by inverse volatility. The GWP3 ML method at scale.',
        'uses_cov': True},
    'hrp': {
        'label': 'Hierarchical risk parity (HRP)',
        'help': 'Lopez de Prado: clusters stocks by correlation, then splits risk down the tree. '
                'No matrix inversion, so it is stable when estimates are noisy.',
        'uses_cov': True},
    'min_cvar': {
        'label': 'Minimum CVaR (95%)',
        'help': 'Minimises the average loss on the worst 5% of historical days '
                '(Rockafellar-Uryasev linear programme). Targets tail risk, not volatility.',
        'uses_cov': False},
    'max_diversification': {
        'label': 'Maximum diversification',
        'help': 'Maximises weighted-average volatility divided by portfolio volatility '
                '(Choueifaty). Spreads risk across low-correlation stocks.',
        'uses_cov': True},
    'momentum': {
        'label': 'Momentum (top-K)',
        'help': 'Holds the K stocks with the strongest trailing return (skipping the latest '
                'month), equally weighted.',
        'uses_cov': False},
}

# rebalance label -> trading days between rebalances
REBALANCE_STEPS: dict[str, int] = {
    'Weekly': 5, 'Monthly': 21, 'Quarterly': 63, 'Semi-annually': 126, 'Annually': 252,
}

LOOKBACK_OPTIONS = [63, 126, 252, 504]
MC_METHODS = ['Historical bootstrap', 'Normal', 'Student-t (fat tails)']


class SimulationError(RuntimeError):
    """A user-presentable failure while preparing or running a simulation."""


@dataclass(frozen=True)
class Issue:
    """One validation finding. ``level`` is 'error' (blocks), 'warning' or 'info'."""
    level: str
    message: str


@dataclass(frozen=True)
class SimulationConfig:
    country: str                         # 'US' | 'IN' | 'BOTH'
    symbols: tuple[str, ...]             # Yahoo symbols, in universe order
    start: date
    end: date
    strategy: str = 'max_sharpe'
    lookback: int = 252
    rebalance: str = 'Monthly'
    max_weight: float = 0.10
    min_weight: float = 0.0
    top_k: int = 20
    n_clusters: int = 6
    denoise: bool = True
    mu_shrinkage: float = 0.5
    cost_bps: float = 10.0
    rf: float = 0.04
    benchmark: str = 'NDX'
    initial_capital: float = 100_000.0
    # Monte Carlo projection
    mc_enabled: bool = True
    mc_horizon: int = 126
    mc_paths: int = 2000
    mc_method: str = 'Historical bootstrap'
    seed: int = 42
    # multi-venue / multi-currency (added in 2.1)
    venues: tuple[str, ...] = ()          # venue ids the symbols came from (labelling only)
    base_currency: str = 'AUTO'           # 'AUTO' = local if one currency else USD
    benchmark_currency: str = ''          # quote currency of the benchmark index ('' = base)
    data_mode: str = 'live'               # 'reference' | 'live' | 'demo' | 'custom' (labelling)

    def to_dict(self) -> dict:
        d = asdict(self)
        d['symbols'] = list(self.symbols)
        d['venues'] = list(self.venues)
        d['start'] = self.start.isoformat()
        d['end'] = self.end.isoformat()
        return d

    def fingerprint(self) -> str:
        """Stable hash used to tell whether displayed results match the controls."""
        return hashlib.md5(json.dumps(self.to_dict(), sort_keys=True).encode(),
                           usedforsecurity=False).hexdigest()

    @property
    def step(self) -> int:
        return REBALANCE_STEPS[self.rebalance]


@dataclass
class SimulationResult:
    config: SimulationConfig
    equity: pd.Series                    # portfolio value, net of costs
    returns: pd.Series                   # daily simple returns, net of costs
    benchmark_equity: pd.Series | None
    benchmark_label: str
    weights_history: pd.DataFrame        # rebalance date x symbol (target weights)
    final_weights: pd.Series
    rebalance_log: pd.DataFrame
    metrics: dict
    benchmark_metrics: dict | None
    asset_stats: pd.DataFrame
    dropped: dict                        # symbol -> reason
    warnings: list[str] = field(default_factory=list)
    fetched_at: str = ''
    source: str = ''
    projection: dict | None = None
    prices: pd.DataFrame | None = None   # prices over the simulated window
    issues: list[Issue] = field(default_factory=list)
    base_currency: str = 'USD'           # currency every value in this result is expressed in
    notes: list[str] = field(default_factory=list)   # FX / data-source notes shown with results

    def export_tables(self) -> dict[str, pd.DataFrame]:
        """Tables offered for download."""
        curve = pd.DataFrame({'portfolio_value': self.equity,
                              'daily_return': self.returns})
        if self.benchmark_equity is not None:
            curve[f'benchmark_value ({self.benchmark_label})'] = self.benchmark_equity
        metrics = pd.DataFrame({'Strategy': pd.Series(self.metrics)})
        if self.benchmark_metrics:
            metrics['Benchmark'] = pd.Series(self.benchmark_metrics)
        return {
            'equity_curve': curve,
            'metrics': metrics,
            'weights_history': self.weights_history,
            'rebalance_log': self.rebalance_log,
            'stock_statistics': self.asset_stats,
        }
