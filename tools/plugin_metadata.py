"""Offline validation of generated OpenAI listing metadata.

Checks required fields and conservative directory-submission text limits even
for private candidate uploads. This is not an official hosted validator.
Reference: https://developers.openai.com/plugins/deploy/submission-errors
"""
import unicodedata
from urllib.parse import urlsplit

CATEGORIES = frozenset({
    "Productivity", "Creativity", "Developer Tools", "Business & Operations",
    "Data & Analytics", "Communication", "Education & Research", "Security",
    "Finance", "Healthcare", "Travel", "Entertainment", "Other",
})


def _required_text(value, field, limit, multiline=False):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(field + " is required and must be non-empty text")
    if len(value) > limit:
        raise ValueError(field + " exceeds %s characters" % limit)
    for char in value:
        if multiline and char == "\n":
            continue
        if unicodedata.category(char) in ("Cc", "Cf", "Cs", "Zl", "Zp"):
            raise ValueError(field + " contains unsupported characters")
    return value


def validate_openai_interface(interface):
    """Fail closed on missing/invalid listing fields for these skills-only packages."""
    if not isinstance(interface, dict):
        raise ValueError("interface is required and must be an object")
    for field, limit in (("displayName", 30), ("shortDescription", 30),
                         ("longDescription", 4000), ("developerName", 80),
                         ("category", 80)):
        _required_text(interface.get(field), "interface." + field, limit,
                       multiline=field == "longDescription")
    if interface["category"] not in CATEGORIES:
        raise ValueError("interface.category is not a supported category")
    capabilities = interface.get("capabilities")
    if not isinstance(capabilities, list) or len(capabilities) > 20:
        raise ValueError("interface.capabilities must be a list of at most 20 strings")
    for capability in capabilities:
        _required_text(capability, "interface.capabilities entry", 120)
    for field in ("websiteURL", "supportURL", "privacyPolicyURL", "termsOfServiceURL"):
        if field not in interface:
            continue
        value = _required_text(interface[field], "interface." + field, 1024)
        if any(c.isspace() for c in value):
            raise ValueError("interface." + field + " must not contain whitespace")
        try:
            url = urlsplit(value)
            valid = url.scheme == "https" and url.hostname and not (
                url.username is not None or url.password is not None)
        except ValueError:
            valid = False
        if not valid:
            raise ValueError("interface." + field + " must be an HTTPS URL without credentials")
