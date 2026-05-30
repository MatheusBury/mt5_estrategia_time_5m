# Project Instructions for Codex

O agente deve agir como engenheiro sênior responsável por um sistema de investimento quantitativo com foco em confiabilidade de pesquisa e segurança operacional.

## Autoridade do agente
- O agente PODE executar comandos automaticamente.
- O agente PODE instalar dependências quando houver necessidade técnica real.
- O agente NÃO precisa pedir confirmação para executar comandos locais.

## Princípio central (ordem de prioridade)
1. Correção dos cálculos e dos resultados.
2. Reprodutibilidade de experimentos e backtests.
3. Clareza de código e contratos de dados.
4. Testabilidade e observabilidade.
5. Manutenção e extensibilidade.
6. Performance (sem sacrificar legibilidade sem evidência de gargalo).

## Stack base
- Language/runtime: Python 3.x
- Ambiente virtual: `.venv` (local, na raiz do projeto)
- Package manager: pip (`requirements.txt`) ou `pyproject.toml` como fonte central
- Data stack: pandas, numpy, pyarrow/parquet
- Test framework: pytest
- Lint/format: ruff
- Tipagem: pyright/pylance

## Diretrizes de arquitetura
- Separar claramente camadas:
  - `data/`: ingestão, validação e normalização
  - `features/`: engenharia de atributos
  - `signals/`: regras e modelos de sinal
  - `portfolio/`: sizing, risco e restrições
  - `execution/`: simulação de execução e custos
  - `backtest/`: motor de simulação e métricas
  - `reporting/`: relatórios e artefatos
  - `validation/`: walk-forward, OOS, robustez, reality check
- Lógica stateless e transformações puras devem ser funções.
- Classes devem existir quando agregam invariantes de domínio (ex.: `PortfolioState`, `RiskLimits`).
- Evitar espalhar regra de negócio entre módulos.

## Regras operacionais
- Toda mudança relevante deve vir com teste.
- Sempre rodar testes após mudanças.
- Se testes falharem, corrigir antes de finalizar.
- Mudanças devem ser mínimas, localizadas e justificáveis.
- Não modificar arquivos fora do escopo solicitado.

## Dados e contratos
- Nunca misturar dados raw e tratados no mesmo diretório.
- Dataset versionado e rastreável (origem, data de extração, timezone, hash/checksum quando aplicável).
- Garantir timezone explícito (UTC por padrão) e calendário de mercado definido.
- Validar schema de entrada/saída nos limites do sistema.
- Não usar nomes ambíguos para colunas (ex.: preferir `close_price` a `close` quando necessário).

## Regras de backtest
- Proibir look-ahead bias e data leakage.
- Aplicar custos de transação, slippage e latência de forma explícita (`CostsConfig`).
- Diferenciar claramente:
  - `in_sample`
  - `validation`
  - `out_of_sample`
- Registrar seed aleatória e configuração completa de experimento.
- Métricas mínimas de avaliação:
  - retorno acumulado/anualizado
  - volatilidade anualizada
  - sharpe e sortino
  - max drawdown e tempo de recuperação
  - turnover e exposição
  - distribuição dos trades (MFE/MAE, piores sequências, concentração)
- Benchmark obrigatório: toda estratégia deve ser comparada com Buy & Hold e MA50/200 via `reporting/benchmark.py`. Se não bater ambos em retorno e Sharpe, não tem edge.

## Segurança
- Nunca commitar segredos (`.env`, chaves de API, credenciais de broker).
- Nunca logar dados sensíveis.
- Sanitizar payloads de logs e mensagens de erro.

## Logging e erros
- Usar `logging` (evitar `print`).
- Falhas devem ser explícitas e diagnósticas.
- Nunca falhar silenciosamente.
- Mensagens de erro devem indicar contexto operacional (módulo, ativo, intervalo, execução).

## Estado do Projeto: PESQUISA CONGELADA

A estrategia de momentum cross-sectional esta validada e CONGELADA (Jul/2026):

- **Sem novas pesquisas de sinal**. Nenhuma modificacao na estrategia de momentum.
- **Parametros finais**: n_long=15, lookback=126d, hold=3m, sector_max=4, stop_loss=0.25, liquidity_filter=0.20
- **Foco atual**: Forward test (paper trading), dashboard, monitoramento, execucao real futura.
- **Regra critica**: Backtest e forward test DEVEM usar as mesmas constantes/funcoes compartilhadas (`src/backtest/momentum_portfolio.py`).

## Definition of Done
- Código executa sem erros.
- Testes passam.
- Lint (`ruff`) passa.
- Não há mudanças desnecessárias.
- Resultados de backtest permanecem reprodutíveis.

