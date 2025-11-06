# app.py (partial) – Admin rev 3 (XML‑load + tweaks) up to Properties tab
# -----------------------------------------------------------------------------
# Imports (include every lib used elsewhere so later tabs keep working)
import base64
import copy
import functools
import hashlib
import io
import math
import re
import traceback
import uuid
from datetime import date, datetime, timedelta
from xml.dom import minidom
import xml.etree.ElementTree as ET
import pint

import pandas as pd
import streamlit as st
from pathlib import Path as _Path
from rdflib import Graph, Namespace
from typing import Any, Dict
import os as _os

from webapp.tabs import TAB_LABELS, TAB_RENDERERS, comments_documents

try:
    from signxml import XMLSigner, XMLVerifier, methods
except ImportError:  # pragma: no cover
    XMLSigner = XMLVerifier = None  # type: ignore
    methods = None  # type: ignore

try:
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec, rsa
    from cryptography.hazmat.primitives.serialization import BestAvailableEncryption, NoEncryption
    from cryptography.x509.oid import NameOID
except ImportError:  # pragma: no cover
    x509 = hashes = serialization = ec = rsa = BestAvailableEncryption = NoEncryption = NameOID = None  # type: ignore

try:
    import xmlschema  # type: ignore
except ImportError:  # pragma: no cover
    xmlschema = None  # sentinel

# pretty‑print / XSLT (used in Export tab later)
try:
    from lxml import etree
except ImportError:
    etree = None
    st.error("lxml is required. Please install it via pip install lxml.")

# -----------------------------------------------------------------------------
# Page config & global CSS tweaks (consistent typography)
st.set_page_config(layout="wide")

READ_ONLY_WIDGETS = (
    "text_input",
    "text_area",
    "number_input",
    "selectbox",
    "multiselect",
    "radio",
    "slider",
    "date_input",
    "time_input",
    "checkbox",
)
_WRAPPED_WIDGETS = set()


def is_read_only_mode() -> bool:
    return st.session_state.get("app_mode", "editor") == "read-only"


def _allow_widget_in_read_only(kwargs: Dict[str, Any]) -> bool:
    return bool(kwargs.pop("_allow_in_read_only", False))


def _wrap_widget_for_read_only(name: str) -> None:
    if name in _WRAPPED_WIDGETS:
        return
    if not hasattr(st, name):
        return
    original = getattr(st, name)

    @functools.wraps(original)
    def wrapper(*args, **kwargs):
        allow_override = _allow_widget_in_read_only(kwargs)
        if is_read_only_mode() and not allow_override:
            kwargs.setdefault("disabled", True)
        return original(*args, **kwargs)

    setattr(st, name, wrapper)  # type: ignore[attr-defined]
    _WRAPPED_WIDGETS.add(name)


for _widget in READ_ONLY_WIDGETS:
    _wrap_widget_for_read_only(_widget)







# -----------------------------------------------------------------------------
# Helpers & constants
DEFAULT_XSD_PATH = _os.environ.get("DRMD_XSD_PATH", "./drmd.xsd")
DEFAULT_XSL_PATH = _os.environ.get("DRMD_XSL_PATH", "./drmd.xsl")
DS_NS = "http://www.w3.org/2000/09/xmldsig#"
ALLOWED_TITLES = ["ReferenceMaterialCertificate", "ProductInformationSheet"]  # default first
INIT_ID = {"scheme": "", "value": "", "link": ""}
DEFAULT_PRODUCER = {
    "producerName": "",
    "producerStreet": "",
    "producerStreetNo": "",
    "producerPostCode": "",
    "producerCity": "",
    "producerCountryCode": "",
    "producerPhone": "",
    "producerFax": "",
    "producerEmail": "",
    "organizationIdentifiers": [INIT_ID.copy()]
}
DEFAULT_PERSON = {
    "personName": "",
    "description": "",
    "role": "",
    "mainSigner": False,
    "cryptElectronicSeal": False,
    "cryptElectronicSignature": False,
    "cryptElectronicTimeStamp": False,
}
OFFICIAL_STMPL = {
    k: {"name": "", "content": ""} for k in [
        "intendedUse", "commutability", "storageInformation",
        "instructionsForHandlingAndUse", "metrologicalTraceability",
        "healthAndSafetyInformation", "subcontractors", "legalNotice",
        "referenceToCertificationReport",
    ]
}


def new_identifier() -> dict:
    return INIT_ID.copy()


def new_producer() -> dict:
    return copy.deepcopy(DEFAULT_PRODUCER)


def new_responsible_person() -> dict:
    return copy.deepcopy(DEFAULT_PERSON)


# -----------------------------------------------------------------------------
# Path helpers
def update_paths(new_xsd: str, new_xsl: str) -> None:
    global DEFAULT_XSD_PATH, DEFAULT_XSL_PATH
    DEFAULT_XSD_PATH = new_xsd
    DEFAULT_XSL_PATH = new_xsl
    if "TAB_CONTEXT" in globals():
        TAB_CONTEXT["DEFAULT_XSD_PATH"] = DEFAULT_XSD_PATH
        TAB_CONTEXT["DEFAULT_XSL_PATH"] = DEFAULT_XSL_PATH


# -----------------------------------------------------------------------------
# Misc helpers

@st.cache_resource
def get_default_ui_settings():
    return {
        "font_scale": 0.85,
    }


def render_ui_settings_panel():
    st.sidebar.markdown("---")
    st.sidebar.markdown("### UI Settings")

    font_scale = st.sidebar.slider(
        "🔠 Font Size (rem)", 0.6, 1.2, st.session_state.ui_font_scale, 0.05
    )
    if font_scale != st.session_state.ui_font_scale:
        st.session_state.ui_font_scale = font_scale
        st.rerun()

    if st.sidebar.button("Reset UI Settings"):
        st.session_state.ui_font_scale = get_default_ui_settings()["font_scale"]
        st.rerun()

if "ui_font_scale" not in st.session_state:
    st.session_state.ui_font_scale = get_default_ui_settings()["font_scale"]

fs = st.session_state["ui_font_scale"]
pad = round(fs * 0.6, 2)

st.markdown(
    f"""
    <style>
    html, body, [class*="css"] {{
        font-size: {fs}rem !important;
        line-height: {fs * 1.4:.2f}rem !important;
    }}

    /* Expander header */
    summary {{
        font-size: {fs}rem !important;
        font-weight: 600 !important;
    }}

    /* Labels for inputs, sliders, checkboxes, radios, etc. */
    label, div[data-baseweb="checkbox"] span, div[data-baseweb="radio"] span,
    .stSelectbox label, .stTextInput label, .stNumberInput label,
    .stTextArea label, .stSlider label, .stFileUploader label,
    .stMultiSelect label, .stRadio label {{
        font-size: {fs}rem !important;
    }}

    /* Input field text */
    input[type="text"], input[type="number"], textarea {{
        font-size: {fs}rem !important;
        padding: {pad/1.5}rem !important;
    }}

    /* Selected option in dropdowns */
    .stSelectbox div[data-testid="stSelectbox"] > div,
    .stSelectbox > div > div {{
        font-size: {fs}rem !important;
    }}

    /* Button text */
    .stButton button, .stDownloadButton button, .stFormSubmitButton button {{
        font-size: {fs}rem !important;
        padding: {pad/2}rem {pad}rem !important;
    }}

    /* Markdown text (e.g. inside st.markdown or st.write) */
    .stMarkdown p {{
        font-size: {fs}rem !important;
    }}

    /* Tooltips (info icons) */
    .stTooltip {{
        font-size: {fs * 0.9:.2f}rem !important;
    }}

    /* DataFrame table font */
    .stDataFrame div[role="table"], .stDataTable div[role="table"] {{
        font-size: {fs}rem !important;
    }}

    /* Sidebar widgets */
    section[data-testid="stSidebar"] * {{
        font-size: {fs}rem !important;
    }}

    .sticky-right {{
        position: sticky;
        top: 3.5rem; /* adjust if you have headers above */
        background: white;
        z-index: 999;
        padding-bottom: 1rem;
      }}

    </style>
    """,
    unsafe_allow_html=True,
)


def clean_text(txt: str) -> str:
    return re.sub(r"\s+", " ", txt or "").strip()

def xs_duration_hint() -> str:
    return "Enter a valid xs:duration – e.g. P1Y6M means 1 year 6 months"

# Data‑editor wrapper

def data_editor_df(df: pd.DataFrame, key: str, **kwargs) -> pd.DataFrame:
    if is_read_only_mode():
        kwargs.setdefault("disabled", True)
    try:
        updated = st.data_editor(df, key=key, **kwargs)
    except TypeError:
        updated = st.data_editor(df, key=key)
    if key in st.session_state and hasattr(st.session_state[key], "edited_rows"):
        for row_idx, changes in st.session_state[key].edited_rows.items():
            for col, new_val in changes.items():
                updated.at[int(row_idx), col] = new_val
    return updated

# Helpers to support both drmd:* and dcc:* variants in examples
def _find_one(elem, ns, *paths):
    for xp in paths:
        found = elem.find(xp, ns)
        if found is not None:
            return found
    return None

def _findall_first(elem, ns, *paths):
    for xp in paths:
        lst = elem.findall(xp, ns)
        if lst:
            return lst
    return []

# QUDT cache (Properties tab later)
@st.cache_data
def load_qudt():
    # Resolve QUDT TTL path robustly: env override, else alongside this file
    _env_path = _os.environ.get("QUDT_TTL_PATH")
    _default_path = _Path(__file__).with_name("qudt.ttl")
    _ttl_path = _env_path or str(_default_path)
    g = Graph(); g.parse(_ttl_path, format="turtle")
    Q = Namespace("http://qudt.org/schema/qudt/")
    res = {}
    for s in g.subjects(None, Q.QuantityKind):
        qn = s.split("/")[-1]
        res[qn] = [u.split("/")[-1] for u in g.objects(s, Q.applicableUnit)] or ["Custom"]
    return res
qudt_quantities = load_qudt()


def refresh_qudt() -> None:
    globals()["qudt_quantities"] = load_qudt()
    if "TAB_CONTEXT" in globals():
        TAB_CONTEXT["qudt_quantities"] = qudt_quantities

# Factories used later (Properties tab)

def create_empty_materialProperties():
    return {
        "uuid": str(uuid.uuid4()),
        "id": "",
        "name": "",
        "description": "",
        "procedures": "",
        "isCertified": False,
        "results": [],
    }

def create_empty_result():
    return {
        "result_name": "",
        "description": "",
        "quantities": pd.DataFrame(columns=[
            "#", "Name", "Label", "Identifier Scheme", "Identifier Value", "Identifier Link",
            "Value", "Quantity Kind", "Unit", "D-SI Unit",
            "Uncertainty", "Coverage Factor", "Coverage Probability", "Distribution"
        ]),
        "identifiers": [],
    }

# UnitRegistry instance
ureg = pint.UnitRegistry()


def convert_to_dsi(value_str: str, unit_str: str) -> str:
    """Converts a value and unit to its base SI representation."""
    # More robust check for empty/invalid inputs from the data editor
    if pd.isna(value_str) or pd.isna(unit_str) or not str(value_str).strip() or not str(unit_str).strip():
        return ""

    try:
        # Handle both comma and period as decimal separators
        cleaned_value = float(str(value_str).replace(',', '.'))

        quantity = ureg.Quantity(cleaned_value, unit_str)
        base_quantity = quantity.to_base_units()

        # --- FIX ---
        # Explicitly handle dimensionless quantities
        if base_quantity.dimensionless:
            return f"{base_quantity.magnitude:.6g} (dimensionless)"
        else:
            return f"{base_quantity.magnitude:.6g} {base_quantity.units:~}"

    except (ValueError, pint.errors.UndefinedUnitError, AttributeError):
        return "ERROR: Invalid value or unit"


def inject_highlighting_code():
    """Injects CSS and JavaScript to highlight the active expander."""
    highlight_js = """
    <script>
    // Function to add the highlight class
    function addHighlight(element) {
        const expander = element.closest('details');
        if (expander) {
            expander.classList.add('highlighted-expander');
        }
    }

    // Function to remove the highlight class
    function removeHighlight(element) {
        const expander = element.closest('details');
        if (expander) {
            expander.classList.remove('highlighted-expander');
        }
    }

    // Use event delegation to listen for focus events on the body
    document.body.addEventListener('focusin', function(e) {
        // e.target is the element that gained focus
        addHighlight(e.target);
    });

    document.body.addEventListener('focusout', function(e) {
        // e.target is the element that lost focus
        removeHighlight(e.target);
    });
    </script>
    """

    highlight_css = """
    <style>
        .highlighted-expander {
            border: 2px solid #4A90E2 !important;
            border-radius: 0.5rem; /* Match Streamlit's default radius */
            box-shadow: 0 0 10px rgba(74, 144, 226, 0.5);
            transition: all 0.3s ease-in-out;
        }
    </style>
    """

    st.markdown(highlight_css, unsafe_allow_html=True)
    st.markdown(highlight_js, unsafe_allow_html=True)

# -----------------------------------------------------------------------------
# XML → session‑state loader (comprehensive - loads all tabs and fields)

def load_xml_into_state(xml_bytes: bytes):
    try:
        tree = ET.parse(io.BytesIO(xml_bytes))
        root = tree.getroot()

        # Define namespaces
        ns = {
            "drmd": "https://example.org/drmd",
            "dcc": "https://ptb.de/dcc",
            "si": "https://ptb.de/si",
            "ds": "http://www.w3.org/2000/09/xmldsig#"
        }

        # Try to extract namespace from root tag if possible
        ns_match = re.match(r'\{(.*?)\}', root.tag)
        if ns_match:
            ns["drmd"] = ns_match.group(1)

        # Load title and unique identifier
        title_elem = root.find(".//drmd:titleOfTheDocument", ns)
        if title_elem is not None and title_elem.text:
            st.session_state.title_option = title_elem.text.strip() if title_elem.text.strip() in ALLOWED_TITLES else ALLOWED_TITLES[0]

        uid_elem = root.find(".//drmd:uniqueIdentifier", ns)
        if uid_elem is not None and uid_elem.text:
            st.session_state.persistent_id = uid_elem.text.strip()
            st.session_state.persistent_id_value = uid_elem.text.strip()

        # Load validity
        validity_elem = root.find(".//drmd:validity", ns)
        if validity_elem is not None:
            if validity_elem.find("drmd:untilRevoked", ns) is not None:
                st.session_state.validity_type = "Until Revoked"
            elif validity_elem.find("drmd:timeAfterDispatch", ns) is not None:
                st.session_state.validity_type = "Time After Dispatch"
                period_elem = validity_elem.find("drmd:timeAfterDispatch/drmd:period", ns)
                if period_elem is not None and period_elem.text:
                    st.session_state.raw_validity_period = period_elem.text.strip()
                dd_elem = validity_elem.find("drmd:timeAfterDispatch/drmd:dispatchDate", ns)
                if dd_elem is not None and dd_elem.text:
                    try:
                        st.session_state.date_of_issue = date.fromisoformat(dd_elem.text.strip())
                    except ValueError:
                        st.session_state.date_of_issue = date.today()
            elif validity_elem.find("drmd:specificTime", ns) is not None:
                st.session_state.validity_type = "Specific Time"
                spec_elem = validity_elem.find("drmd:specificTime", ns)
                if spec_elem is not None and spec_elem.text:
                    try:
                        st.session_state.specific_time = date.fromisoformat(spec_elem.text.strip())
                    except ValueError:
                        st.session_state.specific_time = date.today()

        # Load document identifiers (new style)
        dids = []
        for did in root.findall(".//drmd:documentIdentifiers/drmd:documentIdentifier", ns):
            scheme = did.find("drmd:scheme", ns)
            value = did.find("drmd:value", ns)
            link_elem = did.find("drmd:link", ns)
            dids.append({
                "scheme": scheme.text.strip() if scheme is not None and scheme.text else "",
                "value": value.text.strip() if value is not None and value.text else "",
                "link": link_elem.text.strip() if link_elem is not None and link_elem.text else ""
            })
        if not dids:
            legacy_ident = root.find(".//drmd:identifications/drmd:identification", ns)
            if legacy_ident is not None:
                issuer = legacy_ident.find("drmd:issuer", ns)
                val_elem = legacy_ident.find("drmd:value", ns)
                dids = [{
                    "scheme": issuer.text.strip() if issuer is not None and issuer.text else "",
                    "value": val_elem.text.strip() if val_elem is not None and val_elem.text else "",
                    "link": ""
                }]
            else:
                dids = [INIT_ID.copy()]
        st.session_state.documentIdentifiers = dids

        # Load Producers
        prods = []
        for prod_elem in root.findall(".//drmd:referenceMaterialProducer", ns):
            name_elem = prod_elem.find("drmd:name/dcc:content", ns)
            contact_elem = prod_elem.find("drmd:contact", ns)
            street = streetNo = postCode = city = country = phone = fax = email = ""
            if contact_elem is not None:
                # Get location information
                loc = contact_elem.find("dcc:location", ns)
                if loc is not None:
                    street = loc.find("dcc:street", ns).text.strip() if loc.find("dcc:street", ns) is not None and loc.find("dcc:street", ns).text else ""
                    streetNo = loc.find("dcc:streetNo", ns).text.strip() if loc.find("dcc:streetNo", ns) is not None and loc.find("dcc:streetNo", ns).text else ""
                    postCode = loc.find("dcc:postCode", ns).text.strip() if loc.find("dcc:postCode", ns) is not None and loc.find("dcc:postCode", ns).text else ""
                    city = loc.find("dcc:city", ns).text.strip() if loc.find("dcc:city", ns) is not None and loc.find("dcc:city", ns).text else ""
                    country = loc.find("dcc:countryCode", ns).text.strip() if loc.find("dcc:countryCode", ns) is not None and loc.find("dcc:countryCode", ns).text else ""
                phone = contact_elem.find("dcc:phone", ns).text.strip() if contact_elem.find("dcc:phone", ns) is not None and contact_elem.find("dcc:phone", ns).text else ""
                fax = contact_elem.find("dcc:fax", ns).text.strip() if contact_elem.find("dcc:fax", ns) is not None and contact_elem.find("dcc:fax", ns).text else ""
                email = contact_elem.find("dcc:eMail", ns).text.strip() if contact_elem.find("dcc:eMail", ns) is not None and contact_elem.find("dcc:eMail", ns).text else ""
            org_ids = []
            for oid in prod_elem.findall("drmd:organizationIdentifiers/drmd:organizationIdentifier", ns):
                sch = oid.find("drmd:scheme", ns)
                val = oid.find("drmd:value", ns)
                link = oid.find("drmd:link", ns)
                org_ids.append({
                    "scheme": sch.text.strip() if sch is not None and sch.text else "",
                    "value": val.text.strip() if val is not None and val.text else "",
                    "link": link.text.strip() if link is not None and link.text else ""
                })
            prods.append({
                "producerName": name_elem.text.strip() if name_elem is not None and name_elem.text else "",
                "producerStreet": street,
                "producerStreetNo": streetNo,
                "producerPostCode": postCode,
                "producerCity": city,
                "producerCountryCode": country,
                "producerPhone": phone,
                "producerFax": fax,
                "producerEmail": email,
                "organizationIdentifiers": org_ids or [INIT_ID.copy()]
            })
        if prods:
            st.session_state.producers = prods

        # Load Responsible Persons
        rps = []
        for rp_elem in root.findall(".//drmd:respPersons/dcc:respPerson", ns):
            person_elem = rp_elem.find("dcc:person/dcc:name/dcc:content", ns)
            name = person_elem.text.strip() if person_elem is not None and person_elem.text else ""
            desc_elems = rp_elem.findall("dcc:description/dcc:content", ns)
            description = " ".join([d.text.strip() for d in desc_elems if d is not None and d.text]) if desc_elems else ""
            role_elem = rp_elem.find("dcc:role", ns)
            role = role_elem.text.strip() if role_elem is not None and role_elem.text else ""
            mainSigner_elem = rp_elem.find("dcc:mainSigner", ns)
            mainSigner = (mainSigner_elem.text.strip().lower() == "true") if mainSigner_elem is not None and mainSigner_elem.text else False
            cryptElectronicSeal_elem = rp_elem.find("dcc:cryptElectronicSeal", ns)
            cryptElectronicSeal = (cryptElectronicSeal_elem.text.strip().lower() == "true") if cryptElectronicSeal_elem is not None and cryptElectronicSeal_elem.text else False
            cryptElectronicSignature_elem = rp_elem.find("dcc:cryptElectronicSignature", ns)
            cryptElectronicSignature = (cryptElectronicSignature_elem.text.strip().lower() == "true") if cryptElectronicSignature_elem is not None and cryptElectronicSignature_elem.text else False
            cryptElectronicTimeStamp_elem = rp_elem.find("dcc:cryptElectronicTimeStamp", ns)
            cryptElectronicTimeStamp = (cryptElectronicTimeStamp_elem.text.strip().lower() == "true") if cryptElectronicTimeStamp_elem is not None and cryptElectronicTimeStamp_elem.text else False
            rps.append({
                "personName": name,
                "description": description,
                "role": role,
                "mainSigner": mainSigner,
                "cryptElectronicSeal": cryptElectronicSeal,
                "cryptElectronicSignature": cryptElectronicSignature,
                "cryptElectronicTimeStamp": cryptElectronicTimeStamp
            })
        if rps:
            st.session_state.responsible_persons = rps

        # Load Materials
        mats = []
        for mat_elem in root.findall(".//drmd:materials/drmd:material", ns):
            name_elem = mat_elem.find("drmd:name/dcc:content", ns)
            desc_elem = mat_elem.find("drmd:description/dcc:content", ns)
            sample_elem = mat_elem.find("drmd:minimumSampleSize/dcc:itemQuantity/si:realListXMLList/si:valueXMLList", ns)

            # Build material dictionary with all required keys
            mat = {
                "uuid": str(uuid.uuid4()),
                "name": name_elem.text.strip() if name_elem is not None and name_elem.text else "",
                "description": " ".join(desc_elem.text.split()) if desc_elem is not None and desc_elem.text else "",
                "materialClass": "",
                "minimumSampleSize": sample_elem.text.strip() if sample_elem is not None and sample_elem.text else "",
                "itemQuantities": "",
                "isCertified": mat_elem.get("isCertified", "false").lower() == "true",
                "materialIdentifiers": []
            }

            # Load material identifiers
            for mid in mat_elem.findall("drmd:materialIdentifiers/drmd:materialIdentifier", ns):
                sch = mid.find("drmd:scheme", ns)
                val = mid.find("drmd:value", ns)
                link_elem = mid.find("drmd:link", ns)
                mat["materialIdentifiers"].append({
                    "scheme": sch.text.strip() if sch is not None and sch.text else "",
                    "value": val.text.strip() if val is not None and val.text else "",
                    "link": link_elem.text.strip() if link_elem is not None and link_elem.text else ""
                })

            if not mat["materialIdentifiers"]:
                mat["materialIdentifiers"].append(INIT_ID.copy())

            mats.append(mat)

        if mats:
            st.session_state.materials = mats
        else:
            st.session_state.materials = [{"uuid": str(uuid.uuid4()), "name": "", "description": "", "materialClass": "",
                                          "minimumSampleSize": "", "itemQuantities": "", "isCertified": False,
                                          "materialIdentifiers": [INIT_ID.copy()]}]

        # Load Statements
        official_keys = ["intendedUse", "commutability", "storageInformation",
                        "instructionsForHandlingAndUse", "metrologicalTraceability",
                        "healthAndSafetyInformation", "subcontractors",
                        "legalNotice", "referenceToCertificationReport"]
        official_statements = {key: {"name": "", "content": ""} for key in official_keys}
        custom_statements = []

        statements_elem = root.find(".//drmd:statements", ns)
        if statements_elem is not None:
            for child in statements_elem:
                # Get the local tag name
                tag = child.tag.split("}")[1] if "}" in child.tag else child.tag
                # Extract the optional name
                name_elem = child.find("dcc:name/dcc:content", ns)
                name_text = clean_text(name_elem.text) if name_elem is not None and name_elem.text else ""
                # Extract all direct dcc:content children (excluding the one inside dcc:name)
                contents = []
                for elem in child.findall("dcc:content", ns):
                    if elem.text:
                        contents.append(clean_text(elem.text))
                content_text = "\n".join(contents)

                if tag in official_keys:
                    official_statements[tag] = {"name": name_text, "content": content_text}
                elif tag == "statement":
                    custom_statements.append({"name": name_text, "content": content_text})

        st.session_state.official_statements = official_statements
        st.session_state.custom_statements = custom_statements

        # Load Material Properties
        mps = []
        mp_list_elem = root.find("drmd:materialPropertiesList", ns)
        if mp_list_elem is not None:
            for mp_elem in mp_list_elem.findall("drmd:materialProperties", ns):
                mp_dict = {}
                # isCertified attribute
                mp_dict["isCertified"] = True if mp_elem.attrib.get("isCertified", "false").lower() == "true" else False
                # Optional attribute id
                mp_dict["id"] = mp_elem.attrib.get("id", "").strip()
                # Name (required)
                name_elem = mp_elem.find("drmd:name/dcc:content", ns)
                mp_dict["name"] = clean_text(name_elem.text) if name_elem is not None and name_elem.text else ""
                # Description (optional)
                desc_elem = mp_elem.find("drmd:description/dcc:content", ns)
                mp_dict["description"] = clean_text(desc_elem.text) if desc_elem is not None and desc_elem.text else ""
                # Procedures (optional)
                proc_elem = mp_elem.find("drmd:procedures/dcc:content", ns)
                mp_dict["procedures"] = clean_text(proc_elem.text) if proc_elem is not None and proc_elem.text else ""

                # Results (required)
                results = []
                results_elem = _find_one(mp_elem, ns, "drmd:results")
                if results_elem is not None:
                    for res_elem in _findall_first(results_elem, ns, "drmd:result", "dcc:result"):
                        res_dict = {}
                        res_name_elem = _find_one(res_elem, ns, "drmd:name/dcc:content", "dcc:name/dcc:content")
                        res_dict["result_name"] = clean_text(res_name_elem.text) if res_name_elem is not None and res_name_elem.text else ""
                        res_desc_elem = _find_one(res_elem, ns, "drmd:description/dcc:content", "dcc:description/dcc:content")
                        res_dict["description"] = clean_text(res_desc_elem.text) if res_desc_elem is not None and res_desc_elem.text else ""
                        # Quantities
                        quantities = []
                        row_ids = []
                        data_elem = _find_one(res_elem, ns, "drmd:data", "dcc:data")
                        if data_elem is not None:
                            list_elem = _find_one(data_elem, ns, "drmd:list", "dcc:list")
                            if list_elem is not None:
                                for quant_elem in _findall_first(list_elem, ns, "drmd:quantity", "dcc:quantity"):
                                    quant = {}
                                    q_ids = []
                                    # Get quantity name
                                    qname_elem = _find_one(quant_elem, ns, "drmd:name/dcc:content", "dcc:name/dcc:content")
                                    quant["Name"] = clean_text(qname_elem.text) if qname_elem is not None and qname_elem.text else ""
                                    # We'll leave Label and Quantity Type as empty for now
                                    quant["Label"] = ""
                                    quant["Quantity Type"] = ""
                                    # Get real value
                                    real_elem = quant_elem.find("si:real", ns)
                                    if real_elem is not None:
                                        value_elem = real_elem.find("si:value", ns)
                                        quant["Value"] = float(value_elem.text.strip()) if value_elem is not None and value_elem.text and value_elem.text.strip().replace('.', '', 1).isdigit() else None
                                        unit_elem = real_elem.find("si:unit", ns)
                                        quant["Unit"] = unit_elem.text.strip() if unit_elem is not None and unit_elem.text else ""
                                        # Measurement uncertainty
                                        mu_elem = real_elem.find("si:measurementUncertaintyUnivariate/si:expandedMU", ns)
                                        if mu_elem is not None:
                                            val_mu = mu_elem.find("si:valueExpandedMU", ns)
                                            quant["Uncertainty"] = float(val_mu.text.strip()) if val_mu is not None and val_mu.text and val_mu.text.strip().replace('.', '', 1).isdigit() else None
                                            cf_elem = mu_elem.find("si:coverageFactor", ns)
                                            quant["Coverage Factor"] = float(cf_elem.text.strip()) if cf_elem is not None and cf_elem.text and cf_elem.text.strip().replace('.', '', 1).isdigit() else None
                                            cp_elem = mu_elem.find("si:coverageProbability", ns)
                                            quant["Coverage Probability"] = float(cp_elem.text.strip()) if cp_elem is not None and cp_elem.text and cp_elem.text.strip().replace('.', '', 1).isdigit() else None
                                            dist_elem = mu_elem.find("si:distribution", ns)
                                            quant["Distribution"] = dist_elem.text.strip() if dist_elem is not None and dist_elem.text else ""
                                    # property identifiers
                                    for pid in quant_elem.findall("drmd:propertyIdentifiers/drmd:propertyIdentifier", ns):
                                        s = pid.find("drmd:scheme", ns)
                                        v = pid.find("drmd:value", ns)
                                        l = pid.find("drmd:link", ns)
                                        q_ids.append({
                                            "scheme": s.text.strip() if s is not None and s.text else "",
                                            "value": v.text.strip() if v is not None and v.text else "",
                                            "link": l.text.strip() if l is not None and l.text else ""
                                        })
                                    # First identifier (if any) flattened into columns
                                    if q_ids:
                                        quant["Identifier Scheme"] = q_ids[0]["scheme"]
                                        quant["Identifier Value"] = q_ids[0]["value"]
                                        quant["Identifier Link"] = q_ids[0]["link"]
                                    else:
                                        quant["Identifier Scheme"] = ""
                                        quant["Identifier Value"] = ""
                                        quant["Identifier Link"] = ""
                                    quantities.append(quant)
                                    row_ids.append(q_ids or [])
                        # Convert list of quantities to a DataFrame (new column layout)
                        df_quant = pd.DataFrame(quantities, columns=[
                            "Name", "Label", "Identifier Scheme", "Identifier Value", "Identifier Link",
                            "Value", "Quantity Type", "Unit", "Uncertainty", "Coverage Factor", "Coverage Probability", "Distribution"
                        ])
                        res_dict["quantities"] = df_quant
                        res_dict["identifiers"] = row_ids
                        results.append(res_dict)
                mp_dict["results"] = results
                # Assign a new UUID for internal use
                mp_dict["uuid"] = str(uuid.uuid4())
                mps.append(mp_dict)
        if mps:
            st.session_state.materialProperties = mps

        # Extract all <comment> elements separately
        comments = []
        for comment_elem in root.findall(".//drmd:comment", ns):
            if comment_elem.text:
                comments.append(comment_elem.text.strip())
        st.session_state.comment = "\n".join(comments) if comments else ""

        # Extract all <document> elements with metadata
        embedded_files = []
        for doc_elem in root.findall(".//drmd:document", ns):
            file_name = doc_elem.find("dcc:fileName", ns).text if doc_elem.find("dcc:fileName", ns) is not None else "unknown"
            mime_type = doc_elem.find("dcc:mimeType", ns).text if doc_elem.find("dcc:mimeType", ns) is not None else "application/octet-stream"
            base64_data = doc_elem.find("dcc:dataBase64", ns).text if doc_elem.find("dcc:dataBase64", ns) is not None else ""

            # Convert base64 data to bytes for download
            file_bytes = base64.b64decode(base64_data) if base64_data else b""

            embedded_files.append({
                "name": file_name,
                "mimeType": mime_type,
                "data": file_bytes  # Store file as bytes
            })

        # Store extracted files
        if embedded_files:
            st.session_state.embedded_files = embedded_files

        has_signature = root.find(".//ds:Signature", ns) is not None
        st.session_state.loaded_has_signature = has_signature
        if has_signature:
            set_read_only_mode(True)
            st.session_state.signed_xml = xml_bytes
        else:
            st.session_state.signed_xml = None

        # Mark template as loaded only if parsing succeeded
        st.session_state.template_loaded = True
        # Removed sidebar status message

    except Exception:
        # Silently ignore parsing errors; user can run diagnostics in Settings tab
        return

# -----------------------------------------------------------------------------
# Robust session‑state initialisation (covers all tabs)
SESSION_DEFAULTS = {
    "documentIdentifiers": [INIT_ID.copy()],
    "materials": [{"uuid": str(uuid.uuid4()), "name": "", "description": "", "materialClass": "",
                    "minimumSampleSize": "", "itemQuantities": "", "isCertified": False,
                    "materialIdentifiers": [INIT_ID.copy()]}],
    "materialProperties": [
        {
            "uuid": str(uuid.uuid4()), "id": "",
            "name": "Certified Properties Set",
            "displayName": "Certified Values",
            "description": "", "procedures": "", "results": [],
        },
        {
            "uuid": str(uuid.uuid4()), "id": "",
            "name": "Informative Properties Set",
            "displayName": "Informative Values",
            "description": "", "procedures": "", "results": [],
        },
    ],
    "producers": [DEFAULT_PRODUCER.copy()],
    "responsible_persons": [DEFAULT_PERSON.copy()],
    "official_statements": OFFICIAL_STMPL.copy(),
    "custom_statements": [],
    "materials_df": pd.DataFrame(columns=["Material Name", "Description", "Minimum Sample Size", "Unit"]),
    "mp_tables": [],
    "selected_quantity": "", "selected_unit": "", "coverage_factor": 2.0,
    "coverage_probability": 0.95, "distribution": "normal",
    "title_option": None,  # default
    "persistent_id": "",
    "persistent_id_value": "",
    "validity_type": "Until Revoked", "raw_validity_period": "",
    "date_of_issue": date.today(), "specific_time": date.today(),
    "template_loaded": False,
    "app_mode": "editor",
    "read_only_toggle": False,
    "loaded_has_signature": False,
    "signing_credentials": {},
    "signature_method": None,
    "signature_secret": "",
    "signed_xml": None,
    "generated_xml": None,
    "signature_verification": None,
    "signature_error": None,
    "generated_private_key_pem": None,
    "generated_certificate_pem": None,
}
for k, v in SESSION_DEFAULTS.items():
    if k not in st.session_state:
        st.session_state[k] = v


def set_read_only_mode(enabled: bool) -> None:
    st.session_state.app_mode = "read-only" if enabled else "editor"
    st.session_state.read_only_toggle = enabled
    if not enabled:
        st.session_state.signed_xml = None
        st.session_state.signature_verification = None
        st.session_state.signature_error = None

# -----------------------------------------------------------------------------
# Sidebar utilities (minimal – with schema validation feedback)
st.sidebar.markdown("### Mode")
mode_checkbox = st.sidebar.checkbox(
    "🔒 Read-only mode",
    value=st.session_state.read_only_toggle,
    help="When enabled, form fields are locked. Signed XML loads default to this mode.",
)
if mode_checkbox != st.session_state.read_only_toggle:
    set_read_only_mode(mode_checkbox)

xml_template = st.sidebar.file_uploader("Load XML file", type=["xml"])
if xml_template:
    xml_bytes = xml_template.getvalue()
    if not st.session_state.template_loaded:
        load_xml_into_state(xml_bytes)
    # Schema validation feedback (debounced by content hash)
    try:
        import hashlib, lxml.etree as _etree
        cur_hash = hashlib.md5(xml_bytes).hexdigest()
        if cur_hash != st.session_state.get('_last_validated_xml_hash'):
            schema_doc = _etree.parse(DEFAULT_XSD_PATH)
            _etree.XMLSchema(schema_doc).assertValid(_etree.parse(io.BytesIO(xml_bytes)))
            st.sidebar.success('XML schema validation: OK')
            st.session_state._last_validated_xml_hash = cur_hash
        else:
            st.sidebar.info('XML already validated.')
    except Exception as _e:
        first_line = str(_e).splitlines()[0]
        st.sidebar.error(f'Schema validation failed: {first_line}')

if st.sidebar.button("Reset All"):
    st.session_state.clear(); st.rerun()

def add_if_valid(parent, tag, value, ns):
    """Adds a subelement with tag to parent if value is not None, empty, or NaN.
       Returns the new element or None.
    """
    if value is None:
        return None
    try:
        # If the value is a float and is NaN, skip it.
        if isinstance(value, float) and math.isnan(value):
            return None
    except Exception:
        pass
    if str(value).strip() == "":
        return None
    elem = ET.SubElement(parent, f"{{{ns}}}{tag}")
    elem.text = str(value).strip()
    return elem

def export_identifier_list(parent, tag, id_list, ns_drmd):
    """Export identifier list (e.g. propertyIdentifiers) respecting schema constraints.

    Rules:
    - Skip creation entirely if id_list is falsy or no entries have BOTH non-empty scheme & value.
    - Whitespace-only strings are treated as empty.
    - link is optional; only emitted if non-empty.
    - Returns created outer element or None.
    This prevents invalid empty containers like <drmd:propertyIdentifiers/> which violate
    the sequence requirement (must contain at least one child element).
    """
    singular = tag[:-1] if tag.endswith('s') else tag
    valid = []
    for ident in (id_list or []):
        if not isinstance(ident, dict):
            continue
        scheme = (ident.get("scheme") or "").strip()
        value = (ident.get("value") or "").strip()
        link = (ident.get("link") or "").strip()
        if scheme and value:
            valid.append({"scheme": scheme, "value": value, "link": link})
    if not valid:
        return None
    outer = ET.SubElement(parent, f"{{{ns_drmd}}}{tag}")
    for ident in valid:
        ident_elem = ET.SubElement(outer, f"{{{ns_drmd}}}{singular}")
        ET.SubElement(ident_elem, f"{{{ns_drmd}}}scheme").text = ident["scheme"]
        ET.SubElement(ident_elem, f"{{{ns_drmd}}}value").text = ident["value"]
        if ident["link"]:
            ET.SubElement(ident_elem, f"{{{ns_drmd}}}link").text = ident["link"]
    return outer

# def export_materialProperties(ns_drmd, ns_dcc, ns_si):
#     # Create the wrapping element for materialPropertiesList.
#     mp_list_elem = ET.Element(f"{{{ns_drmd}}}materialPropertiesList")
#     for mp in st.session_state.materialProperties:
#         mp_elem = ET.SubElement(mp_list_elem, f"{{{ns_drmd}}}materialProperties", attrib={
#             "isCertified": "true" if mp.get("isCertified", False) else "false"
#         })
#         if mp.get("id", "").strip():
#             mp_elem.set("id", mp.get("id").strip())
#         # Required: name
#         name_elem = ET.SubElement(mp_elem, f"{{{ns_drmd}}}name")
#         add_if_valid(name_elem, "content", mp.get("name", ""), ns_dcc)
#         # Optional: description
#         if mp.get("description", "").strip():
#             desc_elem = ET.SubElement(mp_elem, f"{{{ns_drmd}}}description")
#             add_if_valid(desc_elem, "content", mp.get("description", ""), ns_dcc)
#         # Optional: procedures
#         if mp.get("procedures", "").strip():
#             proc_elem = ET.SubElement(mp_elem, f"{{{ns_drmd}}}procedures")
#             add_if_valid(proc_elem, "content", mp.get("procedures", ""), ns_dcc)
#         # Required: results
#         results_elem = ET.SubElement(mp_elem, f"{{{ns_drmd}}}results")
#         for res in mp.get("results", []):
#             res_elem = ET.SubElement(results_elem, f"{{{ns_dcc}}}result")
#             res_name_elem = ET.SubElement(res_elem, f"{{{ns_dcc}}}name")
#             add_if_valid(res_name_elem, "content", res.get("result_name", ""), ns_dcc)
#             if res.get("description", "").strip():
#                 res_desc_elem = ET.SubElement(res_elem, f"{{{ns_dcc}}}description")
#                 add_if_valid(res_desc_elem, "content", res.get("description", ""), ns_dcc)
#             data_elem = ET.SubElement(res_elem, f"{{{ns_dcc}}}data")
#             list_elem = ET.SubElement(data_elem, f"{{{ns_dcc}}}list")
#             for _, row in res.get("quantities", pd.DataFrame()).iterrows():
#                 quantity_elem = ET.SubElement(list_elem, f"{{{ns_dcc}}}quantity", attrib={"refType": "basic_measuredValue"})
#                 qname_elem = ET.SubElement(quantity_elem, f"{{{ns_dcc}}}name")
#                 add_if_valid(qname_elem, "content", row.get("Name", ""), ns_dcc)
#                 real_elem = ET.SubElement(quantity_elem, f"{{{ns_si}}}real")
#                 add_if_valid(real_elem, "value", row.get("Value", ""), ns_si)
#                 add_if_valid(real_elem, "unit", row.get("Unit", ""), ns_si)
#                 mu_elem = ET.SubElement(real_elem, f"{{{ns_si}}}measurementUncertaintyUnivariate")
#                 # Only write expandedMU if at least one subvalue is valid.
#                 expandedMU_vals = {}
#                 for subtag, col in [("valueExpandedMU", "Uncertainty"),
#                                     ("coverageFactor", "Coverage Factor"),
#                                     ("coverageProbability", "Coverage Probability"),
#                                     ("distribution", "Distribution")]:
#                     val = row.get(col, "")
#                     if val is None or (isinstance(val, float) and math.isnan(val)) or str(val).strip() == "":
#                         continue
#                     expandedMU_vals[subtag] = val
#                 if expandedMU_vals:
#                     expMU_elem = ET.SubElement(mu_elem, f"{{{ns_si}}}expandedMU")
#                     for tag, value in expandedMU_vals.items():
#                         add_if_valid(expMU_elem, tag, value, ns_si)
#     return mp_list_elem

import math

def export_materialProperties(ns_drmd, ns_dcc, ns_si):
    # Create the wrapping element for materialPropertiesList.
    mp_list_elem = ET.Element(f"{{{ns_drmd}}}materialPropertiesList")
    for mp in st.session_state.materialProperties:
        # Determine the certified status based on the set's name
        is_certified_flag = "true" if mp.get("name") == "Certified Properties Set" else "false"
        mp_elem = ET.SubElement(mp_list_elem, f"{{{ns_drmd}}}materialProperties", attrib={
            "isCertified": is_certified_flag
        })
        if mp.get("id", "").strip():
            mp_elem.set("id", mp.get("id").strip())
        # Required: name
        name_elem = ET.SubElement(mp_elem, f"{{{ns_drmd}}}name")
        ET.SubElement(name_elem, f"{{{ns_dcc}}}content", attrib={"lang": "en"}).text = mp.get("name", "")
        # Optional: description
        if mp.get("description", "").strip():
            desc_elem = ET.SubElement(mp_elem, f"{{{ns_drmd}}}description")
            ET.SubElement(desc_elem, f"{{{ns_dcc}}}content", attrib={"lang": "en"}).text = mp.get("description", "")
        # Optional: procedures
        if mp.get("procedures", "").strip():
            proc_elem = ET.SubElement(mp_elem, f"{{{ns_drmd}}}procedures")
            ET.SubElement(proc_elem, f"{{{ns_dcc}}}content", attrib={"lang": "en"}).text = mp.get("procedures", "")
        # Required: results
        results_elem = ET.SubElement(mp_elem, f"{{{ns_drmd}}}results")
        for res in mp.get("results", []):
            # drmd:result container
            res_elem = ET.SubElement(results_elem, f"{{{ns_drmd}}}result")
            # drmd:name (type dcc:textType)
            res_name_elem = ET.SubElement(res_elem, f"{{{ns_drmd}}}name")
            ET.SubElement(res_name_elem, f"{{{ns_dcc}}}content", attrib={"lang": "en"}).text = res.get("result_name", "")
            # drmd:description (type dcc:richContentType)
            if res.get("description", "").strip():
                res_desc_elem = ET.SubElement(res_elem, f"{{{ns_drmd}}}description")
                ET.SubElement(res_desc_elem, f"{{{ns_dcc}}}content", attrib={"lang": "en"}).text = res.get("description", "")
            # drmd:data with drmd:list
            data_elem = ET.SubElement(res_elem, f"{{{ns_drmd}}}data")
            list_elem = ET.SubElement(data_elem, f"{{{ns_drmd}}}list")
            for q_idx, row in res.get("quantities", pd.DataFrame()).iterrows():
                # drmd:quantity (type drmd:quantityType extends dcc:primitiveQuantityType)
                quantity_elem = ET.SubElement(list_elem, f"{{{ns_drmd}}}quantity")
                # dcc:name inside the quantity (per dcc text type)
                qname_elem = ET.SubElement(quantity_elem, f"{{{ns_dcc}}}name")
                ET.SubElement(qname_elem, f"{{{ns_dcc}}}content", attrib={"lang": "en"}).text = str(row.get("Name", ""))

                # Numerical value with SI block
                # Default to original values as a fallback
                si_value = str(row.get("Value", ""))
                si_unit = str(row.get("Unit", ""))

                # Get the converted D-SI string from the dataframe
                dsi_string = row.get("D-SI Unit", "")

                # If the D-SI string is valid, parse it for the value and unit
                if dsi_string and "ERROR" not in dsi_string:
                    parts = dsi_string.split(" ", 1)
                    if len(parts) == 2:
                        si_value = parts[0]
                        si_unit = parts[1]

                # Numerical value with SI block, using the D-SI values
                real_elem = ET.SubElement(quantity_elem, f"{{{ns_si}}}real")
                ET.SubElement(real_elem, f"{{{ns_si}}}value").text = si_value
                ET.SubElement(real_elem, f"{{{ns_si}}}unit").text = si_unit

                # Check uncertainty values.
                expandedMU_vals = {}
                for subtag, col in [("valueExpandedMU", "Uncertainty"),
                                    ("coverageFactor", "Coverage Factor"),
                                    ("coverageProbability", "Coverage Probability"),
                                    ("distribution", "Distribution")]:
                    val = row.get(col, "")
                    if val is None or (isinstance(val, float) and math.isnan(val)) or str(val).strip() == "":
                        continue
                    expandedMU_vals[subtag] = val
                # Only create the measurementUncertaintyUnivariate element if there is valid data.
                if expandedMU_vals:
                    mu_elem = ET.SubElement(real_elem, f"{{{ns_si}}}measurementUncertaintyUnivariate")
                    expMU_elem = ET.SubElement(mu_elem, f"{{{ns_si}}}expandedMU")
                    for tag, value in expandedMU_vals.items():
                        ET.SubElement(expMU_elem, f"{{{ns_si}}}{tag}").text = str(value)
                if res.get("identifiers") and q_idx < len(res["identifiers"]):
                    export_identifier_list(quantity_elem, "propertyIdentifiers", res["identifiers"][q_idx], ns_drmd)
    return mp_list_elem



def export_statements(ns_drmd, ns_dcc):
    # Create the <drmd:statements> element.
    statements_elem = ET.Element(f"{{{ns_drmd}}}statements")

    def add_statement(element_name, label, text):
        """Adds a statement element if text is not empty.
           element_name should be one of the official ones, e.g. 'intendedUse'.
        """
        if text.strip():
            stmt = ET.SubElement(statements_elem, f"{{{ns_drmd}}}{element_name}")
            # Only add a dcc:name if a label is provided.
            if label.strip():
                name_elem = ET.SubElement(stmt, f"{{{ns_dcc}}}name")
                ET.SubElement(name_elem, f"{{{ns_dcc}}}content", attrib={"lang": "en"}).text = label.strip()
            # Add one or more content elements (one per nonempty line).
            for line in text.strip().splitlines():
                if line.strip():
                    ET.SubElement(stmt, f"{{{ns_dcc}}}content", attrib={"lang": "en"}).text = line.strip()

    official = st.session_state.official_statements
    add_statement("intendedUse", "Intended Use", official.get("intendedUse", {}).get("content", ""))
    add_statement("commutability", "Commutability", official.get("commutability", {}).get("content", ""))
    add_statement("storageInformation", "Storage Information", official.get("storageInformation", {}).get("content", ""))
    add_statement("instructionsForHandlingAndUse", "Handling Instructions", official.get("instructionsForHandlingAndUse", {}).get("content", ""))
    add_statement("metrologicalTraceability", "Metrological Traceability", official.get("metrologicalTraceability", {}).get("content", ""))
    add_statement("healthAndSafetyInformation", "Health and Safety Information", official.get("healthAndSafetyInformation", {}).get("content", ""))
    add_statement("subcontractors", "Subcontractors", official.get("subcontractors", {}).get("content", ""))
    add_statement("legalNotice", "Legal Notice", official.get("legalNotice", {}).get("content", ""))
    add_statement("referenceToCertificationReport", "Reference to Certification Report", official.get("referenceToCertificationReport", {}).get("content", ""))

    # For custom statements, always export using the element name "statement".
    for cs in st.session_state.custom_statements:
        if cs.get("content", "").strip():
            cs_elem = ET.SubElement(statements_elem, f"{{{ns_drmd}}}statement")
            if cs.get("name", "").strip():
                name_elem = ET.SubElement(cs_elem, f"{{{ns_dcc}}}name")
                ET.SubElement(name_elem, f"{{{ns_dcc}}}content", attrib={"lang": "en"}).text = cs.get("name", "").strip()
            for line in cs.get("content", "").strip().splitlines():
                if line.strip():
                    ET.SubElement(cs_elem, f"{{{ns_dcc}}}content", attrib={"lang": "en"}).text = line.strip()

    return statements_elem

TAB_CONTEXT = {
    "ALLOWED_TITLES": ALLOWED_TITLES,
    "new_identifier": new_identifier,
    "new_responsible_person": new_responsible_person,
    "new_producer": new_producer,
    "is_read_only_mode": is_read_only_mode,
    "convert_to_dsi": convert_to_dsi,
    "create_empty_result": create_empty_result,
    "export_identifier_list": export_identifier_list,
    "export_material_properties": export_materialProperties,
    "export_statements": export_statements,
    "export_comment": comments_documents.export_comment,
    "export_document": comments_documents.export_document,
    "xmlschema": xmlschema,
    "etree": etree,
    "DEFAULT_XSD_PATH": DEFAULT_XSD_PATH,
    "DEFAULT_XSL_PATH": DEFAULT_XSL_PATH,
    "DS_NS": DS_NS,
    "load_qudt": load_qudt,
    "qudt_quantities": qudt_quantities,
    "update_paths": update_paths,
    "refresh_qudt": refresh_qudt,
}

render_ui_settings_panel()

tabs = st.tabs(TAB_LABELS)

for tab, renderer in zip(tabs, TAB_RENDERERS):
    renderer(tab, TAB_CONTEXT)
