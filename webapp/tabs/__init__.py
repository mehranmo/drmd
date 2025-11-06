"""Tab renderers for the DRMD Streamlit app."""

from . import admin
from . import materials
from . import properties
from . import statements
from . import comments_documents
from . import digital_signature
from . import validate_export
from . import help_tab
from . import settings

TAB_RENDERERS = [
    admin.render,
    materials.render,
    properties.render,
    statements.render,
    comments_documents.render,
    digital_signature.render,
    validate_export.render,
    help_tab.render,
    settings.render,
]

TAB_LABELS = [
    "Administrative Data",
    "Materials",
    "Properties",
    "Statements",
    "Comments & Documents",
    "Digital Signature",
    "Validate & Export",
    "Help",
    "Settings",
]
