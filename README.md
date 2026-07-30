# BM Plans - Validador Fiscal

Um aplicativo desktop para validação fiscal construído com Python e [CustomTkinter](https://github.com/TomSchimansky/CustomTkinter). O sistema é responsável por ler arquivos fiscais, aplicar regras de validação e gerar relatórios com os resultados.

## 🚀 Funcionalidades
* **Leitura de Arquivos:** Processamento de arquivos fiscais (`leitor.py`).
* **Validação Fiscal:** Aplicação de regras de negócio customizadas para encontrar inconsistências (`regras.py`).
* **Relatórios:** Geração de relatórios detalhados com os erros ou sucessos encontrados (`relatorio.py`).
* **Interface Gráfica:** Interface moderna e amigável utilizando `customtkinter` (`main.py`).

## 📋 Pré-requisitos
* Python 3.8 ou superior
* Pip (gerenciador de pacotes do Python)

## 🛠️ Instalação

1. Clone o repositório ou baixe o código fonte:
```bash
git clone https://github.com/seu-usuario/validador-fiscal.git
cd validador-fiscal
```

2. (Opcional) Crie e ative um ambiente virtual (recomendado):
```bash
python -m venv venv
# No Windows:
venv\Scripts\activate
# No Linux/Mac:
source venv/bin/activate
```

3. Instale o projeto e suas dependências (`customtkinter`):
```bash
pip install .
```

## 💻 Como usar

Após instalar via pip, o script cria um comando executável. Você pode iniciar o aplicativo diretamente pelo terminal:

```bash
validador
```

Alternativamente, você pode executar o arquivo principal do Python:
```bash
python src/validador/main.py
```

## 📁 Estrutura do Projeto
```
BM Plans/
├── pyproject.toml         # Configurações do projeto e dependências
├── src/
│   └── validador/
│       ├── __init__.py
│       ├── leitor.py      # Módulo para leitura de dados
│       ├── regras.py      # Regras de validação
│       ├── relatorio.py   # Geração de relatórios
│       └── main.py        # Interface principal (CustomTkinter)
└── README.md
```

## 📄 Licença
Consulte o arquivo de licença, se aplicável, ou o autor para saber mais sobre as condições de uso.

## 👤 Autores
* Engenheiro Sênior - BM Plans
