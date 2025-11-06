"""Properties tab."""

from typing import Any

import pandas as pd
import streamlit as st


def render(tab, ctx):
    """Render the Properties tab."""
    is_read_only_mode = ctx["is_read_only_mode"]
    convert_to_dsi = ctx["convert_to_dsi"]
    create_empty_result = ctx["create_empty_result"]
    new_identifier = ctx["new_identifier"]

    with tab:
        for mp in st.session_state.materialProperties:
            mp_uuid = mp.get("uuid")
            with st.expander(mp.get("name"), expanded=True):
                col1, col2 = st.columns(2)
                with col1:
                    mp["id"] = st.text_input("ID (optional)", value=mp.get("id", ""), key=f"mp_id_{mp_uuid}")
                    st.text_input("Name", value=mp.get("displayName", ""), key=f"mp_name_{mp_uuid}", disabled=True)
                with col2:
                    mp["description"] = st.text_area("Description", value=mp.get("description", ""), key=f"mp_desc_{mp_uuid}")
                    mp["procedures"] = st.text_area("Procedures", value=mp.get("procedures", ""), key=f"mp_proc_{mp_uuid}")

                st.markdown("---")

                for res_idx, result in enumerate(mp.get("results", [])):
                    st.markdown(f"##### Table {res_idx + 1}")
                    c1, c2 = st.columns([4, 1])
                    with c1:
                        result["result_name"] = st.text_input(
                            "Table Name", value=result.get("result_name", ""), key=f"res_name_{mp_uuid}_{res_idx}"
                        )
                    with c2:
                        if st.button("Remove Table", key=f"remove_res_{mp_uuid}_{res_idx}", disabled=is_read_only_mode()):
                            mp["results"].pop(res_idx)
                            st.rerun()

                    result["description"] = st.text_area(
                        "Table Description", value=result.get("description", ""), key=f"res_desc_{mp_uuid}_{res_idx}"
                    )

                    current_df = result["quantities"].copy()
                    if not current_df.empty:
                        current_df["#"] = range(1, len(current_df) + 1)
                    else:
                        current_df["#"] = pd.Series(dtype="int")
                    original_df_for_comparison = current_df.copy()

                    editor_disabled: Any = ["#", "D-SI Unit", "Identifier Scheme", "Identifier Value", "Identifier Link"]
                    if is_read_only_mode():
                        editor_disabled = True

                    edited_df = st.data_editor(
                        current_df,
                        num_rows="dynamic",
                        hide_index=True,
                        disabled=editor_disabled,
                        key=f"quantities_{mp_uuid}_{res_idx}",
                    )

                    if len(edited_df) != len(original_df_for_comparison) or not edited_df.equals(original_df_for_comparison):
                        dsi_values = [convert_to_dsi(row.get("Value"), row.get("Unit")) for _, row in edited_df.iterrows()]
                        edited_df["D-SI Unit"] = dsi_values
                        if not edited_df.empty:
                            edited_df["#"] = range(1, len(edited_df) + 1)
                        else:
                            edited_df["#"] = pd.Series(dtype="int")
                        result["quantities"] = edited_df
                        st.rerun()

                    qlen = len(edited_df)
                    if qlen > 0:
                        st.markdown("###### Edit Identifiers for a Row")
                        sel = st.number_input(
                            "Select Row #",
                            min_value=1,
                            max_value=qlen,
                            step=1,
                            key=f"row_sel_{mp_uuid}_{res_idx}",
                        )
                        row_index = sel - 1

                        if "identifiers" not in result:
                            result["identifiers"] = [[] for _ in range(qlen)]
                        while len(result["identifiers"]) < qlen:
                            result["identifiers"].append([])

                        current_ids = result["identifiers"][row_index]
                        for pid_idx, pid in enumerate(current_ids):
                            cols_id = st.columns([2, 3, 4, 1])
                            pid["scheme"] = cols_id[0].text_input(
                                "Scheme",
                                pid.get("scheme", ""),
                                key=f"prop_scheme_{mp_uuid}_{res_idx}_{row_index}_{pid_idx}",
                            )
                            pid["value"] = cols_id[1].text_input(
                                "Value",
                                pid.get("value", ""),
                                key=f"prop_value_{mp_uuid}_{res_idx}_{row_index}_{pid_idx}",
                            )
                            pid["link"] = cols_id[2].text_input(
                                "Link",
                                pid.get("link", ""),
                                key=f"prop_link_{mp_uuid}_{res_idx}_{row_index}_{pid_idx}",
                            )
                            if cols_id[3].button(
                                "🗑️",
                                key=f"del_prop_id_{mp_uuid}_{res_idx}_{row_index}_{pid_idx}",
                                disabled=is_read_only_mode(),
                            ):
                                current_ids.pop(pid_idx)
                                st.rerun()

                        if st.button(
                            "Add Identifier for this Row",
                            key=f"add_prop_id_{mp_uuid}_{res_idx}_{row_index}",
                            disabled=is_read_only_mode(),
                        ):
                            current_ids.append(new_identifier())
                            st.rerun()

                        result["identifiers"][row_index] = current_ids
                        if not edited_df.empty:
                            if current_ids:
                                edited_df.loc[row_index, "Identifier Scheme"] = current_ids[0].get("scheme", "")
                                edited_df.loc[row_index, "Identifier Value"] = current_ids[0].get("value", "")
                                edited_df.loc[row_index, "Identifier Link"] = current_ids[0].get("link", "")
                            else:
                                edited_df.loc[row_index, ["Identifier Scheme", "Identifier Value", "Identifier Link"]] = ""
                        result["quantities"] = edited_df

                    st.markdown("---")
                    st.markdown("**Default Uncertainty Values:**")
                    col1, col2, col3 = st.columns([2, 2, 2])
                    with col1:
                        local_coverage_factor = st.number_input(
                            "Coverage Factor",
                            min_value=1.0,
                            max_value=10.0,
                            value=2.0,
                            step=0.1,
                            key=f"local_cf_{mp_uuid}_{res_idx}",
                        )
                    with col2:
                        local_coverage_probability = st.number_input(
                            "Probability",
                            min_value=0.0,
                            max_value=1.0,
                            value=0.95,
                            step=0.01,
                            key=f"local_cp_{mp_uuid}_{res_idx}",
                        )
                    with col3:
                        local_distribution = st.selectbox(
                            "Distribution",
                            ["normal", "log-normal", "uniform"],
                            index=0,
                            key=f"local_dist_{mp_uuid}_{res_idx}",
                        )

                    if st.button(
                        "Apply Defaults to All Rows",
                        key=f"apply_defaults_{mp_uuid}_{res_idx}",
                        disabled=is_read_only_mode(),
                    ):
                        if not edited_df.empty:
                            edited_df["Coverage Factor"] = local_coverage_factor
                            edited_df["Coverage Probability"] = local_coverage_probability
                            edited_df["Distribution"] = local_distribution
                            result["quantities"] = edited_df
                        st.rerun()

                    st.markdown("---")

                if st.button("Add Table", key=f"add_result_{mp_uuid}", disabled=is_read_only_mode()):
                    mp.setdefault("results", []).append(create_empty_result())
                    st.rerun()
