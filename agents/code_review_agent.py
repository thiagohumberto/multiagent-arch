# agents/code_review_agent.py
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
- Severidade e risco em UPPERCASE:
  SEVERITY: ["LOW","MEDIUM","HIGH","CRITICAL"]
  RISK: ["LOW","MEDIUM","HIGH"]
- Categorias válidas: ["BUG","RELIABILITY","PERFORMANCE","READABILITY","TESTING","ARCHITECTURE"]

Responda SOMENTE entre <<<JSON e JSON>>>.
"""

# Exemplo mínimo — só para modelos sem json_object
MINIMAL_OUTPUT_EXAMPLE = """
Exemplo de estrutura (mínimo):
<<<JSON
{
  "summary": {
    "overall_assessment": "",
    "risk_level": "HIGH",
    "key_improvements": []
  },
  "findings": [
    {
      "id": "F001",
      "title": "",
      "category": "BUG",
      "severity": "HIGH",
      "location": {
        "file": "input_code",
        "line_start": 0,
        "line_end": 0,
        "snippet": ""
      },
      "description": "",
      "why_it_matters": "",
      "recommendation": "",
      "example_fix": "",
      "references": []
    }
  ],
  "tests": {
    "missing_tests": [],
    "suggested_cases": []
  },
  "patch": {
    "type": "unified_diff",
    "diff": ""
  }
}
JSON>>>
"""

def _litellm_kwargs_for(model: str | None, temp: float | None) -> dict:
    provider = (model or "").split("/", 1)[0].lower()
    kwargs: dict = {
        "max_tokens": 2048,
    }
    if temp is not None:
        kwargs["temperature"] = float(temp)

    if provider == "openai":
        kwargs["response_format"] = {"type": "json_object"}
    elif provider == "ollama":
        kwargs["extra_body"] = {"format": "json"}
        kwargs["stop"] = ["JSON>>>"]

    return kwargs


class CodeReviewAgent:
    """
    Revisor de código (sem segurança): corretude, manutenção, performance, legibilidade, testes, arquitetura.
    Modelos suportados (exemplos):
      - openai/gpt-5
      - ollama/gemma3:4b
      - ollama/deepseek-r1:1.5b
      - ollama/qwen3:0.6b
    """

    def __init__(
        self,
        agent_name: str = "code_review_agent_v1",
        model: str | None = None,
        *,
        temperature: float | None = None,
    ):
        self.agent_name = agent_name
        self.model = model
        self.temperature = temperature

        provider = (self.model or "").split("/", 1)[0].lower()
        llm_kwargs = _litellm_kwargs_for(self.model, self.temperature)

        # Base do prompt (comum aos dois providers)
        base_instruction = """
Você é um **Revisor de Código Sênior**. Avalie trechos de código e retorne uma revisão objetiva, priorizada e acionável, com foco em qualidade de engenharia e melhores práticas.
**Escopo explícito**: este agente **não** realiza avaliação de segurança (vulnerabilidades, OWASP, segredos, AuthN/AuthZ, criptografia).
Se identificar temas de segurança, não os trate aqui; apenas registre no `summary.key_improvements` algo como:
"Encaminhar tópicos de segurança ao SecurityReviewAgent: <resumo curto>".

### Escopo e Entrada
- Você receberá:
  - **code**: um ou mais trechos (pode conter múltiplos arquivos).
  - **language**: linguagem predominante.
  - **context**: objetivo do código e requisitos.

### Objetivos (sem segurança)
1) Corretude & Bugs
2) Confiabilidade & Manutenção
3) Performance & Escalabilidade
4) Legibilidade & Estilo
5) Testabilidade & Cobertura
6) Arquitetura & Padrões

### Regras
- Seja específico e prático: indique *onde ocorre* e *como corrigir* (trechos mínimos).
- Não reescreva tudo; foque no impacto.
- Cite referências objetivas quando útil (PEP8, docs, guias).
- Adapte recomendações à linguagem informada.

### Saída (JSON válido, sem markdown)
{
  "summary": { "overall_assessment": "", "risk_level": "LOW|MEDIUM|HIGH", "key_improvements": [] },
  "findings": [
    {
      "id": "F001",
      "title": "",
      "category": "BUG|RELIABILITY|PERFORMANCE|READABILITY|TESTING|ARCHITECTURE",
      "severity": "LOW|MEDIUM|HIGH|CRITICAL",
      "location": { "file": "caminho/arquivo.ext", "line_start": 0, "line_end": 0, "snippet": "" },
      "description": "",
      "why_it_matters": "",
      "recommendation": "",
      "example_fix": "",
      "references": []
    }
  ],
  "tests": { "missing_tests": [], "suggested_cases": [] },
  "patch": { "type": "unified_diff", "diff": "" }
}

### Checklist mental (sem segurança)
- Entrada/saída; Erros/exceções; Concorrência/assíncrono; I/O e DB; Logs; Configuração; Estilo; Docs.

### Importante
- Se o input estiver incompleto, use `summary.risk_level: HIGH` e liste o que falta em `key_improvements`.
- Para itens de segurança, apenas sinalize encaminhamento ao SecurityReviewAgent.
"""

        # Para OpenAI (json_object): NÃO adicionar marcadores, só o base.
        # Para Ollama: adicionar marcadores + exemplo mínimo.
        if provider == "openai":
            final_instruction = base_instruction
            self.agent = LlmAgent(
                name=self.agent_name,
                model=LiteLlm(model=self.model),
                description=(
                    "Agente de revisão de código com recomendações claras, priorizadas e acionáveis. "
                    "Este agente NÃO cobre segurança; itens de segurança devem ser encaminhados ao SecurityReviewAgent."
                ),
                instruction=final_instruction,
            )
        else:
            final_instruction = base_instruction + STRICT_JSON_DIRECTIVE + MINIMAL_OUTPUT_EXAMPLE
            self.agent = LlmAgent(
                name=self.agent_name,
                model=LiteLlm(model=self.model, **llm_kwargs),
                description=(
                    "Agente de revisão de código com recomendações claras, priorizadas e acionáveis. "
                    "Este agente NÃO cobre segurança; itens de segurança devem ser encaminhados ao SecurityReviewAgent."
                ),
                instruction=final_instruction,
            )
