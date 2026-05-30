# Governança de Backtest

## Regras obrigatórias
- Nenhuma estratégia pode ser validada sem separar treino/validação/teste.
- Proibido usar informação futura em qualquer etapa.
- Custos de transação e slippage devem estar habilitados por padrão.

## Checklist de experimento
- Estratégia e hipótese registradas antes da execução.
- Janela temporal e universo definidos.
- Seeds e parâmetros registrados.
- Métricas-alvo e critérios de aceitação definidos.

## Métricas mínimas
- Retorno acumulado e anualizado.
- Volatilidade anualizada.
- Sharpe e Sortino.
- Max drawdown e duração do drawdown.
- Turnover médio.

## Critérios de rejeição
- Sensibilidade extrema a pequenos ajustes de parâmetro.
- Resultado bom apenas em um regime curto.
- Performance explicada por poucos trades outliers.

