"""Comments & Documents tab."""

import base64
import xml.etree.ElementTree as ET

import streamlit as st


def render(tab, ctx):
    """Render the Comments & Documents tab."""
    is_read_only_mode = ctx["is_read_only_mode"]

    with tab:
        st.markdown("###### Comment")
        st.text_area(
            "Enter your comment",
            value=st.session_state.get("comment", ""),
            key="comment",
            disabled=is_read_only_mode(),
        )

        st.markdown("###### Upload Document")
        st.file_uploader(
            "Attach Document",
            type=["pdf", "doc", "docx", "txt"],
            key="attachment",
            disabled=is_read_only_mode(),
        )

        if st.session_state.get("embedded_files"):
            st.subheader("Existing Document from XML")
            file = st.session_state.embedded_files[0]
            col1, col2, col3 = st.columns([4, 2, 1])
            col1.markdown(f"📄 **{file['name']}**")
            col1.text(f"Type: {file['mimeType']}")
            col2.download_button(
                label="Download",
                data=file["data"],
                file_name=file["name"],
                mime=file["mimeType"],
                key="download_embedded",
            )
            if col3.button("❌ Remove", key="remove_embedded", disabled=is_read_only_mode()):
                st.session_state.embedded_files.pop(0)
                st.rerun()


def export_comment(ns_drmd: str):
    """Generate a single <comment> element if a comment is provided."""
    comment_text = st.session_state.get("comment", "").strip()
    if comment_text:
        comment_elem = ET.Element(f"{{{ns_drmd}}}comment")
        comment_elem.text = comment_text
        return comment_elem
    return None


def export_document(ns_drmd: str, ns_dcc: str):
    """Generate a single <document> element from the uploaded attachment or embedded files."""
    if st.session_state.get("attachment") is not None:
        uploaded_file = st.session_state.attachment
        file_content = uploaded_file.getvalue()
        encoded_content = base64.b64encode(file_content).decode("utf-8")
        doc_elem = ET.Element(f"{{{ns_drmd}}}document")
        ET.SubElement(doc_elem, f"{{{ns_dcc}}}fileName").text = uploaded_file.name
        ET.SubElement(doc_elem, f"{{{ns_dcc}}}mimeType").text = uploaded_file.type or "application/octet-stream"
        ET.SubElement(doc_elem, f"{{{ns_dcc}}}dataBase64").text = encoded_content
        return doc_elem

    if st.session_state.get("embedded_files"):
        file = st.session_state.embedded_files[0]
        doc_elem = ET.Element(f"{{{ns_drmd}}}document")
        ET.SubElement(doc_elem, f"{{{ns_dcc}}}fileName").text = file["name"]
        ET.SubElement(doc_elem, f"{{{ns_dcc}}}mimeType").text = file["mimeType"]
        ET.SubElement(doc_elem, f"{{{ns_dcc}}}dataBase64").text = base64.b64encode(file["data"]).decode("utf-8")
        return doc_elem
    return None
