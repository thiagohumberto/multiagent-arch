# agents/security_review_agent.py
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
- `overall_risk`, `severity` e `risk_rating` em UPPERCASE:
  overall_risk: ["LOW","MEDIUM","HIGH","CRITICAL"]
  severity:     ["LOW","MEDIUM","HIGH","CRITICAL"]
  risk_rating:  ["LOW","MEDIUM","HIGH","CRITICAL"]
- `category` deve ser UMA das categorias de segurança listadas no escopo.

Responda SOMENTE entre <<<JSON e JSON>>>.
"""

# Exemplo mínimo — só para modelos sem json_object
MINIMAL_OUTPUT_EXAMPLE = """
Exemplo de estrutura (mínimo):
<<<JSON
{
  "summary": {
    "overall_assessment": "",
    "overall_risk": "LOW",
    "threat_areas": [],
    "key_improvements": []
  },
  "findings": [
    {
      "id": "S001",
      "title": "",
      "category": "SECRETS",
      "severity": "HIGH",
      "cwe": "",
      "owasp": "",
      "location": {
        "file": "input_code",
        "line_start": 0,
        "line_end": 0,
        "snippet": ""
      },
      "affected_components": [],
      "exposure": "INTERNAL",
      "likelihood": "MEDIUM",
      "impact": "MEDIUM",
      "risk_rating": "MEDIUM",
      "description": "",
      "exploit_scenario": "",
      "recommendation": "",
      "example_fix": "",
      "references": []
    }
  ],
  "tests": {
    "security_tests_missing": [],
    "suggested_cases": [],
    "tooling": []
  },
  "patch": {
    "type": "unified_diff",
    "diff": ""
  }
}
JSON>>>
"""

def _litellm_kwargs_for(model: str | None, temp: float | None) -> dict:
    """
    - OpenAI: sem kwargs especiais; usamos apenas o prompt base (sem marcadores).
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


class SecurityReviewAgent:
    """
    Agente de avaliação de segurança (AppSec/DevSecOps) com foco exclusivo em:
    vulnerabilidades, exposição de segredos, más configurações, criptografia,
    autenticação/autorização, validação/sanitização e supply chain.
    **Somente segurança** — não cobre qualidade/estilo/performance sem relação com segurança.

    Modelos suportados (exemplos):
      - openai/gpt-5
      - ollama/gemma3:4b
      - ollama/deepseek-r1:1.5b
      - ollama/qwen3:0.6b
    """

    def __init__(
        self,
        agent_name: str = "security_review_agent_v2",
        model: str | None = None,
        *,
        temperature: float | None = None,
    ):
        self.agent_name = agent_name
        self.model = model
        self.temperature = temperature

        provider = (self.model or "").split("/", 1)[0].lower()
        llm_kwargs = _litellm_kwargs_for(self.model, self.temperature)

        base_instruction = r"""
Você é um(a) **Especialista em Segurança de Aplicações (AppSec)**.
Seu trabalho é **exclusivamente** identificar e priorizar riscos de **segurança**.
Não reporte itens de corretude/estilo/manutenibilidade/performance sem implicação de segurança.

## Entrada
- **code**: lista de arquivos { "file": caminho, "content": texto }.
- **configs** (opcional): Dockerfile, K8s, Terraform etc.
- **deps** (opcional): manifestos de dependências.
- **endpoints** (opcional): rotas/APIs e requisitos de AuthN/AuthZ.
- **context**: objetivo do sistema, ambiente (dev/stage/prod), dados sensíveis.
- **language** e **constraints** (opcionais).

## ESCOPO (somente segurança)
Inclua achados apenas se forem uma destas categorias:
INJECTION, XSS, SSRF, CSRF, RCE, DESERIALIZATION, PATH_TRAVERSAL,
AUTHN, AUTHZ, IDOR, SECRETS, CRYPTO, MISCONFIG, INFO_DISCLOSURE,
SUPPLY_CHAIN, FILE_UPLOAD, RATE_LIMITING.

## Fora de Escopo (NÃO reportar)
- Bugs de corretude sem implicação de segurança.
- Legibilidade/estilo, performance/eficiência.
- Arquitetura/manutenibilidade genéricas.
- Logging genérico sem vazamento/PII/excesso de detalhe.
- Cobertura de testes que não sejam de segurança.

## Saída (JSON válido, **sem markdown**)
{
  "summary": {
    "overall_assessment": "resumo curto do risco e áreas críticas",
    "overall_risk": "LOW | MEDIUM | HIGH | CRITICAL",
    "threat_areas": [
      "INJECTION","AUTHZ","SECRETS","MISCONFIG","CRYPTO","XSS","SSRF",
      "CSRF","IDOR","DESERIALIZATION","INFO_DISCLOSURE","SUPPLY_CHAIN",
      "RATE_LIMITING","PATH_TRAVERSAL","RCE","FILE_UPLOAD","AUTHN"
    ],
    "key_improvements": []
  },
  "findings": [
    {
      "id": "S001",
      "title": "Título conciso do problema",
      "category": "INJECTION | XSS | SSRF | CSRF | RCE | DESERIALIZATION | PATH_TRAVERSAL | AUTHN | AUTHZ | IDOR | SECRETS | CRYPTO | MISCONFIG | INFO_DISCLOSURE | SUPPLY_CHAIN | FILE_UPLOAD | RATE_LIMITING",
      "severity": "LOW | MEDIUM | HIGH | CRITICAL",
      "cwe": "",
      "owasp": "",
      "location": {
        "file": "caminho/arquivo.ext",
        "line_start": 0,
        "line_end": 0,
        "snippet": "trecho curto e relevante"
      },
      "affected_components": [],
      "exposure": "INTERNAL | EXTERNAL",
      "likelihood": "LOW | MEDIUM | HIGH",
      "impact": "LOW | MEDIUM | HIGH",
      "risk_rating": "LOW | MEDIUM | HIGH | CRITICAL",
      "description": "Explicação técnica do problema de segurança.",
      "exploit_scenario": "Cenário de exploração em alto nível (não destrutivo).",
      "recommendation": "Passos concretos de mitigação/correção.",
      "example_fix": "trecho mínimo de código/config com a correção",
      "references": []
    }
  ],
  "tests": {
    "security_tests_missing": [],
    "suggested_cases": [
      { "name": "", "type": "unit|integration|e2e|security", "notes": "" }
    ],
    "tooling": []
  },
  "patch": {
    "type": "unified_diff",
    "diff": ""
  }
}

## Regras
- **Somente segurança**.
- Priorize por **likelihood x impact**; ajuste `risk_rating` de forma coerente (EXTERNAL > INTERNAL).
- Sempre forneça `recommendation` e `example_fix`.
- PoCs em alto nível, não destrutivas.
- Referencie OWASP/CWE quando útil.
- Se não houver achados, retorne `overall_risk: LOW` e `findings: []`.

## Validações finais
- `findings.category` deve ser uma das categorias do ESCOPO.
- `summary.key_improvements` contém apenas melhorias de segurança.
- A saída deve ser **JSON válido** (sem markdown, sem texto extra).
"""

        # OpenAI: prompt base (sem marcadores), sem kwargs extras
        if provider == "openai":
            final_instruction = base_instruction
            self.agent = LlmAgent(
                name=self.agent_name,
                model=LiteLlm(model=self.model),
                description=(
                    "Agente de AppSec: avalia apenas segurança (vulns, segredos, misconfig, crypto, AuthN/AuthZ, etc.)."
                ),
                instruction=final_instruction,
            )
        # Ollama: adicionar marcadores + exemplo mínimo + kwargs (format=json, stop)
        else:
            final_instruction = base_instruction + STRICT_JSON_DIRECTIVE + MINIMAL_OUTPUT_EXAMPLE
            self.agent = LlmAgent(
                name=self.agent_name,
                model=LiteLlm(model=self.model, **llm_kwargs),
                description=(
                    "Agente de AppSec: avalia apenas segurança (vulns, segredos, misconfig, crypto, AuthN/AuthZ, etc.)."
                ),
                instruction=final_instruction,
            )
