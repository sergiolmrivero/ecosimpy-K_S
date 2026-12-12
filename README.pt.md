# Modelo "Schumpeter meeting Keynes" (K+S) em EcoSimpy

[English](README.md) | **Português**

[![Repository](https://img.shields.io/badge/GitHub-ecosimpy--K__S-181717?logo=github)](https://github.com/sergiolmrivero/ecosimpy-K_S)
[![Release](https://img.shields.io/github/v/release/sergiolmrivero/ecosimpy-K_S)](https://github.com/sergiolmrivero/ecosimpy-K_S/releases/latest)
![Python](https://img.shields.io/badge/python-%3E%3D3.13-blue?logo=python&logoColor=white)
[![License](https://img.shields.io/badge/license-GPL--3.0-green)](LICENSE)

**Bibliotecas:**
[![EcoSimpy](https://img.shields.io/pypi/v/EcoSimpy?label=EcoSimpy&color=2E7D32)](https://pypi.org/project/EcoSimpy/)
[![NumPy](https://img.shields.io/badge/NumPy-013243?logo=numpy&logoColor=white)](https://numpy.org/)
[![pandas](https://img.shields.io/badge/pandas-150458?logo=pandas&logoColor=white)](https://pandas.pydata.org/)
[![PyArrow](https://img.shields.io/badge/PyArrow-D22128?logo=apache&logoColor=white)](https://arrow.apache.org/docs/python/)
[![Matplotlib](https://img.shields.io/badge/Matplotlib-11557C)](https://matplotlib.org/)
[![SciPy](https://img.shields.io/badge/SciPy-8CAAE6?logo=scipy&logoColor=white)](https://scipy.org/)
[![Jupyter](https://img.shields.io/badge/Jupyter-F37626?logo=jupyter&logoColor=white)](https://jupyter.org/)

Implementação baseada em agentes, com consistência estoque-fluxo, do modelo de

> Dosi, G., Fagiolo, G. e Roventini, A. (2010). Schumpeter meeting Keynes: A
> policy-friendly model of endogenous growth and business cycles. *Journal of
> Economic Dynamics and Control*, 34, 1748–1767.

A arquitetura segue o modelo benchmark
[ecosimpy-benchmark](https://github.com/sergiolmrivero/ecosimpy-benchmark):
agentes em `agents/`, mercados e contas nacionais como *spaces* em `spaces/`,
modelo em `models/model.json`, cenários e valores iniciais em dois arquivos
de cenários (gerados por `calibration/calibration.py`) e
observações em arquivos parquet em `runs/`.

## Repositório e instalação

Código-fonte: <https://github.com/sergiolmrivero/ecosimpy-K_S>

```bash
git clone https://github.com/sergiolmrivero/ecosimpy-K_S.git
cd ecosimpy-K_S
pip install -r requirements.txt
```

## Como executar

```bash
python run_model.py                         # os dois regimes, arquivos como estão
python run_model.py --regime normal         # só scenarios/scenarios.json
python run_model.py --regime schumpeterian  # só scenarios/scenarios_schumpeterian.json
python run_model.py --calibrate             # regera os dois arquivos (600 períodos, 4 runs)
python run_model.py --calibrate --steps 300 --runs 8
python run_model.py --calibrate --regime schumpeterian --set g_gov=0.15
python run_model.py --calibrate --set tr=0.2 phi=0.6  # experimentos de política
python run_model.py --parallel 1 --no-plots
```

Ou pelo notebook [ks_model.ipynb](ks_model.ipynb) (em inglês, no formato do
`benchmark.ipynb`): calibração, execução, verificações de consistência,
estatísticas de validação, gráficos de agregados, agentes e mercados,
balanço e matriz de fluxos (primeiro e último período) e distribuições
micro (tamanho e crescimento das firmas).

### Regimes e arquivos de cenários

| Regime | Arquivo | Cenário | Parâmetros |
|---|---|---|---|
| normal | `scenarios/scenarios.json` | `Benchmark` | Tabela 1 (tr = 0,10, φ = 0,40), `g_gov` = 0 |
| schumpeteriano | `scenarios/scenarios_schumpeterian.json` | `Schumpeterian` | tr = φ = 0, `g_gov` = 0,10 |

**Gasto público autônomo** (extensão; não existe no artigo): na fase de
gastos o governo compra bens de consumo no valor de G = `g_gov` · w · L^S
(uma fração da massa salarial de pleno emprego, indexada ao salário). A
compra passa pelo mesmo mercado de bens de consumo das famílias (mesma
regra de repartição entre firmas e mesmo racionamento quando falta
estoque), e é financiada pela conta do governo no sistema financeiro. Na
matriz de fluxos ela aparece na linha "Government spending" (governo → firmas
CG, conta corrente), e a identidade passa a ser Y = C + G + I + ΔN. O
estado inicial estacionário inclui G:
Q = (φ + g_gov) L^S / ((1 + μ)/A − (1 − φ) λ).

`run_model.py` (1) grava em `config.json` os caminhos absolutos desta pasta,
(2) opcionalmente recalibra, (3) executa a simulação de cada regime (runs
em paralelo, `parallel_runs` de `model.json`), (4) salva as médias em
`results/<regime>/*.csv`,
(5) imprime as verificações de consistência, as estatísticas de validação
das Tabelas 2–3 do artigo, o balanço e a matriz de fluxos, e (6) salva os
gráficos em `results/macro_<cenário>.png`. Com 600 períodos e 4 runs leva
cerca de 30 s (os dois regimes).

Requisitos: Python ≥ 3.13, [EcoSimpy](https://github.com/sergiolmrivero/EcoSimpy), numpy, pandas, pyarrow, matplotlib, scipy (e Jupyter para o notebook).

## Estrutura

```
ecosimpy-K_S/
├── run_model.py              execução do modelo (script principal)
├── requirements.txt          dependências (pip install -r requirements.txt)
├── ks_model.ipynb            notebook: execução e análise
├── config.json               caminhos (reescrito por run_model.py)
├── models/model.json         agentes, espaços e agenda (EventSchedule)
├── scenarios/scenarios.json  regime normal: parâmetros, valores iniciais, variáveis observadas
├── scenarios/scenarios_schumpeterian.json  regime schumpeteriano (tr = φ = 0, gasto público)
├── calibration/calibration.py  Tabela 1 + estado inicial estacionário
├── agents/
│   ├── equations.py          equações do artigo (funções puras, numeradas)
│   ├── agents.py             EconomicAgent (EventAgent, depósitos, pagamentos)
│   ├── firm.py               finanças, saída e entrada (comum às firmas)
│   ├── kgfirm.py             firma de bens de capital
│   ├── cgfirm.py             firma de bens de consumo
│   ├── capital.py            vintages de máquinas, brochuras, pedidos
│   ├── household.py          trabalhadores/consumidores
│   └── government.py         setor público
├── spaces/
│   ├── phases.py             sequência de eventos de cada período
│   ├── market.py             mercados de trabalho, capital, consumo e crédito
│   ├── accounts.py           contas nacionais (BS e TFM) e agregados macro
│   └── accounting_scheme.py  linhas e colunas das matrizes contábeis
├── utils/ks_utils.py         saídas, filtro passa-banda, validação, tabelas, gráficos
├── runs/                     parquet dos observadores
├── results/                  csv e figuras
└── papers/                   artigo e resumo em LaTeX
```

## Agentes e mercados

| Agente | Nº | Arquivo | Comportamento |
|---|---:|---|---|
| KGFirm | F1 = 50 | `kgfirm.py` | P&D (ν S), inovação e imitação, escolha da máquina (6), preço com markup fixo (1)–(2), brochuras, produção sob encomenda |
| CGFirm | F2 = 200 | `cgfirm.py` | Expectativa adaptativa (7), produção e estoques (8), investimento de expansão (9) e reposição (10), escolha de fornecedor, financiamento, markup variável (11) |
| Household | 500 | `household.py` | Cada agente é um grupo de L^S/500 trabalhadores; recebe salário ou seguro-desemprego e consome a renda (15) |
| Government | 1 | `government.py` | Imposto sobre lucros (tr), seguro-desemprego (φw), gasto autônomo G = g_gov w L^S, aporte às entrantes, recebe liquidações e lucros do sistema financeiro |

| Espaço | Classe | Papel |
|---|---|---|
| Labor_Market | `LaborMarket` | salário (14); L = min(L^D, L^S) com racionamento proporcional; paga salários e seguro |
| Capital_Market | `CapitalMarket` | brochuras (clientes históricos + γ·HC novos), pedidos, entrega no fim do período, entrada de firmas KG |
| Consumption_Market | `ConsumptionMarket` | competitividade (12), participações (13), demanda D_j = C f_j / p_j, vendas, entrada de firmas CG |
| Credit_Market | `CreditMarket` | sistema financeiro passivo: empréstimos (Deb ≤ Λ S), juros r, baixas, lucros para o governo |
| National_Accounts | `NationalAccounts` | balanço e matriz de fluxos de cada período, verificações SFC |
| Macro | `MacroEconomy` | agregados (soma das variáveis micro) e identidade das contas nacionais |

## Sequência de eventos (`spaces/phases.py`)

O modelo usa o `EventSchedule` do EcoSimpy sem *ticks*: cada agente e cada
mercado agenda, em cada período, um evento por fase; as fases seguem a
prioridade abaixo e os agentes de uma mesma fase agem em ordem aleatória
(`tie_break: random`). Isso reproduz a sequência da seção 2.1 do artigo:

| Prioridade | Fase | Etapa do artigo |
|---:|---|---|
| 0 | salário (14), abertura do período | — |
| 10 | KG: P&D, inovação, imitação, máquina (3)–(6) | 1 |
| 20 | KG: brochuras | 2 |
| 30 | CG: demanda esperada, produção, investimento, fornecedor, financiamento, preço; pedidos | 3 |
| 35 | Mercado de capital: pedidos às firmas KG | 3 |
| 40–45 | Demanda de trabalho; mercado de trabalho | 4 |
| 50 | Produção | 4 |
| 55–60 | Consumo (15) e gasto público; mercado de bens de consumo (12)–(13) | 5 |
| 65 | Entrega e pagamento das máquinas (usadas a partir de t+1) | 7 |
| 70 | Lucros, juros, impostos, dívida | — |
| 80–85 | Saída e entrada | 6 |
| 90–95 | Estatísticas, agregados, fechamento das contas | — |

## Equações → código

| Equação do artigo | Função |
|---|---|
| (1)–(2) custo e preço da máquina | `equations.kg_unit_cost`, `kg_price` |
| c(A, t) = w/A | `equations.machine_unit_cost` |
| (3) RD = ν S(t−1); IN, IM | `equations.rd_expenditure`, `rd_split` |
| (4)–(5) probabilidades de inovação/imitação | `equations.access_probability` |
| A^in, B^in com Beta(α1, β1) em [x̲1, x̄1] | `equations.innovation` |
| imitação por proximidade tecnológica | `equations.imitation_weights` |
| (6) escolha da máquina | `equations.best_technology` |
| (7)–(8) demanda esperada, produção, estoques | `equations.expected_demand`, `desired_production` |
| (9) investimento de expansão | `equations.desired_capital`, `expansion_investment` |
| (10) reposição por payback | `equations.is_replaced` |
| (11) preço, markup | `equations.cg_price`, `markup` |
| (12) competitividade e média | `equations.competitiveness`, `average_competitiveness` |
| (13) replicador | `equations.replicator` |
| lucros e ativos líquidos | `equations.cg_profits`, `liquid_assets` |
| L = min(L^D, L^S) | `equations.employment` |
| (14) salário | `equations.wage` |
| (15) consumo, w^u = φw | `equations.consumption`, `unemployment_benefit` |
| ΣQ_i + ΣQ_j = C + G + I + ΔN | `MacroEconomy.statistics` (`identity_gap`) |

## Consistência estoque-fluxo

O artigo não tem banco. Para fechar o modelo, depósitos (ativos líquidos NW
das firmas e dinheiro das famílias), empréstimos (Deb) e a conta do governo
ficam num **sistema financeiro passivo** (`Credit_Market`, setor `fin`): ele
empresta quando os ativos líquidos não bastam, cobra r, dá baixa nos
empréstimos das firmas que saem e transfere seu resultado ao governo, de modo
que seu patrimônio líquido é sempre zero. Toda transferência de moeda entre
agentes passa por `pay_to`/`transfer` e é registrada no razão de
`National_Accounts`.

Setores: famílias (hh), firmas CG e KG (conta corrente CA e de capital KA),
governo (gov) e sistema financeiro (fin). Linhas da matriz de fluxos:
consumo, gasto público, investimento, variação de estoques, salários, seguro-desemprego,
impostos, juros, lucros do sistema financeiro, lucros (retidos — o modelo não
tem dividendos), aporte às entrantes, liquidação das que saem, baixas de
empréstimos e as variações de depósitos, empréstimos e conta do governo.

Verificações calculadas em cada período (observadas em `National_Accounts`):
`tfm_row_gap`, `tfm_column_gap` (todo fluxo de um setor corresponde a uma
variação de seus estoques) e `bs_gap` (patrimônio do sistema financeiro).
Na execução padrão todas ficam abaixo de 1e-13 do PIB, e a identidade
Y = C + G + I + ΔN abaixo de 1e-15 — isto é, erro de arredondamento.

As máquinas (a custo histórico) e os estoques (a custo unitário) são o
patrimônio líquido da economia. A destruição de capital e estoques das firmas
que saem, as máquinas das entrantes e o sucateamento são variações de volume
(não são transações) e por isso não entram na matriz de fluxos.

## Escolhas de implementação (lacunas do artigo)

O artigo não especifica vários detalhes. As escolhas abaixo estão nos
parâmetros "implementation" de `calibration/calibration.py` e podem ser
alteradas com `--set`:

| Tema | Escolha |
|---|---|
| L^S, valores iniciais | L^S = 250 000; w = A = B = 1; markup inicial μ0 = 0,20; firmas iguais no estado estacionário sem progresso técnico (ver docstring de `calibration.py`) |
| Máquinas | 1 máquina = 1 unidade de produto por período; vintages com idade 1…η no início |
| Esforço de P&D em (4)–(5) | medido em pesquisadores (RD/w), pois "R&D expenditures are employed to hire researchers paying the market wage" |
| Competitividade (12) | preço relativo ao preço médio e demanda não atendida como fração da demanda; o replicador (13) divide por \|Ē\| (com E < 0, a divisão por Ē inverteria a seleção) |
| Salário (14) | multiplicativo: w(t) = w(t−1)(1 + ψ1 ΔAB/AB + ψ2 Δcpi/cpi + ψ3 ΔU/U); o "+" impresso no artigo (e no `.tex`) é um erro tipográfico; AB = produto/emprego do setor de consumo |
| Capital desejado | K^d = Q^d / u_d (u_d = 1); expansão limitada a 25% de K por período (nota 12) |
| Consumo | orçamento = renda do período (eq. 15); o que não é comprado por racionamento fica como poupança involuntária (`c_wealth` = 0) |
| Financiamento | produção primeiro, depois expansão, depois reposição (nota 16); as firmas mantêm um colchão de liquidez igual à folha salarial e usam o resto dos depósitos para amortizar a dívida; firmas KG podem tomar crédito contra a carteira de pedidos |
| Saída | firma CG: participação < 1e-4 (após 4 períodos de vida) ou insolvência (pagamentos além de Λ S(t−1)); firma KG: insolvência ou participação < 1e-4 por 20 períodos consecutivos |
| Entrada | número de firmas fixo: o mesmo agente recomeça como entrante (nova `generation`), com ativos líquidos pagos pelo governo; KG: tecnologia = fronteira × (1 + x), x ~ Beta(2,4) no suporte da inovação; CG: capital = média × U(φ1, φ2) com a melhor máquina de uma amostra de fornecedores, participação 1/F2 |
| Famílias | 500 agentes, cada um um grupo de trabalhadores contratados em ordem aleatória |

## Resultados (cenário Benchmark, 4 runs × 600 períodos, descartando os 100 primeiros)

| Estatística | Modelo | Artigo |
|---|---:|---:|
| crescimento médio de Y | 0,0285 | 0,0254 |
| crescimento médio de C | 0,0285 | 0,0252 |
| crescimento médio de I | 0,0319 | 0,0275 |
| desvio-padrão de Y (Bpf) | 0,125 | 0,081 |
| dp relativo de C | 0,73 | 0,84 |
| dp relativo de I | 29,6 | 5,79 |
| correlação com Y: emprego | 0,87 | 0,67 |
| correlação com Y: desemprego | −0,87 | −0,66 |
| correlação com Y: produtividade | 0,65 | 0,77 |
| correlação com Y: preços | −0,59 | −0,16 |
| correlação com Y: inflação | 0,35 | 0,40 |
| correlação com Y: markup | 0,25 | −0,20 |

O modelo reproduz o crescimento endógeno auto-sustentado (com a mesma taxa
de Y, C e I), ciclos endógenos, consumo menos volátil que o produto,
emprego pró-cíclico, desemprego anticíclico, produtividade pró-cíclica,
preços anticíclicos e inflação pró-cíclica.

**Diferenças conhecidas:**

- As flutuações são mais fortes que no artigo, principalmente as do
  investimento: o investimento agregado chega perto de zero nas recessões
  (acelerador puro com expectativas D^e = D(t−1) e reposição concentrada
  quando um fornecedor dá um salto tecnológico), o que infla o desvio-padrão
  do log do investimento filtrado. O desemprego oscila entre 0 e ~40%
  (média 17%).
- O markup médio é levemente pró-cíclico (artigo: anticíclico).
- A taxa de crescimento é sensível à regra de saída das firmas KG
  (`kg_exit_periods`): entrantes desenhadas a partir da fronteira às vezes a
  ultrapassam, então mais rotatividade acelera o progresso técnico (8
  períodos: ~3,8%; 20: ~2,9%; 40: ~1,7%).
- Regime schumpeteriano sem nenhuma demanda autônoma (tr = φ = 0,
  `g_gov` = 0): a economia colapsa para produção zero em poucos períodos,
  porque produção zero é um estado absorvente (D^e = 0 ⇒ Q^d = 0). Usar a
  poupança das famílias (`c_wealth` > 0) não resolve: sem racionamento os
  depósitos das famílias são ≈ 0. Por isso o arquivo do regime
  schumpeteriano inclui o gasto público autônomo (`g_gov` = 0,10).

**Regime schumpeteriano com gasto público autônomo** (600 períodos, 4 runs,
estatísticas após 100 períodos), comparado com o normal:

| Estatística | Normal | Schumpeteriano |
|---|---|---|
| crescimento médio Y | 0,0285 | 0,0263 |
| desvio-padrão Y (filtrado) | 0,12 | 0,45 |
| desvio-padrão relativo C | 0,73 | 1,00 |
| correlação com Y: emprego | 0,87 | 0,98 |
| desemprego médio | 0,17 | 0,25 |
| dívida das firmas / PIB | 2,0 | 5,5 |
| G / PIB médio | 0 | 0,12–0,16 (até 0,66 nas recessões) |

Com G a economia não colapsa e continua crescendo (o crescimento depende do
progresso técnico do setor KG), mas os ciclos ficam cerca de quatro vezes
mais fortes. O consumo passa a ser tão volátil quanto o produto, já que a
renda das famílias é só salário, e o desemprego chega a ~88% nas recessões
profundas. Isso vai na direção da conclusão do artigo: os estabilizadores
automáticos (seguro-desemprego e impostos) reduzem a volatilidade e o
desemprego.

## Saídas

| Arquivo | Conteúdo |
|---|---|
| `runs/*_<Agente>_obs1_*.parquet` | uma linha por agente, cenário, run e período |
| `runs/*_<Espaço>_obs1_*.parquet` | variáveis dos mercados, contas nacionais (`bs__*`, `tfm__*`) e agregados (`Macro`) |
| `results/<regime>/macro.csv`, `results/<regime>/<espaço>.csv` | séries dos espaços |
| `results/<regime>/<agente>_means.csv` | médias entre agentes por cenário, run e período |
| `results/macro_<cenário>.png` | gráficos macro |

As variáveis observadas são as marcadas com `"observed": true` nos arquivos
de cenários (geradas por `calibration.py`).

## Licença

GPL-3.0 — veja [LICENSE](LICENSE).
