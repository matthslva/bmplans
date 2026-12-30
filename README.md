# BM Plans

Validador e corretor local em Python para planilhas `.csv` de classificação fiscal brasileira, com detecção automática dos layouts **BMWEB** e **DATACASH**, validação determinística por **CRT (1, 2 e 3)** e interface gráfica desktop em azul e branco.

---

## Principais recursos

- **Importação segura e detecção automática**: identifica automaticamente os layouts **BMWEB** e **DATACASH**, suportando codificações UTF-8 (com/sem BOM) e Latin-1, sem nunca alterar a planilha original.
- **Validação fiscal determinística por vigência (`v2026.5`)**:
  - **R-001**: Validação estrutural de `NCM` (8 dígitos) e `CEST` (7 dígitos).
  - **R-002**: Validação de Origem (`0` a `7`), `CST ICMS` e `CSOSN` conforme o **CRT**.
  - **R-003**: Coerência de `CFOP` por direção e destino (`1xxx`, `2xxx`, `5xxx`, `6xxx`).
  - **R-004**: Validação de `CST PIS/COFINS`, alíquotas por regime (**CRT 1/2**, **CRT 3 Lucro Presumido** `0,65%/3,00%`, **CRT 3 Lucro Real** `1,65%/7,60%`) e `NATRECEITAPISCOFINS` (DATACASH).
  - **R-005**: Validação de `cClassTrib` (IBS/CBS — Reforma Tributária, NT 2025.002).
  - **R-006**: Verificação da matriz padrão de CFOPs por CST/CSOSN e CRT, preservando operações específicas (produção própria, ativo imobilizado, uso e consumo `1556`/`2556`, devoluções e bonificações).
- **Correção em lote auditável**:
  - Aplicação da matriz padrão de CFOPs (**R-006**) com proteção opcional para operações específicas e suporte ao CFOP `6404` em ST interestadual.
  - Preenchimento estrutural de zeros à esquerda em códigos curtos (`NCM`, `CEST`, `CST` e `CST PIS/COFINS`).
  - Preenchimento automático de alíquotas de PIS/COFINS (`PISDEBITO`, `COFINSDEBITO`, `PISCREDITO`, `COFINSCREDITO`) conforme CRT e CST (**R-004**).
  - Exportação da planilha corrigida em `.csv` com neutralização de fórmulas e vírgula decimal nas alíquotas de PIS/COFINS para o layout **BMWEB**.
- **Interface gráfica local (Tkinter/ttk)** e **CLI**: resumo categorizado de apontamentos (**Estruturais**, **Fiscais** e **Tributários**), comparação com planilha modelo, filtros, pré-visualização das correções e exportação de relatórios.

---

## Requisitos

- **Python 3.11+** (utiliza apenas a biblioteca padrão).
- `Pillow` *(opcional)*: usado apenas para exibir a logo no cabeçalho da janela.

---

## Como executar

### Interface gráfica

```powershell
python -m bm_plans
```

Ou explicitamente:

```powershell
python -m bm_plans --gui
```

### Linha de comando (CLI)

Validar uma planilha, gerar relatório de inconsistências e exportar a versão corrigida em lote:

```powershell
python -m bm_plans "caminho\para\planilha.csv" `
  --crt 3 `
  --regime-normal presumido `
  --data-referencia 30/12/2026 `
  --saida "relatorio.csv" `
  --corrigir-saida "planilha_corrigida.csv" `
  --preencher-aliquotas-pis-cofins
```

Opções principais:
- `--crt`: `1` (Simples Nacional), `2` (Simples Excesso de Sublimite) ou `3` (Regime Normal).
- `--regime-normal`: `presumido` (`0,65% / 3,00%`) ou `real` (`1,65% / 7,60%`) para CRT 3.
- `--data-referencia`: data de vigência das regras (`DD/MM/AAAA` ou `AAAA-MM-DD`).
- `--saida`: caminho do relatório `.csv` de apontamentos.
- `--corrigir-saida`: caminho da planilha `.csv` corrigida em lote.
- `--preencher-aliquotas-pis-cofins`: preenche automaticamente as alíquotas de PIS/COFINS na correção em lote.

---

## Testes automatizados

```powershell
python -m unittest discover -s tests -v
```

---

## Estrutura do projeto

```text
.
├── assets/                  # Ícone (.ico) e imagens da identidade visual
├── bm_plans/
│   ├── importacao/          # Leitura CSV segura e detecção de layout (BMWEB / DATACASH)
│   ├── normalizacao/        # Conversão determinística para o modelo canônico
│   ├── validacao/           # Motor fiscal (R-001 a R-006) e catálogo versionado (2026.json)
│   ├── correcao/            # Correção em lote, comparação com modelo e exportação CSV
│   ├── relatorio/           # Exportação de relatório de inconsistências (.csv)
│   ├── interface/           # Interface gráfica desktop (Tkinter/ttk)
│   ├── erros.py             # Exceções de domínio
│   ├── modelos.py           # Schema canônico único (RegistroFiscalCanonico)
│   └── __main__.py          # Ponto de entrada CLI / GUI
├── tests/                   # Suíte completa de testes automatizados (unittest)
├── CHANGELOG.md
├── pyproject.toml
└── README.md
```
