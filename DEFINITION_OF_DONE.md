# Definition of Done

Uma tarefa só está concluída quando:

- Código executa sem erro.
- `ruff .` sem issues (com `.venv` ativado).
- `pytest` passando (com `.venv` ativado).
- Testes novos/atualizados cobrem a mudança de lógica.
- Documentação atualizada (quando houver mudança de contrato/arquitetura).
- Sem alteração fora de escopo.
- Sem segredos expostos.
- Resultado reproduzível com mesma configuração.
- **Para estratégias:** backtest roda com custos e é comparado com Buy & Hold e MA50/200. Só é considerado válido se bater ambos os benchmarks (retorno e Sharpe).

