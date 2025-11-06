"""Validate & Export tab."""

import xml.etree.ElementTree as ET

import streamlit as st


def render(tab, ctx):
    """Render the Validate & Export tab."""
    export_identifier_list = ctx["export_identifier_list"]
    export_material_properties = ctx["export_material_properties"]
    export_statements = ctx["export_statements"]
    export_comment = ctx["export_comment"]
    export_document = ctx["export_document"]
    xmlschema = ctx["xmlschema"]
    etree = ctx["etree"]
    default_xsd_path = ctx["DEFAULT_XSD_PATH"]
    default_xsl_path = ctx["DEFAULT_XSL_PATH"]

    with tab:
        col1, col2 = st.columns([2, 3])

        with col1:
            generate_button = st.button(
                "Generate XML",
                key="generate_xml",
                use_container_width=True,
            )

        with col2:
            if not generate_button:
                st.write("Click the button to generate XML from your entered data.")

        if not generate_button:
            return

        ns_drmd = "https://example.org/drmd"
        ns_dcc = "https://ptb.de/dcc"
        ns_si = "https://ptb.de/si"
        ds_ns = ctx["DS_NS"]
        ET.register_namespace("drmd", ns_drmd)
        ET.register_namespace("dcc", ns_dcc)
        ET.register_namespace("si", ns_si)
        ET.register_namespace("ds", ds_ns)

        root = ET.Element(f"{{{ns_drmd}}}digitalReferenceMaterialDocument", attrib={"schemaVersion": "0.3.0"})
        admin_data = ET.SubElement(root, f"{{{ns_drmd}}}administrativeData")
        core_data = ET.SubElement(admin_data, f"{{{ns_drmd}}}coreData")
        ET.SubElement(core_data, f"{{{ns_drmd}}}titleOfTheDocument").text = st.session_state.title_option
        ET.SubElement(core_data, f"{{{ns_drmd}}}uniqueIdentifier").text = st.session_state.persistent_id_value
        if st.session_state.documentIdentifiers:
            export_identifier_list(core_data, "documentIdentifiers", st.session_state.documentIdentifiers, ns_drmd)

        validity_elem = ET.SubElement(core_data, f"{{{ns_drmd}}}validity")
        if st.session_state.validity_type == "Time After Dispatch":
            tad = ET.SubElement(validity_elem, f"{{{ns_drmd}}}timeAfterDispatch")
            ET.SubElement(tad, f"{{{ns_drmd}}}dispatchDate").text = str(st.session_state.date_of_issue)
            ET.SubElement(tad, f"{{{ns_drmd}}}period").text = st.session_state.raw_validity_period
        elif st.session_state.validity_type == "Specific Time":
            ET.SubElement(validity_elem, f"{{{ns_drmd}}}specificTime").text = str(st.session_state.specific_time)
        else:
            ET.SubElement(validity_elem, f"{{{ns_drmd}}}untilRevoked").text = "true"

        materials_elem = ET.SubElement(root, f"{{{ns_drmd}}}materials")
        if not st.session_state.materials:
            dummy = ET.SubElement(materials_elem, f"{{{ns_drmd}}}material")
            dummy_name = ET.SubElement(dummy, f"{{{ns_drmd}}}name")
            ET.SubElement(dummy_name, f"{{{ns_dcc}}}content", attrib={"lang": "en"}).text = "Dummy Material"
        else:
            for material in st.session_state.materials:
                mat_elem = ET.SubElement(materials_elem, f"{{{ns_drmd}}}material")
                name_elem = ET.SubElement(mat_elem, f"{{{ns_drmd}}}name")
                ET.SubElement(name_elem, f"{{{ns_dcc}}}content", attrib={"lang": "en"}).text = material.get("name", "")
                if (material.get("description", "") or "").strip():
                    desc_elem = ET.SubElement(mat_elem, f"{{{ns_drmd}}}description")
                    ET.SubElement(desc_elem, f"{{{ns_dcc}}}content", attrib={"lang": "en"}).text = material.get("description", "")
                min_sample_elem = ET.SubElement(mat_elem, f"{{{ns_drmd}}}minimumSampleSize")
                iq_elem = ET.SubElement(min_sample_elem, f"{{{ns_dcc}}}itemQuantity")
                real_list = ET.SubElement(iq_elem, f"{{{ns_si}}}realListXMLList")
                val_elem = ET.Element(f"{{{ns_si}}}valueXMLList")
                val_elem.text = (material.get("minimumSampleSize", "").strip() or "0")
                unit_elem = ET.Element(f"{{{ns_si}}}unitXMLList")
                unit_elem.text = ""
                real_list.extend([val_elem, unit_elem])
                if (material.get("itemQuantities", "") or "").strip():
                    item_quant_elem = ET.SubElement(mat_elem, f"{{{ns_drmd}}}itemQuantities")
                    dummy_item = ET.SubElement(item_quant_elem, f"{{{ns_dcc}}}itemQuantity")
                    dummy_rl = ET.SubElement(dummy_item, f"{{{ns_si}}}realListXMLList")
                    ET.SubElement(dummy_rl, f"{{{ns_si}}}valueXMLList").text = material.get("itemQuantities", "")
                    ET.SubElement(dummy_rl, f"{{{ns_si}}}unitXMLList").text = ""
                if material.get("materialIdentifiers"):
                    export_identifier_list(mat_elem, "materialIdentifiers", material["materialIdentifiers"], ns_drmd)

        if not st.session_state.producers:
            prod_elem = ET.SubElement(admin_data, f"{{{ns_drmd}}}referenceMaterialProducer")
            prod_name_elem = ET.SubElement(prod_elem, f"{{{ns_drmd}}}name")
            ET.SubElement(prod_name_elem, f"{{{ns_dcc}}}content", attrib={"lang": "en"}).text = "Dummy Producer"
        else:
            for prod in st.session_state.producers:
                prod_elem = ET.SubElement(admin_data, f"{{{ns_drmd}}}referenceMaterialProducer")
                prod_name_elem = ET.SubElement(prod_elem, f"{{{ns_drmd}}}name")
                ET.SubElement(prod_name_elem, f"{{{ns_dcc}}}content", attrib={"lang": "en"}).text = prod.get("producerName", "")
                contact_elem = ET.SubElement(prod_elem, f"{{{ns_drmd}}}contact")
                contact_name_elem = ET.SubElement(contact_elem, f"{{{ns_dcc}}}name")
                ET.SubElement(contact_name_elem, f"{{{ns_dcc}}}content", attrib={"lang": "en"}).text = prod.get(
                    "contactName", prod.get("producerName", "Contact Name")
                )
                if (prod.get("producerEmail", "") or "").strip():
                    ET.SubElement(contact_elem, f"{{{ns_dcc}}}eMail").text = prod.get("producerEmail", "")
                if (prod.get("producerPhone", "") or "").strip():
                    ET.SubElement(contact_elem, f"{{{ns_dcc}}}phone").text = prod.get("producerPhone", "")
                if (prod.get("producerFax", "") or "").strip():
                    ET.SubElement(contact_elem, f"{{{ns_dcc}}}fax").text = prod.get("producerFax", "")
                if any(
                    (prod.get("producerStreet", ""), prod.get("producerStreetNo", ""), prod.get("producerCity", ""))
                ):
                    loc_elem = ET.SubElement(contact_elem, f"{{{ns_dcc}}}location")
                    if (prod.get("producerStreet", "") or "").strip():
                        ET.SubElement(loc_elem, f"{{{ns_dcc}}}street").text = prod.get("producerStreet", "")
                    if (prod.get("producerStreetNo", "") or "").strip():
                        ET.SubElement(loc_elem, f"{{{ns_dcc}}}streetNo").text = prod.get("producerStreetNo", "")
                    if (prod.get("producerPostCode", "") or "").strip():
                        ET.SubElement(loc_elem, f"{{{ns_dcc}}}postCode").text = prod.get("producerPostCode", "")
                    if (prod.get("producerCity", "") or "").strip():
                        ET.SubElement(loc_elem, f"{{{ns_dcc}}}city").text = prod.get("producerCity", "")
                    if (prod.get("producerCountryCode", "") or "").strip():
                        ET.SubElement(loc_elem, f"{{{ns_dcc}}}countryCode").text = prod.get("producerCountryCode", "")
                if prod.get("organizationIdentifiers"):
                    export_identifier_list(prod_elem, "organizationIdentifiers", prod["organizationIdentifiers"], ns_drmd)

        resp_elem = ET.SubElement(admin_data, f"{{{ns_drmd}}}respPersons")
        for rp in st.session_state.responsible_persons:
            rp_elem = ET.SubElement(resp_elem, f"{{{ns_dcc}}}respPerson")
            person_elem = ET.SubElement(rp_elem, f"{{{ns_dcc}}}person")
            name_elem = ET.SubElement(person_elem, f"{{{ns_dcc}}}name")
            ET.SubElement(name_elem, f"{{{ns_dcc}}}content", attrib={"lang": "en"}).text = rp.get("personName", "")
            if (rp.get("description", "") or "").strip():
                desc_elem = ET.SubElement(rp_elem, f"{{{ns_dcc}}}description")
                ET.SubElement(desc_elem, f"{{{ns_dcc}}}content", attrib={"lang": "en"}).text = rp.get("description", "")
            if (rp.get("role", "") or "").strip():
                ET.SubElement(rp_elem, f"{{{ns_dcc}}}role").text = rp.get("role", "")
            if rp.get("mainSigner"):
                ET.SubElement(rp_elem, f"{{{ns_dcc}}}mainSigner").text = "true"
            if rp.get("cryptElectronicSeal"):
                ET.SubElement(rp_elem, f"{{{ns_dcc}}}cryptElectronicSeal").text = "true"
            if rp.get("cryptElectronicSignature"):
                ET.SubElement(rp_elem, f"{{{ns_dcc}}}cryptElectronicSignature").text = "true"
            if rp.get("cryptElectronicTimeStamp"):
                ET.SubElement(rp_elem, f"{{{ns_dcc}}}cryptElectronicTimeStamp").text = "true"

        statements_elem = export_statements(ns_drmd, ns_dcc)
        mp_list_elem = export_material_properties(ns_drmd, ns_dcc, ns_si)
        root.append(mp_list_elem)
        root.append(statements_elem)

        comment_elem = export_comment(ns_drmd)
        if comment_elem is not None:
            root.append(comment_elem)

        doc_elem = export_document(ns_drmd, ns_dcc)
        if doc_elem is not None:
            root.append(doc_elem)

        if st.session_state.get("digital_signature_cert"):
            ds_elem = ET.SubElement(root, f"{{{ds_ns}}}Signature")
            ds_elem.text = st.session_state.digital_signature_cert.name

        xml_str = ET.tostring(root, encoding="utf-8")
        try:
            from xml.dom import minidom

            reparsed = minidom.parseString(xml_str)
            pretty_xml = reparsed.toprettyxml(indent="  ")
        except Exception as exc:  # pragma: no cover - Streamlit surface
            st.error(f"Error during pretty-printing XML: {exc}")
            pretty_xml = xml_str.decode("utf-8")

        is_valid = False
        validation_message = ""
        if xmlschema is None:
            validation_message = "xmlschema library is not installed."
        else:
            try:
                schema = xmlschema.XMLSchema(default_xsd_path)
                is_valid = schema.is_valid(pretty_xml)
                if not is_valid:
                    errors = schema.validate(pretty_xml, use_defaults=False)
                    validation_message = str(errors)
            except Exception as exc:  # pragma: no cover - Streamlit surface
                validation_message = f"Schema validation failed: {exc}"

        html_output = ""
        if etree is not None:
            try:
                xslt_doc = etree.parse(default_xsl_path)
                transform = etree.XSLT(xslt_doc)
                xml_doc = etree.fromstring(pretty_xml.encode("utf-8"))
                result_tree = transform(xml_doc)
                html_output = etree.tostring(result_tree, pretty_print=True, encoding="utf-8").decode("utf-8")
            except Exception as exc:  # pragma: no cover - Streamlit surface
                st.error(f"XSL Transformation Error: {exc}")
        else:
            st.error("lxml is required for XSL transformation.")

        col1, col2, col3 = st.columns([1, 1, 2])
        with col1:
            st.download_button(
                "Download HTML",
                data=html_output,
                file_name="certificate.html",
                mime="text/html",
                use_container_width=True,
            )
        with col2:
            st.download_button(
                "Download XML",
                data=pretty_xml,
                file_name="material_properties.xml",
                mime="application/xml",
                use_container_width=True,
            )
        with col3:
            if is_valid:
                st.success("XML is valid against the schema!")
            else:
                st.error("XML is NOT valid against the schema!")

        with st.expander("HTML Preview", expanded=True):
            st.components.v1.html(html_output, height=600, scrolling=True)

        with st.expander("XML Content", expanded=False):
            st.text_area("Generated XML", pretty_xml, height=400)
            if not is_valid and validation_message:
                st.error("Validation Errors:")
                st.code(validation_message)
