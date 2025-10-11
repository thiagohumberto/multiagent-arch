from flask import request, jsonify
import json, html

from .logic import process_code  # usa a função async do routes/logic.py

def register_page_routes(app, APP_NAME, session_service):

    CSS_STYLE = """
    <style>
        /* ==== DARK THEME (fixo) ==== */
        :root {
          --bg: #0b1020;
          --card: #111827;
          --text: #e5e7eb;
          --muted: #9ca3af;
          --border: #2d3344;
          --link: #93c5fd;
          --pre: #0f172a;
          --pre-border: #1f2937;
          --thead: #0c162b;
          --shadow: 0 4px 16px rgba(0,0,0,.35);
          --badge-bg: #1f2937;
        }

        * { box-sizing: border-box; }
        body {
            font-family: Arial, sans-serif;
            background-color: var(--bg);
            color: var(--text);
            padding: 20px;
        }
        table {
            border-collapse: collapse;
            width: 100%;
            max-width: 1100px;
            margin: 0 auto 24px auto;
            background-color: var(--card);
            border: 1px solid var(--border);
            box-shadow: var(--shadow);
        }
        td, th {
            padding: 10px;
            border: 1px solid var(--border);
            vertical-align: top;
            text-align: left;
        }
        th {
            background: var(--thead);
            color: var(--text);
        }
        h1 {
            text-align: center;
            color: var(--text);
        }
        input[type="text"], input[type="submit"], textarea, select {
            padding: 10px;
            width: 100%;
            box-sizing: border-box;
            background: var(--card);
            color: var(--text);
            border: 1px solid var(--border);
            border-radius: 8px;
        }
        input[type="submit"] {
            cursor: pointer;
            transition: .15s ease;
        }
        input[type="submit"]:hover { filter: brightness(1.08); }
        textarea {
            resize: vertical;
            min-height: 220px;
            font-family: Consolas, "Courier New", monospace;
        }
        a {
            color: var(--link);
            text-decoration: none;
        }
        a:hover { text-decoration: underline; }
        pre {
            white-space: pre-wrap;
            word-wrap: break-word;
            background: var(--pre);
            color: var(--text);
            padding: 10px;
            border-radius: 8px;
            border: 1px solid var(--pre-border);
            margin: 0;
        }
        .badge {
            display: inline-block;
            padding: 2px 10px;
            border-radius: 999px;
            font-size: 12px;
            font-weight: 700;
            background: var(--badge-bg);
            border: 1px solid var(--border);
            color: var(--text);
        }
        .badge.low { background: rgba(16,185,129,.15); color:#34d399; border-color: rgba(16,185,129,.35); }
        .badge.medium { background: rgba(245,158,11,.15); color:#f59e0b; border-color: rgba(245,158,11,.35); }
        .badge.high { background: rgba(239,68,68,.15); color:#ef4444; border-color: rgba(239,68,68,.35); }
        .badge.critical { background:#7f1d1d; color:#fff; border-color:#ef4444; }

        .center { text-align:center; }
        .nowrap { white-space: nowrap; }
        .muted { color: var(--muted); }

        /* Tooltip dark */
        .tooltip { position: relative; display: inline-block; }
        .tooltip a.tooltip-trigger {
          cursor: help; color: var(--link); text-decoration: underline; text-underline-offset: 2px;
        }
        .tooltip .tooltip-box {
          position: absolute; left: 0; top: 28px; z-index: 9999;
          max-width: 520px; background: var(--card); color: var(--text);
          border: 1px solid var(--border); box-shadow: var(--shadow);
          padding: 12px; border-radius: 10px;
          visibility: hidden; opacity: 0; transform: translateY(-4px);
          transition: opacity .15s ease, transform .15s ease, visibility .15s ease;
          white-space: normal;
        }
        .tooltip:hover .tooltip-box,
        .tooltip:focus-within .tooltip-box {
          visibility: visible; opacity: 1; transform: translateY(0);
        }
        .tooltip .tooltip-box .line { margin: 8px 0; }
        .tooltip .tooltip-box strong { display:inline-block; min-width: 160px; color: var(--text); }
    </style>
    """

    @app.route('/form_code.html', methods=['GET'])
    def form_code():
        return f'''
        <!DOCTYPE html>
        <html>
        <head><title>Code Review</title>{CSS_STYLE}</head>
        <body>
        <h1>Envie seu código para revisão 🔎</h1>
        <form action="/submit_code" method="POST">
            <table>
                <tr>
                    <td>Código (cole aqui o fonte a ser analisado):</td>
                </tr>
                <tr>
                    <td>
                        <textarea id="code" name="code" placeholder="# cole seu código aqui"></textarea>
                    </td>
                </tr>

                <tr>
                    <td>Logs (opcional, cole aqui trechos relevantes de log):</td>
                </tr>
                <tr>
                    <td>
                        <textarea id="log" name="log" placeholder="# cole logs aqui (stack traces, mensagens, etc.)"></textarea>
                    </td>
                </tr>

                <tr>
                    <td>Case ID (opcional):</td>
                </tr>
                <tr>
                    <td>
                        <input type="text" id="case_id" name="case_id" placeholder="ex.: CASE-1234" />
                    </td>
                </tr>

                <tr>
                    <td>Modelo:</td>
                </tr>
                <tr>
                    <td>
                        <select id="model" name="model" required>
                            <option value="openai/gpt-5">openai/gpt-5</option>
                            <option value="ollama/llama3.1:8b">ollama/llama3.1:8b</option>
                            <option value="ollama/mistral">ollama/mistral</option>
                            <option value="ollama/gemma3:4b">ollama/gemma3:4b</option>                            
                            <option value="ollama/deepseek-r1:1.5b">ollama/deepseek-r1:1.5b</option>
                            <option value="ollama/gemma3:1b">ollama/gemma3:1b</option>
                        </select>
                    </td>
                </tr>

                <tr>
                    <td>Temperatura (amostragem):</td>
                </tr>
                <tr>
                    <td>
                        <select id="temperature" name="temperature" required>
                            <option value="0" selected>0 (determinístico, recomendado p/ modelos menores)</option>
                            <option value="0.1">0.1</option>
                            <option value="0.2">0.2</option>
                            <option value="0.3">0.3</option>
                            <option value="0.5">0.5</option>
                            <option value="0.7">0.7</option>
                            <option value="1.0">1.0</option>
                        </select>
                    </td>
                </tr>

                <tr>
                    <td><input type="submit" value="Revisar código"></td>
                </tr>
            </table>
        </form>
        </body>
        </html>
        '''

    @app.route('/submit_code', methods=['POST'])
    async def submit_code():
        def esc(x):
            return html.escape(x if isinstance(x, str) else (json.dumps(x, ensure_ascii=False) if x is not None else ""))

        code = request.form.get("code", "").strip()
        logs_text = request.form.get("log", "").strip()
        case_id = request.form.get("case_id", "").strip()
        model_choice = request.form.get("model", "openai/gpt-5").strip()
        temp_str = request.form.get("temperature", "0").strip()

        # Pelo menos um dos campos
        if not code and not logs_text:
            return jsonify({"error": "Forneça ao menos o campo 'code' ou 'logs'."}), 400

        # Temperature -> float (fallback p/ 0)
        try:
            temperature = float(temp_str)
        except Exception:
            temperature = 0.0

        # Mapeia modelo (chat vs ollama)
        if model_choice.startswith("ollama/"):
            code_model = "ollama_chat/" + model_choice.split("/", 1)[1]  # ex.: ollama_chat/gemma3:4b
            security_model = model_choice                                # ex.: ollama/gemma3:4b
        else:
            code_model = model_choice
            security_model = model_choice

        try:
            result = await process_code(
                code if code else None,
                APP_NAME=APP_NAME,
                session_service=session_service,
                code_model=code_model,
                security_model=security_model,
                case_id=case_id or None,
                logs=logs_text if logs_text else None,
                temperature=temperature,  
            )
        except Exception as e:
            return jsonify({"error": f"Falha ao processar o code review: {e}"}), 500

        # ===== Renderização (mesma de antes, com temperatura mostrada) =====
        try:
            result_json_str = json.dumps(result, ensure_ascii=False, indent=2)
        except Exception:
            result_json_str = esc(result)

        sev_class_map = {
            "LOW": "low",
            "MEDIUM": "medium",
            "HIGH": "high",
            "CRITICAL": "critical",
            "UNKNOWN": "medium",
        }

        summary = (result or {}).get("summary", {}) if isinstance(result, dict) else {}
        overall = summary.get("overall_assessment", "")
        risk = (summary.get("risk_level", "") or "").upper()
        findings = (result or {}).get("findings", []) if isinstance(result, dict) else []

        code_rows = []
        for f in findings if isinstance(findings, list) else []:
            fid = esc(f.get("id", ""))
            title = esc(f.get("title", ""))
            category = esc(f.get("category", ""))
            severity = (f.get("severity", "") or "").upper()
            sev_class = sev_class_map.get(severity, "low")
            loc = f.get("location", {}) or {}
            file_ = esc(loc.get("file", ""))
            line_start = loc.get("line_start", "")
            line_end = loc.get("line_end", "")
            snippet = esc(loc.get("snippet", ""))

            description = esc(f.get("description", ""))
            why = esc(f.get("why_it_matters", ""))
            reco = esc(f.get("recommendation", ""))
            example = esc(f.get("example_fix", ""))
            refs = f.get("references", []) or []

            refs_html = " ".join(
                f'<div><a href="{html.escape(r)}" target="_blank" rel="noopener">{esc(r)}</a></div>'
                if isinstance(r, str) and (r.startswith("http://") or r.startswith("https://"))
                else f"<div>{esc(r)}</div>"
                for r in refs
            )

            details_html = f"""
            <span class="tooltip">
              <a href="#" class="tooltip-trigger" onclick="return false;">Ver detalhes</a>
              <span class="tooltip-box">
                <div class="line"><strong>Descrição:</strong> {description}</div>
                <div class="line"><strong>Por que importa:</strong> {why}</div>
                <div class="line"><strong>Recomendação:</strong> {reco}</div>
              </span>
            </span>
            """

            code_rows.append(f"""
            <tr>
                <td class="nowrap">{fid}</td>
                <td>{title}</td>
                <td class="nowrap">{category}</td>
                <td class="nowrap"><span class="badge {sev_class}">{html.escape(severity)}</span></td>
                <td>
                    <div><strong>Arquivo:</strong> {file_}</div>
                    <div><strong>Linhas:</strong> {html.escape(str(line_start))}–{html.escape(str(line_end))}</div>
                </td>
                <td><pre>{snippet}</pre></td>
                <td class="nowrap center">{details_html}</td>
                <td><pre>{example}</pre></td>
                <td>{refs_html}</td>
            </tr>
            """)

        code_table = f"""
        <table>
            <thead>
                <tr>
                    <th class="nowrap">ID</th>
                    <th>Título</th>
                    <th class="nowrap">Categoria</th>
                    <th class="nowrap">Severidade</th>
                    <th>Local</th>
                    <th>Snippet</th>
                    <th class="nowrap center">Detalhes</th>
                    <th>Exemplo de correção</th>
                    <th>Referências</th>
                </tr>
            </thead>
            <tbody>
                {''.join(code_rows) if code_rows else '<tr><td colspan="9" class="center muted">Sem achados.</td></tr>'}
            </tbody>
        </table>
        """

        security = (result or {}).get("security_review", {}) if isinstance(result, dict) else {}
        sec_summary = security.get("summary", {}) if isinstance(security, dict) else {}
        sec_overall = sec_summary.get("overall_assessment", "")
        sec_risk = (sec_summary.get("overall_risk", "") or "").upper()
        sec_threats = security.get("threat_areas", []) or sec_summary.get("threat_areas", [])
        sec_findings = security.get("findings", []) if isinstance(security, dict) else []

        sec_rows = []
        for f in sec_findings if isinstance(sec_findings, list) else []:
            fid = esc(f.get("id", ""))
            title = esc(f.get("title", ""))
            category = esc(f.get("category", ""))
            severity = (f.get("severity") or f.get("risk_rating") or "").upper()
            sev_class = sev_class_map.get(severity, "low")

            loc = f.get("location", {}) or {}
            file_ = esc(loc.get("file", ""))
            line_start = loc.get("line_start", "")
            line_end = loc.get("line_end", "")
            snippet = esc(loc.get("snippet", ""))

            description = esc(f.get("description", ""))
            why = esc(f.get("why_it_matters", ""))
            exploit = esc(f.get("exploit_scenario", ""))
            reco = esc(f.get("recommendation", ""))
            example = esc(f.get("example_fix", ""))
            refs = f.get("references", []) or []

            cwe = esc(f.get("cwe", "")) if f.get("cwe") else ""
            owasp = esc(f.get("owasp", "")) if f.get("owasp") else ""
            extra_tax = ""
            if cwe or owasp:
                extra_tax = f"<div><strong>Taxonomia:</strong> {('CWE: ' + cwe) if cwe else ''} {(' | OWASP: ' + owasp) if owasp else ''}</div>"

            refs_html = " ".join(
                f'<div><a href="{html.escape(r)}" target="_blank" rel="noopener">{esc(r)}</a></div>'
                if isinstance(r, str) and (r.startswith("http://") or r.startswith("https://"))
                else f"<div>{esc(r)}</div>"
                for r in refs
            )

            details_html = f"""
            <span class="tooltip">
              <a href="#" class="tooltip-trigger" onclick="return false;">Ver detalhes</a>
              <span class="tooltip-box">
                <div class="line"><strong>Descrição:</strong> {description}</div>
                {"<div class='line'><strong>Por que importa:</strong> " + why + "</div>" if why else ""}
                {"<div class='line'><strong>Exploit (alto nível):</strong> " + exploit + "</div>" if exploit else ""}
                <div class="line"><strong>Recomendação:</strong> {reco}</div>
                {extra_tax}
              </span>
            </span>
            """

            sec_rows.append(f"""
            <tr>
                <td class="nowrap">{fid}</td>
                <td>{title}</td>
                <td class="nowrap">{category}</td>
                <td class="nowrap"><span class="badge {sev_class}">{html.escape(severity)}</span></td>
                <td>
                    <div><strong>Arquivo:</strong> {file_}</div>
                    <div><strong>Linhas:</strong> {html.escape(str(line_start))}–{html.escape(str(line_end))}</div>
                </td>
                <td><pre>{snippet}</pre></td>
                <td class="nowrap center">{details_html}</td>
                <td><pre>{example}</pre></td>
                <td>{refs_html}</td>
            </tr>
            """)

        sec_table = f"""
        <table>
            <thead>
                <tr>
                    <th class="nowrap">ID</th>
                    <th>Título</th>
                    <th class="nowrap">Categoria</th>
                    <th class="nowrap">Severidade</th>
                    <th>Local</th>
                    <th>Snippet</th>
                    <th class="nowrap center">Detalhes</th>
                    <th>Exemplo de correção</th>
                    <th>Referências</th>
                </tr>
            </thead>
            <tbody>
                {''.join(sec_rows) if sec_rows else '<tr><td colspan="9" class="center muted">Sem achados de segurança.</td></tr>'}
            </tbody>
        </table>
        """

        threat_chip = ""
        if isinstance(sec_threats, list) and sec_threats:
            chips = " ".join(f"<span class='badge'>{html.escape(str(t))}</span>" for t in sec_threats)
            threat_chip = f"<div style='margin-top:6px;' class='muted'><strong>Threat areas:</strong> {chips}</div>"

        # ========= LOG REVIEW (se houver) =========
        log_review = (result or {}).get("log_review", {}) if isinstance(result, dict) else {}
        log_summary = log_review.get("summary", {}) if isinstance(log_review, dict) else {}
        log_overall = log_summary.get("overall_assessment", "")
        log_risk = (log_summary.get("incident_severity", "") or "").upper()
        log_findings = log_review.get("findings", []) if isinstance(log_review, dict) else []

        log_rows = []
        for f in log_findings if isinstance(log_findings, list) else []:
            fid = esc(f.get("id", ""))
            title = esc(f.get("title", ""))
            category = esc(f.get("category", ""))
            severity = (f.get("severity") or "").upper()
            sev_class = sev_class_map.get(severity, "low")

            loc = f.get("location", {}) or {}
            source = esc(loc.get("source", ""))
            time_range = esc(loc.get("timestamp_range", ""))

            evidence = esc(f.get("example_evidence", ""))
            description = esc(f.get("description", ""))
            why = esc(f.get("why_it_matters", ""))
            reco = esc(f.get("recommendation", ""))
            example = esc(f.get("example_fix", ""))
            refs = f.get("references", []) or []

            refs_html = " ".join(
                f'<div><a href="{html.escape(r)}" target="_blank" rel="noopener">{esc(r)}</a></div>'
                if isinstance(r, str) and (r.startswith("http://") or r.startswith("https://"))
                else f"<div>{esc(r)}</div>"
                for r in refs
            )

            details_html = f"""
            <span class="tooltip">
              <a href="#" class="tooltip-trigger" onclick="return false;">Ver detalhes</a>
              <span class="tooltip-box">
                <div class="line"><strong>Descrição:</strong> {description}</div>
                {"<div class='line'><strong>Por que importa:</strong> " + why + "</div>" if why else ""}
                <div class="line"><strong>Recomendação:</strong> {reco}</div>
              </span>
            </span>
            """

            log_rows.append(f"""
            <tr>
                <td class="nowrap">{fid}</td>
                <td>{title}</td>
                <td class="nowrap">{category}</td>
                <td class="nowrap"><span class="badge {sev_class}">{html.escape(severity)}</span></td>
                <td>
                    <div><strong>Fonte:</strong> {source}</div>
                    <div><strong>Janela:</strong> {time_range}</div>
                </td>
                <td><pre>{evidence}</pre></td>
                <td class="nowrap center">{details_html}</td>
                <td><pre>{example or "—"}</pre></td>
                <td>{refs_html or "—"}</td>
            </tr>
            """)

        log_table = f"""
        <table>
            <thead>
                <tr>
                    <th class="nowrap">ID</th>
                    <th>Título</th>
                    <th class="nowrap">Categoria</th>
                    <th class="nowrap">Severidade</th>
                    <th>Local</th>
                    <th>Snippet</th>
                    <th class="nowrap center">Detalhes</th>
                    <th>Exemplo</th>
                    <th>Referências</th>
                </tr>
            </thead>
            <tbody>
                {''.join(log_rows) if log_rows else '<tr><td colspan="9" class="center muted">Sem achados de logs.</td></tr>'}
            </tbody>
        </table>
        """

        code_section = ""
        if isinstance(result, dict) and ("summary" in result or "findings" in result):
            code_section = f"""
            <h1>Resultado do Code Review</h1>
            <table>
                <tr>
                    <td><strong>Resumo:</strong></td>
                    <td>
                        <div><strong>Modelo (Code):</strong> {html.escape(code_model)}</div>
                        <div><strong>Modelo (Security):</strong> {html.escape(security_model)}</div>
                        <div><strong>Temperatura:</strong> {html.escape(str(temperature))}</div>
                        <div><strong>Case ID:</strong> {html.escape(case_id or "-")}</div>
                        <div><strong>Risco:</strong> <span class="badge {sev_class_map.get(risk, 'low')}">{html.escape(risk or "N/A")}</span></div>
                        <div><strong>Findings:</strong> {len(findings) if isinstance(findings, list) else 0}</div>
                        <div style="margin-top:6px;">{html.escape(overall) or "<span class='muted'>Sem resumo disponível.</span>"}</div>
                    </td>
                </tr>
                <tr>
                    <td colspan="2"><strong>Achados (Code Review):</strong><br/>{code_table}</td>
                </tr>
            </table>
            """

        security_section = ""
        if isinstance(security, dict) and (sec_summary or sec_findings):
            security_section = f"""
            <h1>Resultado do Security Review</h1>
            <table>
                <tr>
                    <td><strong>Resumo:</strong></td>
                    <td>
                        <div><strong>Risco:</strong> <span class="badge {sev_class_map.get(sec_risk, 'low')}">{html.escape(sec_risk or "N/A")}</span></div>
                        <div><strong>Findings:</strong> {len(sec_findings) if isinstance(sec_findings, list) else 0}</div>
                        <div style="margin-top:6px;">{html.escape(sec_overall) or "<span class='muted'>Sem resumo disponível.</span>"}</div>
                        {threat_chip}
                    </td>
                </tr>
                <tr>
                    <td colspan="2"><strong>Achados (Security Review):</strong><br/>{sec_table}</td>
                </tr>
            </table>
            """

        logs_section = ""
        if isinstance(log_review, dict) and (log_summary or log_findings):
            logs_section = f"""
            <h1>Resultado do Log Review</h1>
            <table>
                <tr>
                    <td><strong>Resumo:</strong></td>
                    <td>
                        <div><strong>Severidade do Incidente:</strong> <span class="badge {sev_class_map.get(log_risk, 'low')}">{html.escape(log_risk or "N/A")}</span></div>
                        <div><strong>Findings:</strong> {len(log_findings) if isinstance(log_findings, list) else 0}</div>
                        <div style="margin-top:6px;">{html.escape(log_overall) or "<span class='muted'>Sem resumo disponível.</span>"}</div>
                    </td>
                </tr>
                <tr>
                    <td colspan="2"><strong>Achados (Log Review):</strong><br/>{log_table}</td>
                </tr>
            </table>
            """

        html_page = f'''
        <!DOCTYPE html>
        <html>
        <head><title>Resultado do Code, Security & Log Review</title>{CSS_STYLE}</head>
        <body>
        {code_section}
        {security_section}
        {logs_section}

        <table>
            <tr>
                <td colspan="2">
                    <details>
                        <summary><strong>JSON completo (debug)</strong></summary>
                        <pre>{html.escape(result_json_str)}</pre>
                    </details>
                </td>
            </tr>
            <tr>
                <td colspan="2" class="center"><a href="/form_code.html">⬅ Voltar</a></td>
            </tr>
        </table>
        </body>
        </html>
        '''
        return html_page
