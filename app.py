from __future__ import annotations

import math
import os
import tempfile
from pathlib import Path
from typing import Any

import streamlit as st
from dotenv import load_dotenv

from src.graph import stream_analysis
from src.tools.portfolio_tool import read_portfolio_file


ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
AGENTS = {
    "read_portfolio_agent": ("Lecteur de portefeuille", "Valide les positions"),
    "search_agent": ("Recherche marché", "Cours et actualités sourcés"),
    "doc_writer_agent": ("Rédacteur de rapport", "Rapport anglais vérifié"),
}

load_dotenv(ROOT / ".env")
st.set_page_config(
    page_title="Northstar — Analyse de portefeuille",
    page_icon="✳",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Mono:wght@400;500&family=DM+Sans:wght@400;500;600;700&family=Manrope:wght@400;500;600;700;800&display=swap');
    :root { --ink:#14231f; --muted:#75817b; --paper:#f5f6f2; --line:#e6e9e3; --green:#245e4b; --mint:#e7f2eb; --orange:#b77a38; }
    html, body, [class*="css"] { font-family:'DM Sans',sans-serif; color:var(--ink); }
    .stApp { background:var(--paper); }
    [data-testid="stSidebar"] { background:#172a25; border-right:0; }
    [data-testid="stSidebar"] * { color:#e7eee8; }
    [data-testid="stSidebar"] .stCaption { color:#aab8af!important; }
    [data-testid="stSidebar"] [data-baseweb="select"] > div { background:#203730; border-color:#355046; }
    .block-container { max-width:1420px; padding-top:2rem; padding-bottom:3rem; }
    h1,h2,h3 { font-family:'Manrope',sans-serif; letter-spacing:-.04em; }
    .eyebrow { font:500 11px 'DM Mono',monospace; color:#728078; letter-spacing:.13em; text-transform:uppercase; }
    .hero { display:flex; align-items:flex-start; justify-content:space-between; margin:4px 0 24px; }
    .hero h1 { font-size:34px; margin:6px 0 5px; font-weight:700; color:#183129; }
    .hero p { color:#77817c; margin:0; font-size:14px; }
    .live-pill { display:inline-flex; gap:8px; align-items:center; background:#e9f2ec; color:#32614d; border:1px solid #d5e5d9; padding:8px 12px; border-radius:20px; font:500 11px 'DM Mono',monospace; }
    .dot { width:7px; height:7px; border-radius:50%; background:#4d9c6e; display:inline-block; }
    .metric-card { background:#fff; border:1px solid var(--line); border-radius:13px; padding:16px 18px; min-height:94px; }
    .metric-label { color:#78827c; font-size:11px; font-weight:600; text-transform:uppercase; letter-spacing:.08em; }
    .metric-value { color:#19352b; font:700 25px 'Manrope',sans-serif; margin-top:6px; letter-spacing:-.04em; }
    .section-label { font:500 11px 'DM Mono',monospace; color:#7b867f; letter-spacing:.1em; text-transform:uppercase; margin:14px 0 10px; }
    .agent-card { background:#fff; border:1px solid var(--line); border-radius:12px; padding:13px 15px; min-height:91px; }
    .agent-card.done { border-color:#cfe1d4; background:#f7fbf7; }
    .agent-card.active { border-color:#dec9a8; background:#fffbf5; }
    .agent-title { font-weight:700; font-size:13px; color:#20382f; margin-bottom:5px; }
    .agent-sub { font-size:11px; color:#87918b; }
    .agent-state { font:500 10px 'DM Mono',monospace; margin-top:11px; color:#87918b; text-transform:uppercase; letter-spacing:.08em; }
    .agent-card.done .agent-state { color:#3e8058; }
    .agent-card.active .agent-state { color:#ac773e; }
    .timeline-item { border-left:1px solid #dce3db; margin-left:6px; padding:0 0 17px 17px; position:relative; }
    .timeline-item:before { content:''; position:absolute; width:8px; height:8px; border-radius:50%; background:#4a8c68; left:-4px; top:4px; }
    .timeline-time { color:#909a94; font:10px 'DM Mono',monospace; }
    .timeline-text { color:#31463d; font-size:12px; margin-top:3px; line-height:1.55; }
    div[data-testid="stMetric"] { background:#fff; border:1px solid var(--line); border-radius:12px; padding:12px 14px; }
    div[data-testid="stMetricLabel"] { color:#78827c; }
    .stButton > button[kind="primary"] { background:#245e4b; border-color:#245e4b; color:#fff; border-radius:9px; font-weight:600; }
    .stButton > button[kind="primary"]:hover { background:#194a39; border-color:#194a39; }
    .stTabs [data-baseweb="tab-list"] { gap:22px; border-bottom:1px solid #e1e6df; }
    .stTabs [data-baseweb="tab"] { padding:10px 2px; }
    footer { visibility:hidden; }
    </style>
    """,
    unsafe_allow_html=True,
)


def _render_agent_graph(statuses: dict[str, str]) -> None:
    columns = st.columns([1, 0.14, 1, 0.14, 1])
    keys = list(AGENTS)
    for index, key in enumerate(keys):
        title, subtitle = AGENTS[key]
        status = statuses.get(key, "En attente")
        style = "done" if status == "Terminé" else ("active" if status == "En cours" else "")
        with columns[index * 2]:
            st.markdown(
                f"""
                <div class="agent-card {style}">
                  <div class="agent-title">{title}</div>
                  <div class="agent-sub">{subtitle}</div>
                  <div class="agent-state">● &nbsp;{status}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        if index < len(keys) - 1:
            with columns[index * 2 + 1]:
                st.markdown(
                    "<div style='text-align:center;color:#a6b2aa;padding-top:30px'>→</div>",
                    unsafe_allow_html=True,
                )


def _render_timeline(events: list[str]) -> None:
    if not events:
        st.caption("Les décisions et recherches apparaîtront ici au lancement.")
        return
    for index, text in enumerate(reversed(events)):
        st.markdown(
            f'<div class="timeline-item"><div class="timeline-time">'
            f'ÉTAPE {len(events) - index:02d}</div><div class="timeline-text">'
            f"{text}</div></div>",
            unsafe_allow_html=True,
        )


def _render_report(result: dict[str, Any]) -> None:
    report = result.get("report", "")
    if report:
        st.markdown(report)
        st.download_button(
            "Télécharger le rapport Markdown",
            data=report,
            file_name="portfolio-analysis.md",
            mime="text/markdown",
        )
    else:
        st.info("Lancez une analyse pour générer le rapport.")


def _run_analysis(
    portfolio_path: Path,
    mock_mode: bool,
    query: str,
    source_label: str,
) -> None:
    statuses = {key: "En attente" for key in AGENTS}
    events: list[str] = []
    result: dict[str, Any] = {}
    graph_slot = st.empty()
    timeline_slot = st.empty()
    counter_slot = st.empty()
    progress = st.progress(0, text="Initialisation du superviseur…")
    total_steps = len(AGENTS)
    statuses["read_portfolio_agent"] = "En cours"
    with graph_slot.container():
        _render_agent_graph(statuses)
    with timeline_slot.container():
        _render_timeline(events)

    with st.spinner("Les agents analysent le portefeuille…"):
        try:
            for update in stream_analysis(str(portfolio_path), query, mock_mode):
                for node, node_result in update.items():
                    if node == "team_supervisor":
                        continue
                    if node not in AGENTS:
                        continue
                    result.update(node_result)
                    statuses[node] = "Terminé"
                    next_agent = {
                        "read_portfolio_agent": "search_agent",
                        "search_agent": "doc_writer_agent",
                    }.get(node)
                    if next_agent:
                        statuses[next_agent] = "En cours"
                    completed = sum(value == "Terminé" for value in statuses.values())
                    progress.progress(
                        min(completed / total_steps, 1.0),
                        text=f"{AGENTS[node][0]} — terminé",
                    )
                    if node == "read_portfolio_agent":
                        summary = result.get("portfolio_summary", {})
                        invested = summary.get("total_invested")
                        events.append(
                            f"Portefeuille validé : {summary.get('position_count', 0)} "
                            f"positions, investissement déclaré de "
                            f"{invested:,.2f}."
                            if invested is not None
                            else "Portefeuille validé : total non calculable avec les devises ou montants fournis."
                        )
                        for error in result.get("errors", []):
                            events.append(f"Validation : {error}")
                    elif node == "search_agent":
                        for quote in result.get("market_data", []):
                            if quote.get("price"):
                                label = "cours simulé" if quote.get("is_mock") else "cours vérifié"
                                events.append(
                                    f"{label.capitalize()} {quote['symbol']} : "
                                    f"{quote['price']:,.2f} {quote.get('currency', '')} "
                                    f"— {quote.get('source', 'source indisponible')}."
                                )
                            elif quote.get("error"):
                                events.append(f"{quote['symbol']} : {quote['error']}")
                        for item in result.get("market_insights", []):
                            if item.get("url"):
                                events.append(
                                    f"Recherche d’actualité : {item.get('title', 'Résultat')} "
                                    f"— {item['url']}"
                                )
                        if not any(item.get("url") for item in result.get("market_insights", [])):
                            events.append("Aucune actualité externe vérifiable n’a été récupérée.")
                    elif node == "doc_writer_agent":
                        events.append("Rapport anglais assemblé à partir des données validées.")
                    graph_slot.empty()
                    with graph_slot.container():
                        _render_agent_graph(statuses)
                    timeline_slot.empty()
                    with timeline_slot.container():
                        _render_timeline(events)
                    quote_count = sum(
                        bool(item.get("price")) for item in result.get("market_data", [])
                    )
                    citation_count = sum(
                        bool(item.get("source_url")) for item in result.get("market_data", [])
                    ) + sum(bool(item.get("url")) for item in result.get("market_insights", []))
                    counter_slot.empty()
                    with counter_slot.container():
                        a, b, c = st.columns(3)
                        a.metric("Positions lues", result.get("portfolio_summary", {}).get("position_count", 0))
                        b.metric("Cours exploitables", quote_count)
                        c.metric("Sources marché", citation_count)
            st.session_state["analysis_result"] = result
            st.session_state["analysis_events"] = events
            st.session_state["analysis_source"] = source_label
            progress.progress(1.0, text="Analyse terminée")
        except Exception as exc:
            progress.empty()
            st.error(f"L’analyse a échoué : {exc}")
            st.session_state["analysis_result"] = {}
            st.session_state["analysis_events"] = events
            st.session_state["analysis_source"] = source_label


def main() -> None:
    with st.sidebar:
        st.markdown(
            "<div style='font:800 18px Manrope,sans-serif;letter-spacing:-.04em'>"
            "✳ NORTHSTAR</div><div class='eyebrow' style='margin:5px 0 24px;color:#99aaa0'>"
            "PORTFOLIO INTELLIGENCE</div>",
            unsafe_allow_html=True,
        )
        st.markdown("#### Votre analyse")
        paths = sorted(DATA_DIR.glob("*.json"))
        if not paths:
            st.error("Ajoutez un fichier JSON dans le dossier data/.")
            return
        selected = st.selectbox("Portefeuille dans data/", paths, format_func=lambda p: p.name)
        uploaded = st.file_uploader(
            "Ou importer un fichier JSON",
            type=["json"],
            help="Le fichier importé est analysé temporairement et n’est pas conservé.",
        )
        mock_mode = st.toggle(
            "Mode simulation hors ligne",
            value=True,
            help="Utilise des cours d’exemple clairement identifiés, sans requête réseau.",
        )
        if mock_mode:
            st.caption("Aucune clé API ni connexion requise. Les cours simulés ne sont pas réels.")
        elif not os.getenv("TAVILY_API_KEY"):
            st.caption("Cours en ligne activés. Ajoutez TAVILY_API_KEY pour rechercher les actualités.")
        query = st.text_input("Question d’analyse", value="Assess diversification and risk")
        launch = st.button("Lancer l’analyse", type="primary", width="stretch")
        st.divider()
        st.caption("Les rapports sont générés en anglais. Interface et suivi en français.")
        st.caption("Les analyses ne constituent pas un conseil financier.")

    if uploaded is not None and launch:
        temp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="wb", suffix=".json", delete=False, dir=ROOT
            ) as temp_file:
                temp_file.write(uploaded.getvalue())
                temp_path = Path(temp_file.name)
            _run_analysis(temp_path, mock_mode, query, uploaded.name)
        finally:
            if temp_path and temp_path.exists():
                temp_path.unlink()
    elif launch:
        _run_analysis(selected, mock_mode, query, selected.name)

    result = st.session_state.get("analysis_result", {})
    source_label = uploaded.name if uploaded is not None else selected.name
    if st.session_state.get("analysis_source") not in (None, source_label):
        result = {}
        st.session_state["analysis_result"] = {}
        st.session_state["analysis_events"] = []
    positions, input_errors = read_portfolio_file(selected)
    if result.get("portfolio") is not None:
        positions = result["portfolio"]
        input_errors = result.get("errors", [])
    st.markdown(
        """
        <div class="hero">
          <div><div class="eyebrow">ESPACE D’ANALYSE &nbsp; / &nbsp; MARCHÉS</div>
          <h1>Votre portefeuille, en perspective.</h1>
          <p>Une lecture structurée, des données vérifiées et des sources visibles.</p></div>
          <div class="live-pill"><span class="dot"></span> SYSTÈME OPÉRATIONNEL</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    summary = result.get("portfolio_summary")
    if summary is None and not input_errors:
        from src.tools.portfolio_tool import summarize_portfolio

        summary = summarize_portfolio(positions)
    summary = summary or {"position_count": 0, "total_invested": 0, "concentration": 0, "sector_weights": {}}
    quotes = result.get("market_data", [])
    usable_quotes = [item for item in quotes if item.get("price")]
    kpi_columns = st.columns(4)
    values = [
        ("POSITIONS", str(summary.get("position_count", 0))),
        (
            "INVESTISSEMENT DÉCLARÉ",
            (
                f"{summary['total_invested']:,.2f}"
                if summary.get("total_invested") is not None
                else "Non calculé"
            ),
        ),
        ("SECTEURS", str(len(summary.get("sector_weights", {})))),
        ("COURS SOURCÉS", str(len(usable_quotes))),
    ]
    for column, (label, value) in zip(kpi_columns, values):
        with column:
            st.markdown(
                f'<div class="metric-card"><div class="metric-label">{label}</div>'
                f'<div class="metric-value">{value}</div></div>',
                unsafe_allow_html=True,
            )

    st.markdown('<div class="section-label">Portefeuille suivi</div>', unsafe_allow_html=True)
    tab_portfolio, tab_workflow, tab_report = st.tabs(
        ["Vue d’ensemble", "Workflow multi-agent", "Rapport final"]
    )
    with tab_portfolio:
        if input_errors:
            for error in input_errors:
                st.error(error)
        col_holdings, col_sectors = st.columns([1.45, 1])
        with col_holdings:
            st.markdown("#### Positions")
            if positions:
                quote_map = {item["symbol"]: item for item in quotes if item.get("price")}
                rows = []
                for position in positions:
                    quote = quote_map.get(position["symbol"], {})
                    current_value = (
                        position["quantity"] * quote["price"] if quote else None
                    )
                    if current_value is not None and not math.isfinite(current_value):
                        current_value = None
                    rows.append(
                        {
                            "Actif": position["symbol"],
                            "Secteur": position["sector"],
                            "Quantité": position["quantity"],
                            "Coût investi": (
                                f"{position['total_invested']:,.2f} "
                                f"{position.get('currency', '')}"
                            ),
                            "Cours": (
                                f"{quote['price']:,.2f} {quote.get('currency', '')}"
                                if quote
                                else "Non vérifié"
                            ),
                            "Valeur estimée": (
                                f"{current_value:,.2f} {quote.get('currency', '')}"
                                if current_value is not None
                                else "—"
                            ),
                            "Source": quote.get("source", "—"),
                            "Lien source": (
                                quote.get("source_url", "")
                                if quote.get("source_url", "").startswith("https://")
                                else None
                            ),
                        }
                    )
                st.dataframe(
                    rows,
                    width="stretch",
                    hide_index=True,
                    column_config={
                        "Lien source": st.column_config.LinkColumn(
                            "Lien source", display_text="Ouvrir la source"
                        )
                    },
                )
            else:
                st.info("Aucune position valide dans le fichier sélectionné.")
        with col_sectors:
            st.markdown("#### Répartition sectorielle")
            if summary.get("sector_weights"):
                st.bar_chart(summary["sector_weights"], horizontal=True, color="#3f8163")
                st.caption("Calculée à partir du coût investi fourni dans le fichier.")
            if result.get("errors"):
                with st.expander("Notes de validation et disponibilité"):
                    for error in result["errors"]:
                        st.warning(error)
    with tab_workflow:
        st.markdown("#### Graphe d’exécution")
        statuses = {
            "read_portfolio_agent": (
                "Terminé" if "portfolio" in result else "En attente"
            ),
            "search_agent": (
                "Terminé" if "market_data" in result else "En attente"
            ),
            "doc_writer_agent": (
                "Terminé" if "report" in result else "En attente"
            ),
        }
        _render_agent_graph(statuses)
        st.markdown("#### Chronologie des décisions et recherches")
        _render_timeline(st.session_state.get("analysis_events", []))
        st.markdown("#### Couverture")
        quote_count = len(usable_quotes)
        source_count = sum(bool(item.get("source_url")) for item in usable_quotes) + sum(
            bool(item.get("url")) for item in result.get("market_insights", [])
        )
        metrics = st.columns(3)
        metrics[0].metric("Positions lues", summary.get("position_count", 0))
        metrics[1].metric("Cours exploitables", quote_count)
        metrics[2].metric("Sources marché", source_count)
        st.caption(
            "Chaque cours du rapport est relié à sa source. Les cours de simulation "
            "sont marqués explicitement et ne représentent pas des prix réels."
        )
    with tab_report:
        _render_report(result)


if __name__ == "__main__":
    main()
