"""Dashboard de monitoramento do forward test."""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.backtest.momentum_portfolio import SECTOR_MAP


ARTIFACTS = Path(__file__).resolve().parent.parent / "artifacts"
STATE_FILE = ARTIFACTS / "forward_test_state.json"
TRADE_LOG_FILE = ARTIFACTS / "forward_test_trades.csv"
EQUITY_LOG_FILE = ARTIFACTS / "forward_test_equity.csv"
DASHBOARD_HTML = ARTIFACTS / "dashboard.html"


def load_state() -> dict:
    if STATE_FILE.exists():
        with open(STATE_FILE) as f:
            return json.load(f)
    return {}


def build_html(state: dict) -> str:
    # Compute metrics
    trades = state.get("trades", [])
    positions = state.get("positions", {})
    cash = state.get("cash", 100_000)
    total_trades = len(trades)
    closed_trades = [t for t in trades if t.get("exit_date")]
    wins = [t for t in closed_trades if t.get("net_pnl", 0) > 0]
    total_pnl = sum(t.get("net_pnl", 0) for t in closed_trades)
    win_rate = len(wins) / max(len(closed_trades), 1) * 100

    # Position value
    pos_value = sum(p.get("quantity", 0) * p.get("entry_price", 0) for p in positions.values())
    equity = cash + pos_value
    total_return = (equity / 100_000 - 1) * 100

    # Recent trades
    recent = sorted(closed_trades, key=lambda t: t.get("exit_date", ""), reverse=True)[:20]

    html = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head><meta charset="utf-8"><title>Dashboard - Momentum Forward Test</title>
<style>
  body {{ font-family: 'Segoe UI', sans-serif; margin: 20px; background: #0d1117; color: #c9d1d9; }}
  h1, h2, h3 {{ color: #58a6ff; }}
  .card {{ background: #161b22; border: 1px solid #30363d; border-radius: 8px; padding: 16px; margin: 12px 0; }}
  .metric {{ display: inline-block; margin: 8px 16px; text-align: center; }}
  .metric .value {{ font-size: 24px; font-weight: bold; }}
  .metric .label {{ font-size: 12px; color: #8b949e; }}
  .positive {{ color: #3fb950; }}
  .negative {{ color: #f85149; }}
  table {{ width: 100%; border-collapse: collapse; margin: 8px 0; }}
  th, td {{ padding: 8px 12px; text-align: left; border-bottom: 1px solid #30363d; }}
  th {{ color: #8b949e; font-size: 12px; text-transform: uppercase; }}
  .position-row:hover {{ background: #1c2128; }}
  img {{ max-width: 100%; border-radius: 8px; margin: 12px 0; }}
  .status-badge {{ display: inline-block; padding: 4px 12px; border-radius: 12px; font-weight: bold; font-size: 14px; }}
  .status-active {{ background: #1f6feb22; color: #58a6ff; border: 1px solid #1f6feb; }}
  .status-frozen {{ background: #3fb95022; color: #3fb950; border: 1px solid #3fb950; }}
</style></head>
<body>
<div style="display:flex; align-items:center; gap:12px; margin-bottom:8px;">
  <h1 style="margin:0;">Momentum Cross-Sectional</h1>
  <span class="status-badge status-frozen">CONGELADA</span>
  <span class="status-badge status-active">FORWARD TEST</span>
</div>
<p style="color:#8b949e;">Gerado em {datetime.now().strftime('%d/%m/%Y %H:%M')}</p>

<div class="card">
  <h3>Resumo</h3>
  <div class="metric"><div class="value {'positive' if equity >= 100000 else 'negative'}">R$ {equity:,.0f}</div><div class="label">Equity</div></div>
  <div class="metric"><div class="value {'positive' if total_return >= 0 else 'negative'}">{total_return:+.1f}%</div><div class="label">Retorno Total</div></div>
  <div class="metric"><div class="value">R$ {cash:,.0f}</div><div class="label">Caixa</div></div>
  <div class="metric"><div class="value">{len(positions)}</div><div class="label">Posicoes</div></div>
  <div class="metric"><div class="value">{total_trades}</div><div class="label">Trades</div></div>
  <div class="metric"><div class="value">{win_rate:.0f}%</div><div class="label">Win Rate</div></div>
  <div class="metric"><div class="value {'positive' if total_pnl >= 0 else 'negative'}">R$ {total_pnl:+,.0f}</div><div class="label">P&L Fechado</div></div>
</div>

<div class="card">
  <h3>Curva de Equity</h3>
  <img src="equity_chart.png?{datetime.now().timestamp():.0f}" alt="Equity Curve">
</div>

<div class="card">
  <h3>Posicoes Abertas ({len(positions)})</h3>
  <table>
    <tr><th>Ativo</th><th>Setor</th><th>Entrada</th><th>Preco</th><th>Qtd</th><th>Valor</th></tr>
"""
    for sym, pos in sorted(positions.items()):
        sector = SECTOR_MAP.get(sym, "?")
        qty = pos.get("quantity", 0)
        price = pos.get("entry_price", 0)
        html += f"""    <tr class="position-row"><td>{sym}</td><td>{sector}</td><td>{pos.get('entry_date','')}</td><td>R$ {price:.2f}</td><td>{qty:.0f}</td><td>R$ {qty*price:,.0f}</td></tr>
"""
    html += """  </table>
</div>

<div class="card">
  <h3>Ultimos Trades ({len(recent)})</h3>
  <table>
    <tr><th>Ativo</th><th>Entrada</th><th>Saida</th><th>P&L</th><th>Motivo</th></tr>
"""
    for t in recent:
        pnl_class = "positive" if t.get("net_pnl", 0) > 0 else "negative"
        html += f"""    <tr class="position-row"><td>{t.get('symbol','')}</td><td>{t.get('entry_date','')}</td><td>{t.get('exit_date','')}</td><td class="{pnl_class}">R$ {t.get('net_pnl',0):+,.0f}</td><td>{t.get('exit_reason','')}</td></tr>
"""
    html += """  </table>
</div>

<div class="card">
  <h3>Configuracao Congelada</h3>
  <table>
    <tr><td>Ativos</td><td>15 long-only</td></tr>
    <tr><td>Lookback</td><td>126 dias</td></tr>
    <tr><td>Hold</td><td>3 meses (trimestral)</td></tr>
    <tr><td>Setor max</td><td>4 por setor</td></tr>
    <tr><td>Stop-loss</td><td>-25% trailing</td></tr>
    <tr><td>Liquidez</td><td>Exclui 20% menos liquidos</td></tr>
    <tr><td>Custos</td><td>0.04% one-way</td></tr>
  </table>
</div>

<p style="color:#8b949e; font-size:12px; text-align:center;">
  Estrategia CONGELADA — Nenhuma modificacao desde Jul/2026
</p>
</body></html>"""
    return html


def generate_equity_chart(state: dict) -> None:
    equity_history = state.get("equity_history", [])
    if not equity_history:
        return
    df = pd.DataFrame(equity_history)
    df["date"] = pd.to_datetime(df["date"])

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 8), gridspec_kw={"height_ratios": [3, 1]})

    # Equity curve
    ax1.plot(df["date"], df["equity"], color="#58a6ff", linewidth=1.5, label="Equity")
    ax1.fill_between(df["date"], 100_000, df["equity"], where=df["equity"] >= 100_000,
                      color="#3fb950", alpha=0.1)
    ax1.fill_between(df["date"], 100_000, df["equity"], where=df["equity"] < 100_000,
                      color="#f85149", alpha=0.1)
    ax1.axhline(y=100_000, color="#30363d", linestyle="--", linewidth=0.8)
    ax1.set_title("Forward Test - Equity Curve", color="#c9d1d9", fontsize=14)
    ax1.set_ylabel("Equity (R$)", color="#c9d1d9")
    ax1.legend(loc="upper left")
    ax1.grid(True, alpha=0.2)

    # Drawdown
    peak = df["equity"].cummax()
    dd = (df["equity"] - peak) / peak * 100
    ax2.fill_between(df["date"], 0, dd, color="#f85149", alpha=0.3)
    ax2.plot(df["date"], dd, color="#f85149", linewidth=0.8)
    ax2.set_ylabel("Drawdown (%)", color="#c9d1d9")
    ax2.set_xlabel("Data", color="#c9d1d9")
    ax2.grid(True, alpha=0.2)

    for ax in [ax1, ax2]:
        ax.set_facecolor("#0d1117")
        ax.tick_params(colors="#8b949e")
        ax.spines["bottom"].set_color("#30363d")
        ax.spines["top"].set_color("#30363d")
        ax.spines["left"].set_color("#30363d")
        ax.spines["right"].set_color("#30363d")

    plt.tight_layout()
    chart_path = ARTIFACTS / "equity_chart.png"
    plt.savefig(chart_path, dpi=120, facecolor="#0d1117")
    plt.close()
    print(f"  Chart saved: {chart_path}")


def main() -> None:
    state = load_state()
    if not state:
        print("ERRO: Nenhum estado de forward test encontrado.")
        print("Execute primeiro: .venv\\Scripts\\python scripts\\forward_test_momentum.py")
        return

    print("\n" + "=" * 60)
    print("  DASHBOARD - Momentum Cross-Sectional Forward Test")
    print("=" * 60)
    print(f"  Estado: {STATE_FILE}")

    generate_equity_chart(state)

    html = build_html(state)
    with open(DASHBOARD_HTML, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"  Dashboard: {DASHBOARD_HTML}")
    print("  Abra no navegador para visualizar.")
    print("=" * 60)


if __name__ == "__main__":
    main()
