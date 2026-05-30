# Arquitetura - Projeto de Investimento Quantitativo

## Objetivo
Entregar um pipeline confiável para pesquisa, backtest e operação assistida, com rastreabilidade completa de dados, parâmetros e resultados.

## Fluxo de alto nível
1. Ingestão de dados de mercado e fundamentais (lê de `C:\Users\mathe\Documents\GitHub\mt5\dataset\export_mt5`).
2. Validação e normalização.
3. Construção de features.
4. Geração de sinais.
5. Construção de portfólio com regras de risco.
6. Simulação de execução com custos.
7. Backtest e avaliação de métricas.
8. Relatórios e exportação de artefatos.

## Estrutura atual

```text
src/
├── common/
│   └── types.py              # Trade, BacktestResult, CostsConfig, EquityCurvePoint
├── data/
│   └── loader.py             # load_symbol(), validate_m5_schema(), list_available()
├── signals/
│   ├── base.py               # compose(), null_signal()
│   └── example.py            # buy_and_hold(), sma_50_200(), sma_crossover(), rsi_threshold()
├── backtest/
│   └── engine.py             # run_backtest() com custos, slippage, MFE/MAE
├── portfolio/
│   └── sizing.py             # fixed_fraction(), kelly_criterion(), risk_parity()
├── execution/
│   └── costs.py              # corretagem, spread, slippage, emolumentos
├── reporting/
│   ├── metrics.py            # summary(), trade_distribution(), mfe_mae_analysis()
│   ├── benchmark.py          # compare_with_benchmarks() — B&H e MA50/200 como benchmark
│   └── charts.py             # plot_equity_curve(), plot_drawdown(), plot_trade_distribution(),
│                              # plot_pnl_histogram(), plot_mfe_mae(), plot_monthly_returns_heatmap(),
│                              # plot_benchmark_comparison(), generate_report()
└── validation/
    ├── walk_forward.py       # Walk-forward com janelas treino/teste
    ├── oos.py                # Holdout OOS virgem
    ├── robustness.py         # Sensibilidade a parâmetro, janela, ativo
    └── reality_check.py      # Monte Carlo shuffle + Deflated Sharpe Ratio
tests/
    test_backtest.py
    test_benchmark.py
    test_costs.py
    test_loader.py
    test_reporting.py
    test_signals.py
    test_sizing.py
    test_validation.py
    test_walkforward.py
configs/
    (configurações de experimento)
artifacts/
    (resultados de backtest)
```

## Contratos de módulo
- Cada módulo deve declarar:
  - entradas esperadas (schema e timezone)
  - saídas garantidas
  - invariantes e suposições
- Preferir DTOs/dataclasses para contratos de fronteira.

## Decisões obrigatórias
- Timezone padrão: UTC.
- Timeframe padrão: M5 (5 minutos) — `intraday/{universo}/M5/`.
- Formato padrão de datasets: Parquet.
- Configuração de experimentos externa ao código (arquivo de config).
- Seeds determinísticas para rotinas estocásticas.
- Custos sempre habilitados por padrão (corretagem, spread, slippage, emolumentos).
- Benchmarks obrigatórios: Buy & Hold e MA50/200 — nova estratégia só tem edge se bater ambos.

## Pipeline de validação (ordem recomendada)

```
Ideia → Backtest → Walk-Forward → Custos → Robustez → Reality Check → OOS virgem → Benchmark
```

Cada etapa é implementada nos módulos de `validation/` e `reporting/benchmark.py`.

## Antipadrões proibidos
- Regras de estratégia hardcoded em múltiplos pontos.
- Ajustar parâmetro “na mão” sem rastreio de experimento.
- Backtest sem custos de transação.
- Misturar lógica de pesquisa com lógica de execução em produção.
- Apresentar estratégia sem comparar com benchmarks (B&H e MA50/200).

