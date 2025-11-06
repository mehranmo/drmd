"""Help tab."""

from pathlib import Path

import streamlit as st


def render(tab, ctx):
    """Render the Help tab."""
    with tab:
        help_path = Path(__file__).resolve().parents[2] / "docs" / "help.md"
        try:
            st.markdown(help_path.read_text(encoding="utf-8"))
            st.markdown("---")
        except Exception as exc:  # pragma: no cover - Streamlit surface
            st.warning(f"Could not load help markdown from `{help_path}`.\n{exc}")

        st.markdown(
            "#### Application Overview  \n"
            "The DRMD Generator is a Streamlit-based tool for creating **Digital Reference Material Documents** "
            "that conform to the DRMD XML schema. It walks you through each section of a Reference Material "
            "Certificate—metadata, materials, measurement properties, statements, signatures, and export."
        )

        st.markdown(
            "#### Main Sections  \n"
            "- **Administrative Data**: Document title, persistent identifier, document identifiers, validity, "
            "producer and responsible-person details.  \n"
            "- **Materials**: Define materials, their class, sample size, quantities and identifiers.  \n"
            "- **Properties**: Specify property sets, certified values, uncertainties, and units.  \n"
            "- **Statements**: Capture official statements and add any custom notes.  \n"
            "- **Comments & Documents**: Attach external files or free-form remarks.  \n"
            "- **Digital Signature**: Apply XML Signature, e-seal, and timestamp options.  \n"
            "- **Validate & Export**: Run schema validation (drmd.xsd) and download your finished XML.  \n"
            "- **Help**: Reference material you're reading now."
        )

        st.markdown(
            "#### Schema Mapping  \n"
            "All fields map 1:1 to elements in **drmd.xsd**. "
            "Key top-level XML elements are:  \n"
            "- `<digitalReferenceMaterialDocument>` (root)  \n"
            "- `<administrativeData>` with identifiers, validity, producer, and responsible persons  \n"
            "- `<materials>` with `<material>` entries  \n"
            "- `<measurementResults>` for property sets  \n"
            "- `<statements>` for official and custom statements  \n"
            "- `<ds:Signature>`: optional XML Digital Signature nodes."
        )

        st.markdown(
            "#### How to Use  \n"
            "1. **Load** an existing DRMD XML (optional).  \n"
            "2. Work through each tab, filling in required fields.  \n"
            "3. Generate or supply a Persistent Identifier.  \n"
            "4. In **Validate & Export**, validate and download your XML."
        )

        st.markdown(
            "#### Dependencies  \n"
            "- Python 3.8+  \n"
            "- `streamlit`  \n"
            "- `pandas`  \n"
            "- `rdflib`  \n"
            "- `xmlschema`  \n"
            "- `lxml`"
        )

        st.markdown(
            "#### External Standards  \n"
            "- Based on the Digital Calibration Certificate (DCC) schema.  \n"
            "- Conforms to **ISO 33401** for reference material certificates."
        )

        st.markdown(
            "#### Further Documentation  \n"
            "- Full DRMD schema and docs: [link-to-drmd-documentation]  \n"
            "- Original DCC schema: [link-to-dcc-schema]"
        )
