# Multi‑Agent Architecture for Code, Security & Log Analysis

Este repositório contém um protótipo de **arquitetura multiagentes** voltada para tarefas de engenharia de software: análise de **código**, **segurança** e **logs**. O orquestrador coordena três agentes especializados (CodeReviewAgent, SecurityReviewAgent e LogReviewAgent), executa prompts padronizados, agrega resultados em JSON/CSV e expõe uma interface Web simples para submissão de casos de teste.

> Principais tecnologias: Python, Flask, Google ADK (LlmAgent/Runner), LiteLLM (ou chamadas diretas), e integração com modelos locais (Ollama) ou de API (OpenAI, etc.).

---

## Sumário
- [Pré‑requisitos](#pré-requisitos)
- [Configuração do ambiente (venv)](#configuração-do-ambiente-venv)
- [Variáveis de ambiente (.env)](#variáveis-de-ambiente-env)
- [Instalação de dependências](#instalação-de-dependências)
- [Como executar](#como-executar)
- [Abrir a interface Web](#abrir-a-interface-web)
- [Estrutura do projeto](#estrutura-do-projeto)
- [Como usar a interface](#como-usar-a-interface)
- [Saídas e artefatos de execução](#saídas-e-artefatos-de-execução)
- [Modelos suportados (exemplos)](#modelos-suportados-exemplos)
- [Métricas e avaliação](#métricas-e-avaliação)
- [Solução de problemas](#solução-de-problemas)
- [Licença](#licença)

---

## Pré‑requisitos
- **Python 3.10+** (recomendado)
- **pip** atualizado
- Opcional para modelos locais: **Ollama** em execução
- Acesso a uma **API** de LLM (ex.: OpenAI) *ou* a um **endpoint local** compatível

---

## Configuração do ambiente (venv)
Crie e ative um ambiente virtual chamado `envi` (conforme solicitado):

```bash
# criar o ambiente virtual
python -m venv envi

# (Windows)
.envi\Scripts\activate

# (Linux/macOS)
source envi/bin/activate
```

> Sempre que for trabalhar no projeto, **ative o venv** antes de executar comandos.

---

## Variáveis de ambiente (.env)
Crie um arquivo **`.env`** na raiz do projeto com as chaves/URLs dos modelos que pretende usar. Exemplos:

```env
# OpenAI
openai_api_key=<SUA CHAVE OPEN API AQUI>

# Ollama (modelo local)
OLLAMA_API_BASE=http://localhost:11434
```

Dependendo da sua configuração, você pode incluir variáveis adicionais (ex.: `OPENAI_BASE_URL`, `LITELLM_API_BASE`, etc.). Mantivemos aqui o mínimo necessário conforme solicitado.

> **Importante:** nunca faça commit do `.env` com chaves reais.

---

## Instalação de dependências
Com o venv **ativado**, instale os pacotes:

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

---

## Como executar
Em geral, você pode iniciar o servidor Flask com um dos comandos abaixo (ajuste conforme o seu entrypoint):

```bash
# opção 1: script principal
python app.py

# opção 2: usando a variável FLASK_APP
export FLASK_APP=app.py        # (Linux/macOS)
set FLASK_APP=app.py           # (Windows)
flask run --port 5001 --host 0.0.0.0
```

Por padrão, este projeto utiliza a **porta 5001**.

---

## Abrir a interface Web
Após iniciar o servidor, acesse no navegador:

```
http://localhost:5001/form_code.html
```

Esta rota exibe o formulário de submissão para análise (código, logs, case_id, seleção de modelo e temperatura).

---

## Estrutura do projeto
A estrutura pode variar, mas tipicamente inclui:

```
.
├─ app.py                      # inicialização do Flask e rotas
├─ routes/
│  └─ logic.py                 # orquestração: chama os agentes e agrega resultados
├─ agents/
│  ├─ code_review_agent.py     # CodeReviewAgent
│  ├─ security_review_agent.py # SecurityReviewAgent
│  └─ log_review_agent.py      # LogReviewAgent
├─ templates/
│  └─ form_code.html           # interface Web
├─ output/                     # CSVs por modelo e JSONs combinados por case
├─ requirements.txt
└─ .env                        # suas credenciais (não versionar)
```

> Em tempo de execução, o orquestrador salva:
> - **CSV por modelo** em `./output/<model>.csv` com colunas como (ID, Categoria, Severidade, Agent, CaseId).
> - **JSON combinado** em `./output/<case_id>-<model_name>.json` com os blocos (review/security/log).

---

## Como usar a interface
1. Abra `http://localhost:5001/form_code.html`.
2. Selecione o **modelo** (ex.: `openai/gpt-5`, `ollama_chat/llama3.1:8b`, etc.).
3. Ajuste a **temperatura** (padrão 0 para modelos menores, conforme sua preferência).
4. Preencha os campos:
   - **code** (obrigatório): trecho de código a ser analisado.
   - **log** (opcional): logs para o LogReviewAgent.
   - **case_id** (opcional, mas recomendado): identificador único para rastreio dos artefatos.
5. Envie o formulário e aguarde o relatório agregado (findings com severidade, categorias e detalhes).

---

## Modelos suportados (exemplos)
O pipeline foi pensado para funcionar com múltiplas "famílias" de modelos:
- **OpenAI** (via `openai_api_key` presente no `.env`)
- **Ollama** local (via `OLLAMA_API_BASE`), com modelos como `llama3.1`, `gemma3`, `deepseek-r1`, etc.

> A camada de orquestração repassa **model** e **temperature** informados no formulário para os agentes, mantendo o comportamento consistente entre provedores.

---

## Métricas e avaliação
Além da análise qualitativa (sumário/clareza por agente), os relatórios incluem métricas quantitativas. No setup atual, a **Precisão** foi redefinida como:

```
Precisão = TP / Total Esperado
```

Onde **Total Esperado** é o número de marcações anotadas nos *cases* de teste (e.g., `[REVIEW]` para código e `[SEC]` para segurança). Essa definição torna precisão e recall equivalentes em termos de **cobertura** do conjunto esperado, permitindo comparações diretas entre modelos e agentes.

---

## Solução de problemas
- **A página não abre em `5001`:** verifique se o servidor iniciou sem erros e se a porta está livre. Tente `flask run --port 5001`.
- **Erro de credencial/401:** confirme as variáveis no `.env` e se o venv está ativo.
- **Modelos Ollama não respondem:** confirme `OLLAMA_API_BASE=http://localhost:11434` e se o serviço Ollama está em execução (`ollama serve`).
- **Pacotes ausentes:** rode novamente `pip install -r requirements.txt` (com o venv ativo) e atualize `pip`.

---

## Licença
Defina aqui a licença do projeto (ex.: MIT, Apache‑2.0) conforme sua preferência.

