"""Statements tab."""

import streamlit as st


def render(tab, ctx):
    """Render the Statements tab."""
    is_read_only_mode = ctx["is_read_only_mode"]

    with tab:
        with st.expander("ISO 17034 Statements", expanded=True):
            official_statements = st.session_state.official_statements

            def update_statement(key: str, label: str, field_type: str = "text_area"):
                widget = getattr(st, field_type)
                content = widget(
                    label,
                    value=official_statements.get(key, {}).get("content", ""),
                    key=f"official_content_{key}",
                    disabled=is_read_only_mode(),
                )
                official_statements[key] = {"name": label, "content": content}

            update_statement("intendedUse", "Intended Use")
            update_statement("commutability", "Commutability")
            update_statement("storageInformation", "Storage Information")
            update_statement("instructionsForHandlingAndUse", "Instructions For Handling And Use")
            update_statement("metrologicalTraceability", "Metrological Traceability")
            update_statement("healthAndSafetyInformation", "Health And Safety Information")
            update_statement("subcontractors", "Subcontractors")
            update_statement("legalNotice", "Legal Notice")
            update_statement("referenceToCertificationReport", "Reference To Certification Report")

        with st.expander("Other Statements", expanded=True):
            for idx, cs in enumerate(st.session_state.custom_statements):
                with st.container():
                    cs_name = st.text_input(
                        f" Statement {idx+1} - Name",
                        value=cs.get("name", "").strip(),
                        key=f"cs_name_{idx}",
                        disabled=is_read_only_mode(),
                    )
                    cs_content = st.text_area(
                        f" Statement {idx+1} - Content",
                        value=cs.get("content", "").strip(),
                        key=f"cs_content_{idx}",
                        disabled=is_read_only_mode(),
                    )
                    st.session_state.custom_statements[idx] = {"name": cs_name, "content": cs_content}
                    if st.button(f"Remove", key=f"remove_cs_{idx}", disabled=is_read_only_mode()):
                        st.session_state.custom_statements.pop(idx)
                        st.rerun()
            if st.button("Add Statement", key="add_cs", disabled=is_read_only_mode()):
                st.session_state.custom_statements.append({"name": "", "content": ""})
                st.rerun()
