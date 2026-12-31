# Changelog

Todas as mudanças relevantes do projeto **BM Plans** estão documentadas neste arquivo.

## [0.2.0] - 2026-12-31

### Adicionado
- **Validação de NCM via Tabela IBPT (`T-015`)**:
  - Incorporação da tabela `TabelaIBPTaxPE26.2.D.csv` em `bm_plans/validacao/tabelas/` (empacotada no executável via PyInstaller).
  - Tratamento automático de zeros à esquerda ocultos (`zfill(8)`) antes da consulta na tabela IBPT e sinalização explícita de **NCM inválido** (não encontrado) e **NCM expirado** (vigência encerrada em relação à data de referência).
- **Validação e Tratamento de `ICMSVENDA` e `ALIQECF` (`T-015`)**:
  - Detecção explícita de valores convertidos para data pelo Excel (ex.: `2026-05-20 0:00:00`) e restrição ao formato numérico decimal válido entre `0.00` e `100.00`.
  - Normalização decimal segura de `ICMSVENDA` em lote quando o texto já representa uma alíquota válida.
- **Relatório de Inconsistências Pós-Validação (`T-015`)**:
  - Nova exportação CSV dedicada (`exportar_relatorio_inconsistencias_csv`) com as colunas `ID`, `CÓDIGO`, `PRODUTO` e `INCONSISTÊNCIA LOCALIZADA`, acessível diretamente na tela principal e no menu `Arquivo`.
- **Janela de Configurações e Cores nos Cards (`T-015`)**:
  - Nova janela modal **Configurações** (menu superior e botão dedicado) para gerenciar todos os parâmetros de correção em lote.
  - Cores dinâmicas nos visores numéricos dos cards (**Estruturais**, **Fiscais**, **Tributários** e **Visão Geral**) conforme categoria e severidade (erros, alertas ou zero inconsistências).

### Corrigido
- **Preenchimento Automático de CFOP via CSOSN (`T-015`)**:
  - Correção da lógica R-006 em lote para preencher automaticamente `CFOPEI`, `CFOPEE`, `CFOPSI` e `CFOPSE` vazios a partir do `CSOSN` (ex.: `102` -> `1102;2102;5102;6102`, `500` -> `1403;2403;5405;6403`), inclusive utilizando os códigos recém-corrigidos com zeros à esquerda e fallback de `CSOSN` quando `CST` estiver vazio.
- **Layout da Tela Principal sem Scroll (`T-015`)**:
  - Reorganização compacta da interface gráfica para eliminar o scroll vertical na janela principal em monitores de resolução menor, mantendo rolagem apenas nas tabelas de dados.
- **Formatação Decimal no DATACASH (`T-014`)**:
  - Exportação de alíquotas `PISCREDITO`, `COFINSCREDITO`, `PISDEBITO` e `COFINSDEBITO` com vírgula decimal (`,`) também no layout **DATACASH**.

## [0.1.0] - 2026-12-30

Reconstrução completa do projeto em arquitetura Python em camadas (`importacao -> normalizacao -> validacao -> correcao -> relatorio / interface`), com regras fiscais versionadas por vigência (`v2026.5`) e cobertura completa de testes automatizados.

### Adicionado
- **Arquitetura, Importação e Normalização (`T-001`, `T-002`)**:
  - Modelo canônico único (`RegistroFiscalCanonico`) para uniformizar os layouts **BMWEB** e **DATACASH**.
  - Detector automático de layout CSV, leitor seguro com suporte a UTF-8 (com/sem BOM) e Latin-1, preservação de códigos numéricos como texto (zeros à esquerda) e aritmética decimal exata (`Decimal`).
- **Motor de Validação Fiscal e Relatório CSV (`T-003`)**:
  - Catálogo fiscal versionado por vigência (`bm_plans/validacao/tabelas/2026.json`).
  - Implementação das regras **R-001** (NCM/CEST), **R-002** (Origem/CST ICMS/CSOSN por CRT), **R-003** (CFOP por direção/destino), **R-004** (CST PIS/COFINS, alíquotas e `NATRECEITAPISCOFINS`) e **R-005** (`cClassTrib` IBS/CBS).
  - Exportação determinística de relatório de inconsistências em `.csv` com neutralização contra injeção de fórmulas (`=`, `+`, `-`, `@`).
- **Correção em Lote (R-006) e Interface Gráfica (`T-007`)**:
  - Regra **R-006** com matriz padrão de CFOPs (Tributação Normal e ICMS-ST) e proteção de operações específicas (produção própria, ativo imobilizado, devoluções, bonificações).
  - Comparação estrutural entre planilha modelo e planilha do cliente.
  - Exportação da planilha corrigida em `.csv` mantendo formatação com vírgula decimal nas alíquotas de PIS/COFINS no layout **BMWEB**.
  - Interface gráfica local clean (Tkinter/ttk, azul e branco) com ícone gerado da logo da empresa, cards de resumo categorizado (**Estruturais**, **Fiscais** e **Tributários**), filtros e pré-visualização de alterações em lote.
- **Preenchimento Automático de Alíquotas PIS/COFINS em Lote (`T-009`)**:
  - Nova opção `preencher_aliquotas_pis_cofins` na correção em lote (GUI e CLI `--preencher-aliquotas-pis-cofins`) para preencher `PISDEBITO`, `COFINSDEBITO`, `PISCREDITO` e `COFINSCREDITO` conforme CRT 1/2, CRT 3 Lucro Presumido e CRT 3 Lucro Real quando o CST for compatível.

### Alterado
- **Validação Estrutural de NCM e CEST (`T-004`)**:
  - **R-001** ajustada para validar estrutura (tamanho exato, preenchimento apenas com zeros e NCM ausente) sem depender de tabelas externas de NCM/CEST.
- **Alinhamento Oficial R-002 e R-005 (`T-005`)**:
  - **R-002** conferida com a tabela oficial de Origem (`0` a `7`), CST ICMS e CSOSN.
  - **R-005** atualizada com o mapeamento completo da tabela oficial `CCLASSTRIB_NFCE.json` (NT 2025.002).
- **Separação de CRT 3, Uso e Consumo (`556`) e Zeros à Esquerda (`T-008`)**:
  - Separação explícita de **CRT 3** em **Lucro Presumido** (`0,65%/3,00%`) e **Lucro Real** (`1,65%/7,60%`) na interface, CLI (`--regime-normal`) e regra **R-004**.
  - Inclusão do sufixo `556` (uso e consumo: `1556`, `2556`) nos CFOPs específicos preservados na **R-006**.
  - Preenchimento estrutural de zeros à esquerda em lote para `CODIGONCM` (8), `CEST` (7), `CST` (2 no BMWEB / 3 no DATACASH) e CSTs de PIS/COFINS (2).
  - Adição de textos explicativos nas opções de correção em lote da interface.
