# Momentum Cross-Sectional — Estrategia Quantitativa (CONGELADA)

> **Status: CONGELADA** — A pesquisa de novos sinais esta encerrada.  
> A estrategia abaixo passou por todas as validacoes (Sharpe > 0.5, DD < 20%, RC, DSR, bootstrap, OOS, indices, small caps)  
> e esta em forward test (paper trading) desde Jul/2026. Nenhuma modificacao no sinal sera feita.

Estrategia de momentum cross-sectional (Jegadeesh & Titman, 1993) para acoes brasileiras.
Dados M5 do MetaTrader 5, validada com backtest rigoroso e em forward test (paper trading).

## Performance (Backtest Historico com Filtro de Liquidez, 2021-2026)

| Metrica | Estrategia | B&H EW | MA50/200 EW |
|---------|-----------|--------|-------------|
| Sharpe  | **0.80** | -0.41 | ~0.00 |
| Retorno Total | **52.1%** | -5.8% | 0.7% |
| Max Drawdown | **-13.5%** | -10.9% | -40.0% |
| Win Rate | 51.8% | - | - |
| Profit Factor | 3.13 | - | - |
| Market Beta | 0.50 | - | - |
| Alpha | 1.95 bp/dia | - | - |

## Validacao Final

| Teste | Resultado | Aprovacao |
|------|-----------|-----------|
| Sharpe | 0.80 (> 0.5) | ✅ |
| Max Drawdown | -13.5% (< 20%) | ✅ |
| Reality Check (500 portfolios aleatorios) | p < 0.0001 | ✅ |
| Deflated Sharpe Ratio (80+ trials) | 21.53 | ✅ |
| Bootstrap P(Sharpe > 0) | 96.9% | ✅ |
| Walk-Forward OOS Sharpe | 1.29 (maior que IS) | ✅ |
| Indices Universe Sharpe | 0.75 | ✅ |
| Robustez parametrica | Todas combinacoes positivas | ✅ |
| Custo Break-Even | Viavel ate 10x | ✅ |
| Bate B&H + MA50/200 | SIM (retorno + Sharpe) | ✅ |

## Parametros Finais (Congelados)

| Parametro | Valor | Fonte |
|-----------|-------|-------|
| Universo | 37 acoes brasileiras liquidas | `UNIVERSE_SYMBOLS` |
| Filtro de liquidez | Exclui 20% menos liquidos | `compute_avg_volume()` |
| Ativos na carteira | 15 (long-only) | `n_long=15, n_short=0` |
| Lookback | 126 dias uteis (~6 meses) | `lookback_days=126` |
| Hold | 3 meses (trimestral) | `hold_months=3` |
| Rebalanceamento | Fev/Mai/Ago/Nov | `REBALANCE_MONTHS` |
| Alocacao | Equal-weight | `cash / n_targets` |
| Limite setorial | Max 4 ativos por setor | `sector_max=4` |
| Stop-loss | -25% trailing | `stop_loss_pct=0.25` |
| Custos | 0.04% one-way | `CostsConfig()` |

## Como usar

### Backtest
```powershell
.venv\Scripts\python -c "
from src.backtest.momentum_portfolio import (
    run_momentum_portfolio, compute_avg_volume,
    UNIVERSE_SYMBOLS, LIQUIDITY_PCT_DEFAULT,
)
from src.common.types import CostsConfig
from src.data.loader import load_symbol
import pandas as pd

data = {}
for sym in UNIVERSE_SYMBOLS:
    try:
        data[sym] = load_symbol('avista', sym)['Close']
    except Exception:
        pass
prices = pd.DataFrame(data).resample('D').last()
prices = prices.dropna(thresh=prices.count().max() * 0.7, axis=1)
prices = prices.dropna(thresh=len(prices.columns) * 0.7)

avg_vol = compute_avg_volume(UNIVERSE_SYMBOLS)

result = run_momentum_portfolio(
    prices, costs=CostsConfig(),
    lookback_days=126, n_long=15, n_short=0, hold_months=3,
    sector_max=4, stop_loss_pct=0.25,
    avg_volume=avg_vol, volume_filter_pct=LIQUIDITY_PCT_DEFAULT,
)
print(f'Sharpe: {result.sharpe:.3f}, Retorno: {result.total_return*100:.1f}%')
"
```

### Forward Test (Paper Trading)
Execute diariamente apos fechamento do mercado:
```powershell
.venv\Scripts\python scripts\forward_test_momentum.py
```

O estado e persistido em `artifacts/forward_test_state.json`. Logs em CSV em `artifacts/`.

### Dashboard
```powershell
.venv\Scripts\python scripts\dashboard.py
```

### Validacao Completa
```powershell
.venv\Scripts\python _validation_momentum.py
```

## Arquivos

| Arquivo | Descricao |
|---------|-----------|
| `src/backtest/momentum_portfolio.py` | Motor de backtest com filtro setorial, stop-loss e liquidez |
| `src/signals/momentum.py` | Geracao de sinal de momentum (ranking por retorno passado) |
| `scripts/forward_test_momentum.py` | Forward test diario com estado persistente |
| `scripts/dashboard.py` | Dashboard de monitoramento do forward test |
| `_validation_momentum.py` | Pipeline de validacao profunda (bootstrap, reality check, OOS) |
| `src/validation/reality_check.py` | White's Reality Check e Deflated Sharpe Ratio |

## Stack

- Python 3.x + pandas, numpy
- Dados: M5 do MetaTrader 5 (parquet)
- Testes: pytest (115 tests)
- Lint: ruff

## Proximos Passos

- [x] Refatorar unificando regras backtest e forward test
- [x] Congelar estrategia apos validacao final
- [ ] Dashboard de monitoramento do forward test
- [ ] Acompanhar forward test por alguns meses
- [ ] Agendar execucao diaria (Windows Task Scheduler)
- [ ] Integracao com MT5 para execucao real (futuro)
