# Contratos de Dados

> **Escopo deste projeto:** utilizamos **apenas** o timeframe **M5 (5 minutos)** do diretório `intraday/`.

## Origem dos dados
- Fonte primária: exportação do MetaTrader 5.
- Diretório: `C:\Users\mathe\Documents\GitHub\mt5\dataset\export_mt5`
- Esse diretório é atualizado externamente pelo MT5.
- Este projeto **apenas lê** os dados de lá — nunca escreve ou modifica o diretório de origem.

## Princípios
- Todo dataset deve ter origem, timestamp de extração e timezone explícitos.
- Não consumir dados sem validação de schema.
- Não permitir colunas “soltas” sem significado de negócio definido.

## Estrutura do diretório

```text
export_mt5/
├── avista/                        # Ações à vista — D1 (externo, multi-símbolo por arquivo)
│   └── D1/                        #   ~2400+ arquivos .parquet (um por ativo)
│       └── {SYMBOL}_D1_{INICIO}_{FIM}.parquet
├── bmf_cont/                      # Contratos futuros BMF — D1 (externo)
│   └── D1/                        #   66 arquivos .parquet
│       └── {SYMBOL}_D1_{INICIO}_{FIM}.parquet
├── indices/                       # Índices — D1 (externo)
│   └── D1/                        #   54 arquivos .parquet
│       └── {SYMBOL}_D1_{INICIO}_{FIM}.parquet
├── intraday/                      # Dados intradiários (todos os universos)
│   ├── avista/                    #   ~1593 ativos
│   │   ├── D1/  H1/  H4/  M1/  M5/  M15/
│   │   └── {SYMBOL}.parquet       #   Arquivos sem data no nome
│   ├── bmf_cont/                  #   66 contratos
│   │   └── D1/  H1/  H4/  M1/  M5/  M15/
│   └── indices/                   #   54 índices
│       └── D1/  H1/  H4/  M1/  M5/  M15/
├── inventory/                     # Inventário de arquivos (CSV)
│   └── mt5_inventory_{DATA}_{HORA}.csv
└── logs/                          # Logs do processo de exportação
    └── *.log
```

## Schemas

### External OHLCV (D1 — `avista/`, `bmf_cont/`, `indices/`)
Arquivos nomeados com período (`{SYMBOL}_D1_{INICIO}_{FIM}.parquet`).

| Coluna         | Tipo                        | Descrição                    |
|----------------|-----------------------------|------------------------------|
| `symbol`       | string                      | Código do ativo              |
| `description`  | string                      | Descrição do ativo           |
| `path`         | string                      | Caminho no MT5               |
| `time`         | datetime64[ns, UTC]         | Timestamp (index)            |
| `open`         | float64                     | Abertura                     |
| `high`         | float64                     | Máxima                       |
| `low`          | float64                     | Mínima                       |
| `close`        | float64                     | Fechamento                   |
| `tick_volume`  | uint64                      | Volume em ticks              |
| `spread`       | int32                       | Spread em pontos             |
| `real_volume`  | uint64                      | Volume real negociado        |

### Intraday OHLCV (todos os timeframes — `intraday/`)
Arquivos nomeados apenas com o símbolo (`{SYMBOL}.parquet`). Timezone no index.

| Coluna         | Tipo                        | Descrição                    |
|----------------|-----------------------------|------------------------------|
| `time`         | datetime64[ns, UTC] (index) | Timestamp                    |
| `Open`         | float64                     | Abertura                     |
| `High`         | float64                     | Máxima                       |
| `Low`          | float64                     | Mínima                       |
| `Close`        | float64                     | Fechamento                   |
| `Tick_volume`  | uint64                      | Volume em ticks              |

### Inventory (CSV)
| Coluna       | Descrição                              |
|--------------|----------------------------------------|
| `symbol`     | Código do ativo                        |
| `description`| Descrição                              |
| `path`       | Caminho no MT5                         |
| `exchange`   | Exchange                               |
| `universe`   | Universo (avista, bmf_cont, indices)   |
| `timeframe`  | Timeframe (D1, H1, M5, etc.)           |
| `rows`       | Número de linhas                        |
| `first_time` | Primeiro timestamp                      |
| `last_time`  | Último timestamp                        |
| `status`     | Status do dado                          |
| `file`       | Caminho relativo do arquivo            |

## Timeframe do projeto

**Apenas M5 (5 minutos).** Os demais timeframes existem no dataset, mas estão fora do escopo.

| Timeframe | Uso no projeto     | Fonte                          |
|-----------|--------------------|--------------------------------|
| M5        | **Principal**      | `intraday/{universo}/M5/`      |

## Regras de qualidade
- Sem timestamps duplicados por `symbol`.
- Sem lacunas não justificadas dentro do calendário da estratégia.
- Sem valores negativos para preços/volume (exceto casos explicitamente modelados).
- Tratamento explícito para splits/dividendos (quando aplicável).

## Versionamento e rastreabilidade
- Cada artefato derivado deve apontar para:
  - versão do dataset de entrada
  - hash/configuração de transformação
  - versão do código

