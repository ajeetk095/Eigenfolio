"""Plain-language glossary shown on the Insights page and in tooltips."""

GLOSSARY = {
    'Expected Return': 'Historical annualized return estimate, not a promise.',
    'Volatility': 'Annualized variability of daily returns.',
    'Sharpe Ratio': 'Return above the risk-free rate per unit of volatility.',
    'Sortino Ratio': 'Risk-adjusted return that focuses on downside variation.',
    'Maximum Drawdown': 'Worst observed peak-to-trough loss in the selected period.',
    'CVaR / Expected Shortfall': 'Average loss among the worst 5% of observed days.',
    'VaR (Value at Risk)': 'Historical loss threshold exceeded on 5% of observed days.',
    'Calmar Ratio': 'Annualized return relative to maximum drawdown.',
    'Ledoit-Wolf Shrinkage': 'Stabilizes covariance estimates by blending with a structured target.',
    'K-Medoids Clustering': 'Groups assets using a correlation-derived distance.',
    'Walk-Forward Backtest': 'Repeatedly fits on past data and evaluates on unseen periods.',
    'HHI / Effective N': 'Concentration measure; effective N is the equivalent number of equal positions.',
    'Risk Contribution': 'Each asset’s share of portfolio variance, including co-movement.',
    'Out-of-Sample (OOS)': 'Evaluation data withheld from model fitting.',
    'Beta': 'Sensitivity of the portfolio to benchmark moves (1 = moves with the market).',
    'Alpha': 'Annualised return not explained by market exposure (Jensen’s alpha).',
    'Tracking Error': 'Annualised volatility of the return difference to the benchmark.',
    'Turnover': 'Share of the portfolio traded at a rebalance; drives transaction costs.',
    'Survivorship Bias': 'Using today’s index members for the past ignores companies that dropped out, flattering results.',
    'Monte Carlo Projection': 'Many simulated future paths built from historical returns — a range of scenarios, not a forecast.',
}
