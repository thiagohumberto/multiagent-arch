# routes/logic.py
import os
import uuid
import json
import traceback
import sys
import re
import csv

from agents.code_review_agent import CodeReviewAgent
from agents.security_review_agent import SecurityReviewAgent
from agents.log_review_agent import LogReviewAgent  # agente de logs
from google.adk.runners import Runner
from google.genai import types


def update_progress(current_step, total_steps, message=""):
    bar_length = 40
    progress = max(0.0, min(1.0, current_step / max(1, total_steps)))
    block = int(bar_length * progress)
    text = f"Progress: [{'#' * block + '-' * (bar_length - block)}] {int(progress * 100)}% - {message}"
    padded_text = text.ljust(100)
    sys.stdout.write('\r' + padded_text)
    sys.stdout.flush()
    if current_step >= total_steps:
        print()


def _strip_code_fences(t: str) -> str:
    """Remove cercas ``` e ```json e espaços extras."""
    if not isinstance(t, str):
        return t
    t = t.strip()
    t = re.sub(r"^```(?:json)?\s*", "", t, flags=re.IGNORECASE)
    t = re.sub(r"\s*```$", "", t)
    return t.strip()


def _remove_trailing_commas(s: str) -> str:
    """Remove vírgulas à direita antes de } ou ] que quebram JSON."""
    return re.sub(r",(\s*[}\]])", r"\1", s)


def _coerce_json(text: str):
    """
    Tenta decodificar texto do modelo em JSON válido:
      1) json.loads direto
      2) se vier como string JSON (com aspas/escapes), decodifica 2x
      3) extrai maior bloco {...} e tenta novamente (removendo vírgulas sobrando)
    """
    if text is None:
        return None

    t = _strip_code_fences(text)

    # 1) direta
    try:
        return json.loads(t)
    except Exception:
        pass

    # 2) duplo decode
    if t.startswith('"') and t.endswith('"'):
        try:
            inner = json.loads(t)  # remove escapes \" \n etc
            inner = _strip_code_fences(inner)
            return json.loads(inner)
        except Exception:
            pass

    # 3) maior bloco {...}
    m = re.search(r"\{.*\}", t, flags=re.DOTALL)
    if m:
        cand = m.group(0)
        cand2 = _remove_trailing_commas(cand)
        try:
            return json.loads(cand2)
        except Exception:
            last = cand2.rfind('}')
            while last > 0:
                try:
                    return json.loads(cand2[:last + 1])
                except Exception:
                    last = cand2.rfind('}', 0, last)
            return None

    return None


def _as_dict_list(maybe) -> list[dict]:
    """
    Normaliza 'findings' em lista de dicts.
    Aceita:
      - list[dict]
      - dict único
      - str contendo JSON (lista ou objeto)
    Ignora itens não parseáveis.
    """
    if isinstance(maybe, list):
        return [x for x in maybe if isinstance(x, dict)]
    if isinstance(maybe, dict):
        return [maybe]
    if isinstance(maybe, str):
        parsed = _coerce_json(maybe)
        if isinstance(parsed, list):
            return [x for x in parsed if isinstance(x, dict)]
        if isinstance(parsed, dict):
            return [parsed]
    return []


def _safe_model_filename(model: str | None) -> str:
    """
    Converte o nome do modelo em nome de arquivo seguro:
      "openai/gpt-4.1-nano" -> "gpt-4.1-nano.csv"
      "ollama/gemma3:4b"    -> "gemma3-4b.csv"
    """
    if not model:
        base = "modelo-desconhecido"
    else:
        base = model.split("/")[-1]
    base = base.replace(":", "-")
    base = re.sub(r"[^A-Za-z0-9._-]+", "-", base)
    base = base.strip("-_.").lower() or "modelo"
    return f"{base}.csv"


def _safe_slug(s: str | None, default: str = "item") -> str:
    """Gera um slug seguro para nomes de arquivo (case/model/case-id)."""
    if not s:
        return default
    s = s.strip()
    s = s.replace("/", "-").replace("\\", "-").replace(":", "-")
    s = re.sub(r"[^A-Za-z0-9._-]+", "-", s)
    s = s.strip("-_.").lower()
    return s or default


def _append_findings_to_csv(model_name: str | None, findings, agent_label: str, case_id: str | None):
    """
    Escreve findings no CSV do modelo.
    Colunas: ID, Categoria, Severidade, Agent, CaseId
    Aceita findings em formatos variados (lista/dict/string-JSON).
    """
    items = _as_dict_list(findings)
    if not items:
        return

    out_dir = "./output"
    os.makedirs(out_dir, exist_ok=True)
    filepath = os.path.join(out_dir, _safe_model_filename(model_name))

    write_header = not os.path.exists(filepath)
    with open(filepath, "a", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        if write_header:
            writer.writerow(["ID", "Categoria", "Severidade", "Agent", "CaseId"])
        for fnd in items:
            fid = (fnd or {}).get("id", "")
            cat = (fnd or {}).get("category", "")
            sev = (fnd or {}).get("severity") or (fnd or {}).get("risk_rating") or ""
            writer.writerow([fid, cat, str(sev).upper(), agent_label, (case_id or "")])


async def run_single_agent(agent_instance, user_id, session_id, input_text, APP_NAME, session_service):
    runner = Runner(agent=agent_instance.agent, app_name=APP_NAME, session_service=session_service)
    content = types.Content(role='user', parts=[types.Part(text=input_text)])
    async for event in runner.run_async(user_id=user_id, session_id=session_id, new_message=content):
        if event.is_final_response() and event.content and event.content.parts:
            return event.content.parts[0].text


async def process_code(
    code: str | None = None,
    APP_NAME: str = "Code Samurai 1",
    session_service=None,
    language: str = "AutoDetect",
    context: str = (
        "Revisão geral com foco em corretude, legibilidade, manutenibilidade, performance e boas práticas. "
        "(Segurança será tratada por agente dedicado.)"
    ),
    *,
    code_model: str | None = None,
    security_model: str | None = None,
    log_model: str | None = None,
    case_id: str | None = None,
    logs: str | None = None,
    temperature: float | None = None, 
):
    """
    Executa os agentes conforme insumos recebidos:
      - Se `code` presente: CodeReviewAgent + SecurityReviewAgent
      - Se `logs` presentes: LogReviewAgent
    Sempre que houver findings, salva no CSV do modelo (ID, Categoria, Severidade, Agent, CaseId).
    Também salva o JSON completo da execução em ./output/<case-id>-<model-name>.json.
    """
    code_present = isinstance(code, str) and code.strip() != ""
    logs_present = isinstance(logs, str) and logs.strip() != ""

    if not code_present and not logs_present:
        raise ValueError("É necessário fornecer ao menos 'code' ou 'logs'.")

    # Modelos (fallbacks seguros – nunca None)
    model_code = (code_model or security_model or log_model or "openai/gpt-5").strip()
    model_sec = (security_model or code_model or log_model or "openai/gpt-5").strip()
    model_log = (log_model or code_model or security_model or "openai/gpt-5").strip()

    user_id = f"api_user_{uuid.uuid4()}"
    session_id = f"api_session_{uuid.uuid4()}"

    # progresso: 1 (prep) + N agentes + 1 (fim)
    agents_to_run = (2 if code_present else 0) + (1 if logs_present else 0)
    total_steps = 2 + agents_to_run
    step = 1
    update_progress(step, total_steps, "Preparando sessão e payload...")

    # Cria sessão
    await session_service.create_session(app_name=APP_NAME, user_id=user_id, session_id=session_id)

    code_review_json = None
    code_review_text = None
    security_review_json = None
    security_review_text = None
    log_review_json = None
    log_review_text = None

    # ---------- CODE REVIEW ----------
    if code_present:
        payload_code = {
            "language": language,
            "context": context,
            "code": [{"file": "input_code", "content": code}]
        }
        input_text_code = json.dumps(payload_code, ensure_ascii=False)

        reviewer_agent = CodeReviewAgent(model=model_code, temperature=temperature)

        retry = 0
        while retry >= 0:
            try:
                step += 1
                update_progress(step, total_steps, "Executando CodeReviewAgent...")

                code_review_text = await run_single_agent(
                    agent_instance=reviewer_agent,
                    user_id=user_id,
                    session_id=session_id,
                    input_text=input_text_code,
                    APP_NAME=APP_NAME,
                    session_service=session_service
                )
                parsed = _coerce_json(code_review_text)
                code_review_json = parsed if parsed is not None else {
                    "summary": {
                        "overall_assessment": "A resposta do CodeReviewAgent não pôde ser parseada como JSON.",
                        "risk_level": "HIGH",
                        "key_improvements": [
                            "Garantir que a saída do CodeReviewAgent esteja em JSON válido, sem markdown."
                        ]
                    },
                    "raw_response": code_review_text
                }
                break
            except Exception as e:
                print(f"Erro ao executar CodeReviewAgent: {e}")
                traceback.print_exc()
                if retry >= 3:
                    code_review_json = {
                        "summary": {
                            "overall_assessment": f"Falha ao executar CodeReviewAgent: {e}",
                            "risk_level": "HIGH",
                            "key_improvements": ["Verificar logs do Runner/ADK", "Checar instruções e tamanho de resposta"]
                        },
                        "error": str(e)
                    }
                    break
                retry += 1

        # ---------- SECURITY REVIEW ----------
        payload_sec = {
            "language": language,
            "context": "Avaliação de segurança de aplicação: vulnerabilidades, segredos, misconfig, "
                       "autenticação/autorização, criptografia e validação/sanitização.",
            "code": [{"file": "input_code", "content": code}]
        }
        input_text_sec = json.dumps(payload_sec, ensure_ascii=False)

        # repasse direto de temperature
        sec_agent = SecurityReviewAgent(model=model_sec, temperature=temperature)

        retry = 0
        while retry >= 0:
            try:
                step += 1
                update_progress(step, total_steps, "Executando SecurityReviewAgent...")

                security_review_text = await run_single_agent(
                    agent_instance=sec_agent,
                    user_id=user_id,
                    session_id=session_id,
                    input_text=input_text_sec,
                    APP_NAME=APP_NAME,
                    session_service=session_service
                )

                parsed_sec = _coerce_json(security_review_text)
                security_review_json = parsed_sec if parsed_sec is not None else {
                    "summary": {
                        "overall_assessment": "A resposta do SecurityReviewAgent não pôde ser parseada como JSON.",
                        "overall_risk": "HIGH",
                        "key_improvements": [
                            "Garantir que a saída do SecurityReviewAgent esteja em JSON válido, sem markdown."
                        ]
                    },
                    "raw_response": security_review_text
                }
                break
            except Exception as e:
                print(f"Erro ao executar SecurityReviewAgent: {e}")
                traceback.print_exc()
                if retry >= 3:
                    security_review_json = {
                        "summary": {
                            "overall_assessment": f"Falha ao executar SecurityReviewAgent: {e}",
                            "overall_risk": "HIGH",
                            "key_improvements": [
                                "Verificar credenciais/modelo do agente de segurança",
                                "Inspecionar logs do Runner/ADK"
                            ]
                        },
                        "error": str(e)
                    }
                    break
                retry += 1

    # ---------- LOG REVIEW ----------
    if logs_present:
        payload_logs = {
            "logs": logs,
            "case_id": case_id or ""
        }
        input_text_logs = json.dumps(payload_logs, ensure_ascii=False)

        # repasse direto de temperature
        log_agent = LogReviewAgent(model=model_log, temperature=temperature)

        retry = 0
        while retry >= 0:
            try:
                step += 1
                update_progress(step, total_steps, "Executando LogReviewAgent...")

                log_review_text = await run_single_agent(
                    agent_instance=log_agent,
                    user_id=user_id,
                    session_id=session_id,
                    input_text=input_text_logs,
                    APP_NAME=APP_NAME,
                    session_service=session_service
                )

                parsed_log = _coerce_json(log_review_text)
                log_review_json = parsed_log if parsed_log is not None else {
                    "summary": {
                        "overall_assessment": "A resposta do LogReviewAgent não pôde ser parseada como JSON.",
                        "overall_risk": "UNKNOWN",
                        "key_insights": []
                    },
                    "raw_response": log_review_text
                }
                break
            except Exception as e:
                print(f"Erro ao executar LogReviewAgent: {e}")
                traceback.print_exc()
                if retry >= 3:
                    log_review_json = {
                        "summary": {
                            "overall_assessment": f"Falha ao executar LogReviewAgent: {e}",
                            "overall_risk": "UNKNOWN",
                            "key_insights": []
                        },
                        "error": str(e)
                    }
                    break
                retry += 1

    # ---------- Final ----------
    update_progress(total_steps, total_steps, "Concluído!")

    # CSV: code/security
    if code_present:
        code_findings = []
        if isinstance(code_review_json, dict):
            code_findings = code_review_json.get("findings", []) or []
        _append_findings_to_csv(model_code, code_findings, agent_label="Review", case_id=case_id)

        sec_findings = []
        if isinstance(security_review_json, dict):
            sec_findings = security_review_json.get("findings", []) or []
        _append_findings_to_csv(model_sec, sec_findings, agent_label="Security", case_id=case_id)

    # CSV: logs
    if logs_present:
        log_findings = []
        if isinstance(log_review_json, dict):
            log_findings = log_review_json.get("findings", []) or []
        _append_findings_to_csv(model_log, log_findings, agent_label="Log", case_id=case_id)

    # ---------- Salvar JSON completo da execução ----------
    out_dir = "./output"
    os.makedirs(out_dir, exist_ok=True)

    # nome do arquivo: <case-id>-<model-name>.json (usando o modelo base do code)
    json_case = _safe_slug(case_id, "no-case")
    json_model = _safe_slug(model_code, "modelo")
    json_path = os.path.join(out_dir, f"{json_case}-{json_model}.json")

    full_execution_json = {
        "case_id": case_id or "",
        "models": {
            "code": model_code,
            "security": model_sec,
            "log": model_log
        },
        "review": code_review_json,         # code review (ou None)
        "security": security_review_json,   # security review (ou None)
        "log": log_review_json              # log review (ou None)
    }

    try:
        with open(json_path, "w", encoding="utf-8") as jf:
            json.dump(full_execution_json, jf, ensure_ascii=False, indent=2)
    except Exception as e:
        # Não interrompe o fluxo por erro de escrita; apenas loga.
        print(f"[WARN] Falha ao salvar JSON completo em {json_path}: {e}")

    # ---------- Retorno combinado (mantido como estava) ----------
    if code_present and isinstance(code_review_json, dict):
        code_review_json["security_review"] = security_review_json
        if logs_present:
            code_review_json["log_review"] = log_review_json
        return code_review_json

    if logs_present and not code_present:
        return {"log_review": log_review_json}

    # fallback improvável
    return {
        "summary": {
            "overall_assessment": "Nenhum resultado padrão disponível.",
            "risk_level": "UNKNOWN",
            "key_improvements": []
        },
        "security_review": security_review_json,
        "log_review": log_review_json
    }
