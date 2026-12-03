"""Agateon v0.9.0 M3 Standalone Local Control-Plane Web UI (TAG0054 Wave 3).

Renders a zero-dependency, self-contained HTML5 dashboard served by `RuntimeHttpController`
and `LocalRuntimeHttpServer` (sharing the exact same `RuntimeEngine` as DSH, CLI, and MCP):
  - Task Header & Structured Intent / Outcome / Claims badges
  - WorkUnit View (ScopeSpec, dependencies, Dispatches, candidate IDs, artifacts)
  - Evidence & 4-State Assurance View (`PASS` / `FAIL` / `UNKNOWN` / `NEEDS_HUMAN_DECISION`)
  - Human Attention & Intervention Inbox (`APPROVE` / `REJECT` / `RETRY` action triggers)
  - Operational Event Timeline (monotonic `seq` stream)
"""

from __future__ import annotations

import html
from typing import Any
from urllib.parse import quote


def _esc(val: Any) -> str:
    return html.escape(str(val if val is not None else ""))


def render_task_dashboard_html(
    snapshot: dict[str, Any],
    all_tasks: list[dict[str, Any]] | None = None,
) -> str:
    """Render a complete standalone HTML page for a Task snapshot from `RuntimeHttpController`."""
    task_id = _esc(snapshot.get("task_id", "UNKNOWN"))
    title = _esc(snapshot.get("title", ""))
    status = _esc(snapshot.get("status", ""))
    profile_id = _esc(snapshot.get("profile_id", ""))
    profile_ver = _esc(snapshot.get("profile_version", ""))
    intent = snapshot.get("intent") or {}
    outcome = snapshot.get("outcome") or {}
    work_units = snapshot.get("work_units") or []
    attention_items = snapshot.get("attention_items") or []
    events = snapshot.get("events") or []

    switcher_links: list[str] = []
    for t_item in all_tasks or []:
        tid_raw = str(t_item.get("task_id", ""))
        tid_esc = _esc(tid_raw)
        tst_esc = _esc(t_item.get("status", ""))
        active_cls = " task-tab-active" if tid_raw == str(snapshot.get("task_id", "")) else ""
        switcher_links.append(
            f"<a class='task-tab{active_cls}' href='/ui/tasks/{quote(tid_raw, safe='')}'>"
            f"<code>{tid_esc}</code> <span class='badge'>{tst_esc}</span></a>"
        )
    switcher_html = (
        f"<nav id='task-switcher' aria-label='Tasks'><strong>Tasks ({len(switcher_links)}):</strong> "
        + " ".join(switcher_links)
        + "</nav>"
        if switcher_links
        else ""
    )

    claims_rows: list[str] = []
    for cl in outcome.get("claims") or []:
        cid = _esc(cl.get("claim_id", ""))
        stmt = _esc(cl.get("statement", ""))
        cst = _esc(cl.get("status", "UNVERIFIED"))
        refs = ", ".join(_esc(r) for r in (cl.get("evidence_refs") or []))
        claims_rows.append(
            f"<li class='claim-row' data-claim-id='{cid}'>"
            f"<strong>[{cid}]</strong> <span class='badge badge-{cst.lower()}'>{cst}</span> "
            f"{stmt} <em>(refs: {refs or 'none'})</em></li>"
        )
    claims_html = "".join(claims_rows) or "<li>No explicit claims declared.</li>"

    attn_rows: list[str] = []
    for item in attention_items:
        iid = _esc(item.get("item_id", ""))
        wid = _esc(item.get("wu_id", ""))
        cat = _esc(item.get("category", ""))
        summ = _esc(item.get("summary", ""))
        opts = [str(o) for o in (item.get("options") or [])]
        btns = " ".join(
            f"<button class='btn-action' data-wu='{wid}' data-decision='{_esc(opt)}' "
            f"onclick=\"resolveAttention(this.dataset.wu, this.dataset.decision)\">{_esc(opt)}</button>"
            for opt in opts
        )
        attn_rows.append(
            f"<div class='attention-card' data-item-id='{iid}' data-category='{cat}'>"
            f"<div><strong>[{cat}]</strong> WorkUnit <code>{wid}</code> — {summ}</div>"
            f"<div class='attention-actions'>{btns}</div>"
            f"</div>"
        )
    attn_html = "".join(attn_rows) or "<p class='empty-state'>Zero pending human interventions.</p>"

    wu_cards: list[str] = []
    for wu in work_units:
        wid = _esc(wu.get("wu_id", ""))
        obj = _esc(wu.get("objective", ""))
        wst = _esc(wu.get("status", ""))
        inc = ", ".join(_esc(p) for p in ((wu.get("scope") or {}).get("included_paths") or []))
        disps = wu.get("dispatches") or []
        assures = wu.get("assurances") or []

        disp_items = "".join(
            f"<li><code>{_esc(d.get('dispatch_id'))}</code> "
            f"attempt #{_esc(d.get('attempt_no'))} via <strong>{_esc(d.get('candidate_id'))}</strong> "
            f"({_esc(d.get('adapter_name'))}) &rarr; <span class='badge'>{_esc(d.get('status'))}</span></li>"
            for d in disps
        )
        assure_items = "".join(
            f"<li><code>{_esc(a.get('assurance_id'))}</code> verdict: "
            f"<strong class='verdict-{_esc(a.get('verdict')).lower()}'>{_esc(a.get('verdict'))}</strong> "
            f"(evidence items: {len(a.get('evidence') or [])})</li>"
            for a in assures
        )
        wu_cards.append(
            f"<article class='wu-card' data-wu-id='{wid}'>"
            f"<h3>WorkUnit <code>{wid}</code> — <span class='badge'>{wst}</span></h3>"
            f"<p>{obj}</p>"
            f"<p class='meta'>Scope included: <code>{inc or '*'}</code></p>"
            f"<h4>Dispatches</h4><ul>{disp_items or '<li>No dispatches</li>'}</ul>"
            f"<h4>Assurance &amp; Evidence</h4><ul>{assure_items or '<li>No assurance records</li>'}</ul>"
            f"</article>"
        )
    wu_html = "".join(wu_cards) or "<p>No WorkUnits planned yet.</p>"

    ev_rows = "".join(
        f"<tr data-seq='{_esc(ev.get('seq'))}'>"
        f"<td>{_esc(ev.get('seq'))}</td>"
        f"<td><code>{_esc(ev.get('ts'))}</code></td>"
        f"<td>{_esc(ev.get('entity_type'))}:{_esc(ev.get('entity_id'))}</td>"
        f"<td><strong>{_esc(ev.get('event_type'))}</strong></td>"
        f"</tr>"
        for ev in events
    )

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <title>Agateon v0.9.0 Control Plane — {task_id}</title>
  <style>
    body {{ font-family: system-ui, -apple-system, sans-serif; margin: 24px; color: #1e293b; background: #f8fafc; }}
    header {{ background: #0f172a; color: #f8fafc; padding: 16px 20px; border-radius: 8px; margin-bottom: 20px; }}
    section {{ background: #ffffff; border: 1px solid #e2e8f0; border-radius: 8px; padding: 16px 20px; margin-bottom: 16px; }}
    h1, h2, h3 {{ margin-top: 0; }}
    .badge {{ display: inline-block; padding: 2px 8px; border-radius: 4px; background: #e2e8f0; font-size: 12px; }}
    .attention-card {{ border-left: 4px solid #f59e0b; background: #fffbeb; padding: 12px; margin-bottom: 10px; }}
    .wu-card {{ border: 1px solid #cbd5e1; border-radius: 6px; padding: 12px; margin-bottom: 12px; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
    th, td {{ text-align: left; padding: 6px 8px; border-bottom: 1px solid #e2e8f0; }}
    button.btn-action {{ cursor: pointer; padding: 4px 10px; margin-right: 6px; border-radius: 4px; border: 1px solid #475569; }}
    nav#task-switcher {{ display: flex; flex-wrap: wrap; align-items: center; gap: 8px; background: #ffffff; border: 1px solid #e2e8f0; border-radius: 8px; padding: 10px 16px; margin-bottom: 16px; font-size: 13px; }}
    a.task-tab {{ text-decoration: none; color: #1e293b; padding: 4px 10px; border-radius: 6px; border: 1px solid #cbd5e1; background: #f8fafc; }}
    a.task-tab-active {{ border-color: #0f172a; background: #e2e8f0; font-weight: 600; }}
  </style>
</head>
<body>
  {switcher_html}
  <header id="task-header" data-task-id="{task_id}" data-task-status="{status}">
    <h1>Task {task_id}: {title}</h1>
    <div>Status: <span class="badge">{status}</span> | Profile: <code>{profile_id}@{profile_ver}</code></div>
    <div>Intent: {_esc(intent.get('raw_input', ''))}</div>
  </header>

  <section id="intervention-inbox">
    <h2>Intervention Inbox (Human Attention Queue)</h2>
    {attn_html}
  </section>

  <section id="claims-view">
    <h2>Outcome &amp; Claims Verification</h2>
    <ul>{claims_html}</ul>
  </section>

  <section id="work-units-view">
    <h2>WorkUnits &amp; Evidence Assurance</h2>
    {wu_html}
  </section>

  <section id="task-timeline">
    <h2>Operational Event Timeline</h2>
    <table>
      <thead><tr><th>Seq</th><th>Timestamp</th><th>Entity</th><th>Event</th></tr></thead>
      <tbody>{ev_rows}</tbody>
    </table>
  </section>

  <script>
    async function resolveAttention(wuId, decision) {{
      const resp = await fetch('/api/v1/attention/' + encodeURIComponent(wuId) + '/resolve', {{
        method: 'POST',
        headers: {{ 'Content-Type': 'application/json' }},
        body: JSON.stringify({{ decision: decision, operator_note: 'Resolved via Web UI' }})
      }});
      if (resp.ok) {{ window.location.reload(); }}
    }}
  </script>
</body>
</html>
"""
