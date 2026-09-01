# Regras de Negócio e Validação - Classificação Fiscal

Este documento descreve as regras de negócio, regras fiscais e os critérios de validação aplicados às planilhas (`.csv`) de produtos.

## 1. Contexto da Aplicação

Aplicação destinada à validação de planilhas de classificação fiscal de produtos para a emissão de documentos fiscais (NFC-e e NF-e). O sistema analisa cada registro levando em consideração o **Código de Regime Tributário (CRT)** da empresa, aplicando as regras fiscais e de validação específicas correspondentes ao regime adotado.

## 2. Regras Fiscais Gerais

* **Validação Orientada ao CRT:** O comportamento de obrigatoriedade e validação de diversos campos depende do CRT definido (1 - Simples Nacional, 2 - Simples Nacional com excesso de sublimite, 3 - Regime Normal). 
* Todos os processos de verificação devem, impreterivelmente, consultar o CRT da operação antes de emitir erros ou avisos relacionados a impostos (ICMS, CST/CSOSN).

### Regras Globais
* Caso o **CCLASSTRIB** esteja preenchido em um produto, todos os demais campos deverão estar preenchidos. Gerar um log informando quais produtos não estão com todos os campos preenchidos.

### Regras Específicas por CRT

#### CRT 1 - Simples Nacional
* **Validação do CSOSN:** Validar se está preenchido, sua existência na tabela legal, tamanho do campo, e compatibilidade com o CFOP e CST existentes.
* Para **CRT = 1**, o CSOSN é o fator PRINCIPAL para determinar se os demais campos estão incorretos. Se o CSOSN for divergente do CST, a aplicação deve apenas **gerar um aviso**.
* **PIS e COFINS:** Não há necessidade de preenchimento. Caso estejam preenchidos, **zerar o campo** e gerar um log informando que o campo foi zerado.
* **ICMSVENDA:** Não há necessidade de preenchimento. **Zerar o campo** e gerar um log informando que o campo foi zerado.

## 3. Dicionário de Dados e Regras de Validação (Planilha `.csv`)

Abaixo estão descritos os campos mapeados na planilha e suas respectivas regras rígidas de formatação e preenchimento.

| Campo | Regras de Validação e Formatação |
| :--- | :--- |
| **ID** | Identificador do registro. |
| **CODIGO** | • Limite máximo: **14 caracteres**. |
| **NOME** | • Nome ou descrição do produto. |
| **CODIGONCM** | • Preenchimento **Obrigatório**. <br> • Limite máximo: **8 caracteres**. |
| **CEST** | • Limite máximo: **7 caracteres**. |
| **ORIGEM** | • Preenchimento **Obrigatório**. <br> • Limite máximo: **1 caractere** (ex: 0, 1, 2, etc). |
| **CST** | • Limite máximo: **2 caracteres**. <br> • **Obrigatório** se o **CRT for 3** (Regime Normal). |
| **CSOSN** | • Limite máximo: **3 caracteres**. <br> • **Obrigatório** se o **CRT for 1 ou 2** (Simples Nacional). |
| **ICMSVENDA** | • Se o **CRT for 3**, a validação depende do `CST` informado.<br> • Se `CST` for `00` ou `20`, validar o preenchimento.<br> • Para demais CSTs, gerar **avisos** de validação. |
| **CSTPISENTRADA** | • Limite máximo: **2 caracteres**. |
| **CSTPISSAIDA** | • Limite máximo: **2 caracteres**. |
| **CSTCOFINSENTRADA**| • Limite máximo: **2 caracteres**. |
| **CSTCOFINSSAIDA** | • Limite máximo: **2 caracteres**. |
| **CFOPEI** | • Limite máximo: **4 caracteres**. (CFOP Entrada Interna) |
| **CFOPEE** | • Limite máximo: **4 caracteres**. (CFOP Entrada Estadual/Externa) |
| **CFOPSI** | • Limite máximo: **4 caracteres**. (CFOP Saída Interna) |
| **CFOPSE** | • Limite máximo: **4 caracteres**. (CFOP Saída Estadual/Externa) |
| **GRUPO** | • Agrupamento mercadológico. |
| **FAMILIA** | • Família de produto. |
| **SECAO** | • Seção departamental do produto. |
| **PISCREDITO** | • Se preenchido, **substituir obrigatoriamente** a vírgula (`,`) por ponto (`.`). |
| **COFINSCREDITO** | • Se preenchido, **substituir obrigatoriamente** a vírgula (`,`) por ponto (`.`). |
| **PISDEBITO** | • Se preenchido, **substituir obrigatoriamente** a vírgula (`,`) por ponto (`.`). |
| **COFINSDEBITO** | • Se preenchido, **substituir obrigatoriamente** a vírgula (`,`) por ponto (`.`). |
| **CCLASSTRIB** | • Deve conter exatamente **6 caracteres**.<br> • Caso o valor possua menos caracteres, **preencher com zeros à esquerda** (ex: `123` vira `000123`).<br> • **Validação:** O código resultante deve ser validado para verificar se é um código válido existente na base de dados (arquivo `classificacao_tributaria.json`). |

## 4. Tabelas de Referência Fiscal

### Tabela de CST PIS e COFINS

| Código | Descrição |
| :---: | :--- |
| **1** | Operação Tributável com Alíquota Básica |
| **2** | Operação Tributável com Alíquota Diferenciada |
| **3** | Operação Tributável com Alíquota por Unidade de Medida de Produto |
| **4** | Operação Tributável Monofásica – Revenda a Alíquota Zero |
| **5** | Operação Tributável por Substituição Tributária |
| **6** | Operação Tributável a Alíquota Zero |
| **7** | Operação Isenta da Contribuição |
| **8** | Operação sem Incidência da Contribuição |
| **9** | Operação com Suspensão da Contribuição |
| **49** | Outras Operações de Saída |
| **50** | Operação com Direito a Crédito – Vinculada Exclusivamente a Receita Tributada no Mercado Interno |
| **51** | Operação com Direito a Crédito – Vinculada Exclusivamente a Receita Não-Tributada no Mercado Interno |
| **52** | Operação com Direito a Crédito – Vinculada Exclusivamente a Receita de Exportação |
| **53** | Operação com Direito a Crédito – Vinculada a Receitas Tributadas e Não-Tributadas no Mercado Interno |
| **54** | Operação com Direito a Crédito – Vinculada a Receitas Tributadas no Mercado Interno e de Exportação |
| **55** | Operação com Direito a Crédito – Vinculada a Receitas Não Tributadas no Mercado Interno e de Exportação |
| **56** | Operação com Direito a Crédito – Vinculada a Receitas Tributadas e Não-Tributadas no Mercado Interno e de Exportação |
| **60** | Crédito Presumido – Operação de Aquisição Vinculada Exclusivamente a Receita Tributada no Mercado Interno |
| **61** | Crédito Presumido – Operação de Aquisição Vinculada Exclusivamente a Receita Não-Tributada no Mercado Interno |
| **62** | Crédito Presumido – Operação de Aquisição Vinculada Exclusivamente a Receita de Exportação |
| **63** | Crédito Presumido – Operação de Aquisição Vinculada a Receitas Tributadas e Não-Tributadas no Mercado Interno |
| **64** | Crédito Presumido – Operação de Aquisição Vinculada a Receitas Tributadas no Mercado Interno e de Exportação |
| **65** | Crédito Presumido – Operação de Aquisição Vinculada a Receitas Não-Tributadas no Mercado Interno e de Exportação |
| **66** | Crédito Presumido – Operação de Aquisição Vinculada a Receitas Tributadas e Não-Tributadas no Mercado Interno e de Exportação |
| **67** | Crédito Presumido – Outras Operações |
| **70** | Operação de Aquisição sem Direito a Crédito |
| **71** | Operação de Aquisição com Isenção |
| **72** | Operação de Aquisição com Suspensão |
| **73** | Operação de Aquisição a Alíquota Zero |
| **74** | Operação de Aquisição sem Incidência da Contribuição |
| **75** | Operação de Aquisição por Substituição Tributária |
| **98** | Outras Operações de Entrada |
| **99** | Outras Operações |

### Tabela de ORIGEM

| Código | Descrição |
| :---: | :--- |
| **0** | Nacional, exceto as indicadas nos códigos 3, 4, 5 e 8 |
| **1** | Estrangeira – Importação direta, exceto a indicada no código 6 |
| **2** | Estrangeira – Adquirida no mercado interno, exceto a indicada no código 7 |
| **3** | Nacional, mercadoria ou bem com Conteúdo de Importação superior a 40% (quarenta por cento) e igual ou inferior a 70% (setenta por cento) |
| **4** | Nacional, cuja produção tenha sido feita em conformidade com os processos produtivos básicos de que tratam o Decreto-Lei nº 288/1967, e as Leis nºs 8.248/1991, 8.387/1991, 10.176/2001 e 11.484/2007 |
| **5** | Nacional, mercadoria ou bem com Conteúdo de Importação inferior ou igual a 40% |
| **6** | Estrangeira – Importação direta, sem similar nacional, constante em lista de Resolução Camex e gás natural |
| **7** | Estrangeira – Adquirida no mercado interno, sem similar nacional, constante em lista de Resolução Camex e gás natural |
| **8** | Nacional – Mercadoria ou bem com Conteúdo de Importação superior a 70% (setenta por cento) |

### Tabela de CST ICMS

| CST | Descrição |
| :---: | :--- |
| **00** | Tributada integralmente |
| **10** | Tributada e com cobrança do ICMS por substituição tributária |
| **20** | Com redução de base de cálculo |
| **30** | Isenta ou não tributada e com cobrança do ICMS por substituição tributária |
| **40** | Isenta |
| **41** | Não tributada |
| **50** | Suspensão |
| **51** | Diferimento |
| **60** | ICMS cobrado anteriormente por substituição tributária |
| **70** | Com redução de base de cálculo e cobrança do ICMS por substituição tributária |
| **90** | Outras |

**Tabela consolidada (Origem + CST)**

| Tributação pelo ICMS | Origem 0 | Origem 1 | Origem 2 | Origem 3 | Origem 4 | Origem 5 | Origem 6 | Origem 7 | Origem 8 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Tributada integralmente (00)** | 000 | 100 | 200 | 300 | 400 | 500 | 600 | 700 | 800 |
| **Tributada e cobr. ICMS ST (10)** | 010 | 110 | 210 | 310 | 410 | 510 | 610 | 710 | 810 |
| **Com redução base de cálculo (20)** | 020 | 120 | 220 | 320 | 420 | 520 | 620 | 720 | 820 |
| **Isenta/não trib. e cobr. ICMS ST (30)**| 030 | 130 | 230 | 330 | 430 | 530 | 630 | 730 | 830 |
| **Isenta (40)** | 040 | 140 | 240 | 340 | 440 | 540 | 640 | 740 | 840 |
| **Não tributada (41)** | 041 | 141 | 241 | 341 | 441 | 541 | 641 | 741 | 841 |
| **Suspensão (50)** | 050 | 150 | 250 | 350 | 450 | 550 | 650 | 750 | 850 |
| **Diferimento (51)** | 051 | 151 | 251 | 351 | 451 | 551 | 651 | 751 | 851 |
| **ICMS cobr. anteriorm. por ST (60)**| 060 | | 260 | 360 | 460 | 560 | | 760 | 860 |
| **Red. base cálc. e cobr. ICMS ST (70)**| 070 | | 270 | 370 | 470 | 570 | | 770 | 870 |
| **Outras (90)** | 090 | 190 | 290 | 390 | 490 | 590 | 690 | 790 | 890 |

### Tabela de CSOSN

| CSOSN | Descrição |
| :---: | :--- |
| **101** | **Tributada pelo Simples Nacional com permissão de crédito** <br> Classificam-se neste código as operações que permitem a indicação da alíquota do ICMS devido no Simples Nacional e o valor do crédito correspondente. |
| **102** | **Tributada pelo Simples Nacional sem permissão de crédito** <br> Classificam-se neste código as operações que não permitem a indicação da alíquota do ICMS devido pelo Simples Nacional e do valor do crédito, e não estejam abrangidas nas hipóteses dos códigos 103, 203, 300, 400, 500 e 900. |
| **103** | **Isenção do ICMS no Simples Nacional para faixa de receita bruta** <br> Classificam-se neste código as operações praticadas por optantes pelo Simples Nacional contemplados com isenção concedida para faixa de receita bruta nos termos da Lei Complementar nº 123, de 2006. |
| **201** | **Tributada pelo Simples Nacional com permissão de crédito e com cobrança do ICMS por substituição tributária** <br> Classificam-se neste código as operações que permitem a indicação da alíquota do ICMS devido pelo Simples Nacional e do valor do crédito, e com cobrança do ICMS por substituição tributária. |
| **202** | **Tributada pelo Simples Nacional sem permissão de crédito e com cobrança do ICMS por substituição tributária** <br> Classificam-se neste código as operações que não permitem a indicação da alíquota do ICMS devido pelo Simples Nacional e do valor do crédito, e não estejam abrangidas nas hipóteses dos códigos 103, 203, 300, 400, 500 e 900, e com cobrança do ICMS por substituição tributária. |
| **203** | **Isenção do ICMS no Simples Nacional para faixa de receita bruta e com cobrança do ICMS por substituição tributária** <br> Classificam-se neste código as operações praticadas por optantes pelo Simples Nacional contemplados com isenção para faixa de receita bruta nos termos da Lei Complementar nº 123, de 2006, e com cobrança do ICMS por substituição tributária. |
| **300** | **Imune** <br> Classificam-se neste código as operações praticadas por optantes pelo Simples Nacional contempladas com imunidade do ICMS. |
| **400** | **Não tributada pelo Simples Nacional** <br> Classificam-se neste código as operações praticadas por optantes pelo Simples Nacional não sujeitas à tributação pelo ICMS dentro do Simples Nacional. |
| **500** | **ICMS cobrado anteriormente por substituição tributária (substituído) ou por antecipação** <br> Classificam-se neste código as operações sujeitas exclusivamente ao regime de substituição tributária na condição de substituído tributário ou no caso de antecipações. |
| **900** | **Outros** |

> **Nota Explicativa:** O Código de Situação da Operação no Simples Nacional (CSOSN) será usado na Nota Fiscal Eletrônica exclusivamente quando o Código de Regime Tributário (CRT) for igual a “1”, e substituirá os códigos da Tabela B – Tributação pelo ICMS do Anexo Código de Situação Tributária (CST) do Convênio Sinief s/nº de 15.12.1970.

---
**Nota Final:** A estrutura da planilha deve respeitar exatamente o nome das colunas informadas (em caixa alta e sem espaços) para garantir o funcionamento correto da importação e análise da ferramenta.
