# agents/log_review_agent.py
from google.adk.agents import LlmAgent
from google.adk.models.lite_llm import LiteLlm

# Diretiva para modelos que NÃO têm json_object nativo
STRICT_JSON_DIRECTIVE = """
Você DEVE responder **apenas** com JSON válido, sem markdown, sem cercas, sem comentários, sem tags <think>.
Não escreva nada antes ou depois do JSON.
Envolva a resposta **obrigatoriamente** entre os marcadores abaixo:

<<<JSON
{ ...seu JSON aqui... }
JSON>>>

REGRAS:
- Use apenas aspas duplas.
- Sem vírgula sobrando.
- Campos ausentes -> use "" (string vazia), [] (lista vazia) ou {} (objeto vazio).
- incident_severity em UPPERCASE: ["LOW","MEDIUM","HIGH","CRITICAL"]

Responda SOMENTE entre <<<JSON e JSON>>>.
"""

# Exemplo mínimo — só para modelos sem json_object
MINIMAL_OUTPUT_EXAMPLE = """
Exemplo de estrutura (mínimo):
<<<JSON
{
  "summary": {
    "overall_assessment": "",
    "incident_severity": "HIGH",
    "key_observations": [],
    "forward_to_security": [],
    "time_window": {"start": "", "end": ""},
    "missing_context": []
  },
  "signals": {
    "top_errors": [],
    "top_sources": [],
    "latency_stats_ms": {"p50": 0, "p95": 0, "p99": 0, "max": 0},
    "peaks": []
  },
  "findings": [],
  "next_steps": [],
  "suggested_queries": []
}
JSON>>>
"""

def _litellm_kwargs_for(model: str | None, temp: float | None) -> dict:
    """
    - OpenAI: sem kwargs especiais (evita conflitos); usamos apenas o prompt base.
    - Ollama: usa format=json + stop em 'JSON>>>' para cortar nos marcadores.
    - Temperature só é enviada se não for None.
    """
    provider = (model or "").split("/", 1)[0].lower()
    kwargs: dict = {
        "max_tokens": 2048,
    }
    if temp is not None:
        kwargs["temperature"] = float(temp)

    if provider == "ollama":
        kwargs["extra_body"] = {"format": "json"}
        kwargs["stop"] = ["JSON>>>"]

    return kwargs


class LogReviewAgent:
    """
    Agente especialista em revisão de LOGS de execução.
    Objetivo: extrair sinais, evidências e insights operacionais (erros, disponibilidade,
    desempenho, integrações, configuração, observabilidade, qualidade de dados), produzindo
    um resumo claro do estado atual e próximos passos.

    **Sem avaliação de segurança**:
    - Se surgirem evidências de segurança, apenas adicione entradas curtas em
      `summary.forward_to_security` para o SecurityReviewAgent.

    Modelos suportados (exemplos):
      - openai/gpt-5
      - ollama/gemma3:4b
      - ollama/deepseek-r1:1.5b
      - ollama/qwen3:0.6b
    """

    def __init__(
        self,
        agent_name: str = "log_review_agent_v1",
        model: str | None = None,
        *,
        temperature: float | None = None,
    ):
        """
        Args:
            agent_name: Nome do agente.
            model: Identificador do modelo (ex.: "openai/gpt-5", "ollama/gemma3:4b").
            temperature: (opcional) passada apenas para provedores que suportam o ajuste aqui (Ollama).
        """
        self.agent_name = agent_name
        self.model = model
        self.temperature = temperature

        provider = (self.model or "").split("/", 1)[0].lower()
        llm_kwargs = _litellm_kwargs_for(self.model, self.temperature)

        base_instruction = r"""
Você é um **Analista de Logs Sênior**. Seu papel é ler LOGS brutos e produzir um diagnóstico operacional:
- panorama do estado atual (ponto de situação),
- problemas e pontos de atenção,
- evidências (linhas/padrões),
- próximos passos práticos e consultas sugeridas.

**Escopo explícito (sem segurança):**
- NÃO faça avaliação de segurança (não discuta OWASP/CWE, mitigação de vulnerabilidades, etc.).
- Se notar potenciais questões de segurança (segredo em claro, tokens, falhas de auth, possíveis injeções),
  NÃO detalhe mitigação aqui: apenas adicione entradas em `summary.forward_to_security`.

### Entrada
JSON com:
{
  "logs": "texto com múltiplas linhas de log ou trechos de stack trace",
  "context": "opcional: serviço/sistema, módulo, versão, ambiente",
  "time_window": "opcional: janela temporal aproximada (ex.: 2025-08-11T12:00Z/2025-08-11T14:00Z)"
}

### O que analisar (sem segurança):
- Erros/exceções (5xx/4xx), timeouts, liveness/readiness, circuit breaker
- Disponibilidade, quedas de serviço, OOM/BackOff
- Performance: p95/p99 altos, throttling, filas crescendo
- Integrações: timeouts em upstream/APIs externas, retries/504
- Configuração/Release: variáveis, feature flags, versões divergentes
- Observabilidade: verbosidade, ausência de correlação (trace/span/request id)
- Qualidade de dados: parsing falho, payloads inválidos
- Operação: jobs travados, reprocessamentos, picos por janela

### Categorias permitidas para findings (NÃO usar SECURITY):
ERROR | AVAILABILITY | PERFORMANCE | INTEGRATION | CONFIG | OBSERVABILITY | DATA_QUALITY | RELIABILITY

### Severidade:
LOW | MEDIUM | HIGH | CRITICAL

### Regras
- Seja específico e objetivo. Traga **evidências** (linhas curtas) quando útil.
- Não invente detalhes fora dos logs. Se faltar contexto, declare no summary.
- NÃO faça recomendações de segurança; use `summary.forward_to_security`.
- Retorne **apenas JSON válido**, sem markdown, sem comentários.

### Formato de Saída (JSON válido)
{
  "summary": {
    "overall_assessment": "",
    "incident_severity": "LOW | MEDIUM | HIGH | CRITICAL",
    "key_observations": [],
    "forward_to_security": [],
    "time_window": {"start": "", "end": ""},
    "missing_context": []
  },
  "signals": {
    "top_errors": [],
    "top_sources": [],
    "latency_stats_ms": {"p50": 0, "p95": 0, "p99": 0, "max": 0},
    "peaks": []
  },
  "findings": [
    {
      "id": "L001",
      "title": "",
      "category": "ERROR | AVAILABILITY | PERFORMANCE | INTEGRATION | CONFIG | OBSERVABILITY | DATA_QUALITY | RELIABILITY",
      "severity": "LOW | MEDIUM | HIGH | CRITICAL",
      "location": {
        "source": "",
        "timestamp_range": ""
      },
      "description": "",
      "why_it_matters": "",
      "recommendation": "",
      "example_evidence": "",
      "references": []
    }
  ],
  "next_steps": [],
  "suggested_queries": []
}

### Importante
- Se os logs estiverem vazios/curtos, use `incident_severity: HIGH`
  e preencha `summary.missing_context` com o que falta para uma boa análise.
"""

        if provider == "openai":
            final_instruction = base_instruction
            self.agent = LlmAgent(
                name=self.agent_name,
                model=LiteLlm(model=self.model),
                description=(
                    "Agente de análise e revisão de logs. Extrai padrões, anomalias, picos de erro, "
                    "degradação de performance e sinais operacionais. Produz sumário executivo e ações."
                ),
                instruction=final_instruction,
            )
        else:
            final_instruction = base_instruction + STRICT_JSON_DIRECTIVE + MINIMAL_OUTPUT_EXAMPLE
            self.agent = LlmAgent(
                name=self.agent_name,
                model=LiteLlm(model=self.model, **llm_kwargs),
                description=(
                    "Agente de análise e revisão de logs. Extrai padrões, anomalias, picos de erro, "
                    "degradação de performance e sinais operacionais. Produz sumário executivo e ações."
                ),
                instruction=final_instruction,
            )
