"""Market overview, editable evidence, and on-demand research AI."""

import json
from datetime import date
from html import escape

import streamlit as st

from database.market_research import COMPARISON_SIZE, PAGE_SIZE, MarketResearch, valid_source_url
from database.market_seed import OPPORTUNITIES, SOURCES
from services import research_ai
from ui.components import heading


RECORD_TYPES = {"Research notes": "notes", "Competitors": "competitors", "Source links": "sources"}
NOTE_STATES = ("Observation", "Sourced", "Estimate", "Hypothesis")
PRICE_STATES = ("Unverified", "Published", "Estimate")


def _page(store, kind, key, size=PAGE_SIZE, label="Page"):
    rows, total_pages = store.page(kind, st.session_state.get(key, 1), size)
    if total_pages > 1:
        control, _ = st.columns([1, 3])
        control.number_input(label, min_value=1, max_value=total_pages, step=1, key=key)
    return rows


def _link(title, url, checked):
    title = escape(title)
    caption = f"{title} · {escape(checked)}"
    if not url or not valid_source_url(url):
        return caption
    return f'<a href="{escape(url, quote=True)}" target="_blank" rel="noopener noreferrer">{caption}</a>'


def _comparison(store):
    with st.container(key="market_comparison_panel"):
        heading("Competitor comparison", "Published prices are dated. Gaps are hypotheses to test.")
        records = _page(store, "competitors", "market_comparison_page", COMPARISON_SIZE)
        sources = store.source_facts(records)
        labels = ("Competitor", "Price", "Audience", "Features", "Gap hypothesis", "Sources")
        rows = []
        for record in records:
            linked = []
            for source_id in dict.fromkeys((record["source_id"], record["pricing_id"])):
                if source_id in sources:
                    source = sources[source_id]
                    linked.append(_link(source["title"], source["url"], source["source_date"]))
            price = f"{escape(record['price'])}<small>{escape(record['price_status'])} · {escape(record['reviewed_on'])}</small>"
            cells = [escape(record["title"]), price, escape(record["audience"]), escape(record["features"]),
                     escape(record["gap"]), "<br>".join(linked) or "No linked source"]
            rows.append("<tr>" + "".join(f"<td>{cell}</td>" for cell in cells) + "</tr>")
        headers = "".join(f'<th scope="col">{label}</th>' for label in labels)
        st.markdown(
            '<div class="market-comparison" tabindex="0" role="region" aria-label="Competitor comparison table">'
            f"<table><thead><tr>{headers}</tr></thead><tbody>{''.join(rows)}</tbody></table></div>",
            unsafe_allow_html=True,
        )


def _overview(store):
    overview, customers = st.columns(2)
    with overview.container(key="market_overview_panel"):
        heading("Market overview")
        st.markdown(
            "**13.8 crore** unique investors were registered on NSE in October 2026. "
            "This is an exchange registration count. Demand for this product still needs validation."
        )
        name, url, checked, _ = SOURCES["nse"]
        st.markdown(_link(name, url, checked), unsafe_allow_html=True)
    with customers.container(key="market_customers_panel"):
        heading("Target customers", "Proposed segments for Portfolio AI.")
        st.markdown(
            "- **Primary:** Self-directed Indian equity investors who review holdings, sector weights, and risk.\n"
            "- **Secondary:** Newer investors learning how to interpret portfolio metrics.\n"
            "- **Also worth testing:** Investors who prefer manual tracking across broker accounts."
        )

    _comparison(store)

    with st.container(key="market_opportunities_panel"):
        heading("Market opportunities", "Prioritized hypotheses based on the current product and comparison.")
        for title, hypothesis, experiment, source_key in OPPORTUNITIES:
            name, url, checked, _ = SOURCES[source_key]
            st.markdown(
                '<div class="market-opportunity">'
                f"<h3>{escape(title)}</h3><p>{escape(hypothesis)}</p>"
                f"<p><strong>Next step</strong> {escape(experiment)}</p>"
                f"<small>Comparison evidence · {_link(name, url, checked)}</small></div>",
                unsafe_allow_html=True,
            )


def _date_field(label, record, field):
    value = date.fromisoformat(record[field]) if record else date.today()
    return st.date_input(label, value=value).isoformat()


def _value(record, field):
    return record[field] if record else ""


def _source_options(store, kind, record):
    rows = _page(store, "sources", f"market_{kind}_source_page", label="Source page")
    source_rows = {item["id"]: item for item in rows}
    if record:
        fields = ("source_id", "pricing_id") if kind == "competitors" else ("source_id",)
        for field in fields:
            source_id = record[field]
            if source_id and source_id not in source_rows:
                source_rows[source_id] = store.get("sources", source_id)
    return {None: "No linked source", **{
        source_id: f"{row['title']} · {row['source_date']} [{source_id}]"
        for source_id, row in source_rows.items() if row
    }}


def _choose_source(label, options, saved_id):
    keys = list(options)
    return st.selectbox(label, keys, index=keys.index(saved_id or None), format_func=options.get)


def _source_fields(record):
    return {
        "title": st.text_input("Source title", _value(record, "title"), max_chars=96),
        "url": st.text_input("Source URL", _value(record, "url"), max_chars=500),
        "source_date": _date_field("Source date or date checked", record, "source_date"),
        "excerpt": st.text_area("Relevant excerpt", _value(record, "excerpt"), max_chars=1600),
    }


def _note_fields(record, options):
    return {
        "title": st.text_input("Note title", _value(record, "title"), max_chars=96),
        "body": st.text_area("Research note", _value(record, "body"), max_chars=3000),
        "observed_on": _date_field("Observation date", record, "observed_on"),
        "status": st.selectbox("Evidence label", NOTE_STATES, index=NOTE_STATES.index(record["status"]) if record else 0),
        "source_id": _choose_source("Evidence source", options, _value(record, "source_id")),
    }


def _competitor_fields(record, options):
    return {
        "title": st.text_input("Competitor name", _value(record, "title"), max_chars=96),
        "audience": st.text_input("Audience", _value(record, "audience"), max_chars=160),
        "price": st.text_input("Price and billing period", _value(record, "price"), max_chars=160),
        "features": st.text_area("Features", _value(record, "features"), max_chars=450),
        "gap": st.text_area("Gap hypothesis", _value(record, "gap"), max_chars=300),
        "reviewed_on": _date_field("Checked on", record, "reviewed_on"),
        "price_status": st.selectbox(
            "Price label", PRICE_STATES, index=PRICE_STATES.index(record["price_status"]) if record else 0,
        ),
        "source_id": _choose_source("Product source", options, _value(record, "source_id")),
        "pricing_id": _choose_source("Pricing source", options, _value(record, "pricing_id")),
    }


def _validate(kind, values):
    if not values["title"]:
        raise ValueError("Enter a title.")
    if kind == "notes":
        if not values["body"]:
            raise ValueError("Enter a research note.")
        if values["status"] == "Sourced" and not values["source_id"]:
            raise ValueError("Link a source or choose a different evidence label.")
    if kind == "competitors":
        if not all(values[field] for field in ("audience", "price", "features")):
            raise ValueError("Enter the audience, price, and features.")
        if values["price_status"] == "Published" and not (values["pricing_id"] or values["source_id"]):
            raise ValueError("Link a source for published pricing.")


def _research_library(store):
    label = st.radio("Record type", list(RECORD_TYPES), horizontal=True)
    kind = RECORD_TYPES[label]
    with st.container(key="market_library_panel"):
        heading(label)
        if saved := st.session_state.pop("market_saved", None):
            st.success(saved)

        records = _page(store, kind, f"market_{kind}_page")
        if records:
            table_fields = {
                "notes": ("title", "status", "observed_on", "body"),
                "competitors": ("title", "price", "price_status", "reviewed_on"),
                "sources": ("title", "source_date", "url"),
            }[kind]
            column_labels = {
                "title": "Title", "status": "Evidence label", "observed_on": "Observed", "body": "Excerpt",
                "price": "Price", "price_status": "Price label", "reviewed_on": "Checked",
                "source_date": "Source date", "url": "Source link",
            }
            st.dataframe(
                [{column_labels[field]: row[field][:180] if field == "body" else row[field] for field in table_fields}
                 for row in records],
                hide_index=True, use_container_width=True,
                column_config={"Source link": st.column_config.LinkColumn()} if kind == "sources" else None,
            )

        options = {None: "Add a new record", **{row["id"]: f"{row['title']} [{row['id']}]" for row in records}}
        selected = st.selectbox("Record to edit", list(options), format_func=options.get, key=f"market_edit_{kind}")
        record = next((row for row in records if row["id"] == selected), None)
        sources = _source_options(store, kind, record) if kind != "sources" else None

        with st.form(f"market_form_{kind}_{selected}", border=False):
            if kind == "notes":
                values = _note_fields(record, sources)
            elif kind == "competitors":
                values = _competitor_fields(record, sources)
            else:
                values = _source_fields(record)
            submitted = st.form_submit_button("Save record", type="primary")
        if submitted:
            values = {field: value.strip() if isinstance(value, str) else value for field, value in values.items()}
            try:
                _validate(kind, values)
                store.save(kind, values, selected)
            except ValueError as error:
                st.error(str(error))
            else:
                st.session_state.market_saved = "Research record saved."
                st.rerun()


def _show_result(result, mode):
    if result["insufficient"]:
        st.info("There isn’t enough saved evidence to support a complete result.")
    for item in result["items"]:
        references = ", ".join(item["references"])
        prefix = "Gap hypothesis · " if mode == "Find Market Gaps" else ""
        action = "Experiment" if mode == "Find Market Gaps" else "Next step"
        markup = f"<p>{escape(prefix + item['text'])} <strong>[{escape(references)}]</strong></p>"
        if item["next_step"]:
            markup += f"<p><strong>{action}</strong> {escape(item['next_step'])}</p>"
        st.markdown(markup, unsafe_allow_html=True)
    if result["sources"]:
        with st.expander("Sources used"):
            for ref, item in result["sources"].items():
                origin = (
                    _link(item["source_title"], item["url"], item["source_date"])
                    if item["source_title"] else "Saved workspace record · No external source"
                )
                if item.get("pricing_title"):
                    origin += " · Pricing: " + _link(item["pricing_title"], item["pricing_url"], item["pricing_date"])
                st.markdown(
                    f"<p><strong>[{escape(ref)}] {escape(item['title'])}</strong> · {escape(item['observed'])} "
                    f"· {escape(item['status'])}<br>{origin}</p>",
                    unsafe_allow_html=True,
                )


def _ai_tools(store):
    with st.container(key="market_ai_panel"):
        heading("Research AI", "Only selected excerpts are sent to the hosted provider when you generate a result.")
        mode = st.radio("AI tool", list(research_ai.TASKS), horizontal=True)
        enabled = research_ai.available()
        if not enabled:
            st.info("AI is unavailable. Set MARKET_AI_API_KEY or OPENAI_API_KEY to enable it. Saved research and briefs stay accessible.")
        with st.form(f"market_ai_{mode}", border=False):
            label = "Question" if mode == "Ask Your Research" else "Research focus (optional)"
            question = st.text_input(label, max_chars=research_ai.MAX_QUESTION_CHARS).strip()
            submitted = st.form_submit_button("Generate", disabled=not enabled, type="primary")

        if submitted:
            st.session_state.pop("market_latest_result", None)
            if mode == "Ask Your Research" and not question:
                st.error("Enter a question about your saved research.")
            else:
                with st.spinner("Reviewing saved research…"):
                    try:
                        model, result = research_ai.generate(mode, question, store.evidence(question))
                    except research_ai.ResearchAIError as error:
                        st.error(str(error))
                    else:
                        if mode == "AI Brief" and result["items"]:
                            store.save_brief(question[:80] or "Market research brief", model, result)
                            st.success("Brief saved to your library.")
                        st.session_state.market_latest_result = (mode, result)

        latest = st.session_state.get("market_latest_result")
        if latest and latest[0] == mode:
            _show_result(latest[1], mode)

    with st.container(key="market_briefs_panel"):
        heading("Saved briefs")
        briefs = _page(store, "briefs", "market_brief_page")
        if not briefs:
            st.caption("Generated briefs will appear here.")
            return
        options = {None: "Choose a brief", **{
            row["id"]: f"{row['title']} · {row['created_at']} [{row['id']}]" for row in briefs
        }}
        selected = st.selectbox("Open saved brief", list(options), format_func=options.get)
        if selected:
            brief = store.get("briefs", selected)
            st.caption(f"Generated {brief['created_at']} · {brief['model']}")
            _show_result(json.loads(brief["result"]), "AI Brief")


def render_market_intelligence(db_path):
    if "market_research" not in st.session_state:
        st.session_state.market_research = MarketResearch(db_path)
    store = st.session_state.market_research
    view = st.radio("Market intelligence view", ("Overview", "Research library", "AI tools"), horizontal=True)
    if view == "Overview":
        _overview(store)
    elif view == "Research library":
        _research_library(store)
    else:
        _ai_tools(store)
