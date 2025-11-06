"""Settings tab."""

import os
from pathlib import Path

import streamlit as st


def render(tab, ctx):
    """Render the Settings tab."""
    default_xsd_path = ctx["DEFAULT_XSD_PATH"]
    default_xsl_path = ctx["DEFAULT_XSL_PATH"]
    load_qudt = ctx["load_qudt"]

    with tab:
        st.markdown("### Settings")
        if "settings_xsd_path" not in st.session_state:
            st.session_state.settings_xsd_path = default_xsd_path
        if "settings_xsl_path" not in st.session_state:
            st.session_state.settings_xsl_path = default_xsl_path
        if "settings_qudt_path" not in st.session_state:
            st.session_state.settings_qudt_path = os.environ.get("QUDT_TTL_PATH", "")

        colA, _ = st.columns([2, 1])
        with colA:
            xsd_in = st.text_input("XSD Path", st.session_state.settings_xsd_path)
            xsl_in = st.text_input("XSL Path", st.session_state.settings_xsl_path)
            qudt_in = st.text_input("QUDT TTL Path", st.session_state.settings_qudt_path)
            if st.button("Apply Paths", key="apply_paths_btn"):
                os.environ["DRMD_XSD_PATH"] = xsd_in
                os.environ["DRMD_XSL_PATH"] = xsl_in
                if qudt_in:
                    os.environ["QUDT_TTL_PATH"] = qudt_in
                ctx["update_paths"](xsd_in, xsl_in)
                try:
                    load_qudt.clear()  # type: ignore[attr-defined]
                    ctx["refresh_qudt"]()
                except Exception:
                    pass
                st.success("Paths updated")

        st.markdown("---")
        st.markdown("### Diagnostics")
        if st.button("Run Diagnostics", key="run_diagnostics"):
            from lxml import etree as _etree
            import xmlschema as _xmlschema

            st.write(f"XSD: `{default_xsd_path}`")
            st.write(f"XSL: `{default_xsl_path}`")
            st.write(f"QUDT TTL: `{os.environ.get('QUDT_TTL_PATH','')}`")

            xsd_ok = False
            xsd_err = None
            try:
                _schema_doc = _etree.parse(default_xsd_path)
                _schema = _etree.XMLSchema(_schema_doc)
                xsd_ok = True
            except Exception as exc:  # pragma: no cover - surfaced via UI
                xsd_err = str(exc)
            st.write(f"XSD compile: {'✅' if xsd_ok else '❌'}")
            if xsd_err:
                st.code(xsd_err)

            xsl_ok = False
            xsl_err = None
            try:
                _etree.XSLT(_etree.parse(default_xsl_path))
                xsl_ok = True
            except Exception as exc:  # pragma: no cover - surfaced via UI
                xsl_err = str(exc)
            st.write(f"XSLT compile: {'✅' if xsl_ok else '❌'}")
            if xsl_err:
                st.code(xsl_err)

            try:
                xsd_dir = Path(default_xsd_path).resolve().parent
                version_dir = xsd_dir.parent
                xml_dir = version_dir / "xml"
                examples = sorted([str(p) for p in xml_dir.glob("*.xml")])
            except Exception:
                examples = []

            if examples:
                st.write("Example XML validation:")
            if xsd_ok:
                try:
                    schema = _xmlschema.XMLSchema(default_xsd_path)
                except Exception:
                    schema = None
                for ex in examples:
                    try:
                        _schema.assertValid(_etree.parse(ex))
                        st.write(f"- ✅ Valid: `{ex}`")
                    except Exception as ve:
                        st.write(f"- ❌ Invalid: `{ex}`")
                        st.code(str(ve))
                        if schema is not None:
                            for err in schema.iter_errors(ex):
                                st.code(str(err))
            else:
                for ex in examples:
                    st.write(f"- ⚠️ Skipped (schema failed): `{ex}`")
        else:
            st.info("Click 'Run Diagnostics' to compile schema/XSL and validate bundled example XML files.")
