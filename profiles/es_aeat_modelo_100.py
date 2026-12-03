"""Rules for Spanish AEAT Modelo 100 income-tax declarations."""

import re

from .base import DocumentProfile


_CIVIL_STATUS_RE = re.compile(
    r"estado\s+civil.{0,180}\(\s*([1-4])\s*\)",
    re.IGNORECASE | re.DOTALL,
)
_PROPERTY_SITUATION_RE = re.compile(
    r"situaci[oó]n\s*\.?.{0,80}?\b([1-4])\s+0065\b",
    re.IGNORECASE | re.DOTALL,
)

# Sex is printed as a label next to its box: 0005 (first declarant), 0059 (spouse).
_SEX_LABELS = {"H": "hombre", "M": "mujer"}
_SEX_BOX_BY_PERSON = {"declarante": "0005", "conyuge": "0059"}

# Autonomous community of residence is printed as its name next to box 0070.
# Only codes confirmed against real production PDFs are listed; any other code
# stays Unverifiable until a sample confirms its label.
_AUTONOMOUS_COMMUNITY_LABELS = {
    "01": ("andalucía", "andalucia"),
    "02": ("aragón", "aragon"),
    "12": ("madrid",),
    "17": ("comunitat valenciana", "comunidad valenciana"),
}
_AUTONOMOUS_COMMUNITY_RE = re.compile(r"^\s*([^\n]+?)\s+0070\b", re.IGNORECASE | re.MULTILINE)

# Taxation option 1 = individual: printed as "Tributación individual" with an X in box 0068.
_INDIVIDUAL_TAXATION_RE = re.compile(r"tributaci[oó]n\s+individual\s*\n\s*X\s+0068\b", re.IGNORECASE)

# Declaration type: U = amount to pay, D = refund.
_DECLARATION_TYPE_RES = {
    "U": re.compile(r"(declaraci[oó]n|importe)\s+a\s+ingresar", re.IGNORECASE),
    "D": re.compile(r"declaraci[oó]n\s+a\s+devolver", re.IGNORECASE),
}

# Second instalment direct debit: the PDF prints the debit date followed by the
# "datos del ingreso del segundo plazo" section.
_SECOND_INSTALMENT_DEBIT_RE = re.compile(
    r"domiciliaci[oó]n\s+se\s+cargar[aá].{0,120}?segundo\s+plazo",
    re.IGNORECASE | re.DOTALL,
)

# Wrapper metadata some exports add around the model data ({"rawModel": {"type": ..., "data": ...}}).
_METADATA_PATHS = {"rawmodel.type"}


def _last_key(path):
    return re.sub(r"\[\d+\]", "", path).rsplit(".", 1)[-1].casefold()


class EsAeatModelo100Profile(DocumentProfile):
    name = "aeat_modelo_100"

    def detect(self, pdf_text, json_data):
        normalized_text = pdf_text.casefold()
        return (
            "modelo 100" in normalized_text
            and "impuesto sobre la renta de las personas físicas" in normalized_text
            and "agencia tributaria" in normalized_text
        )

    def should_skip_field(self, path):
        return path.casefold() in _METADATA_PATHS

    def confident_short_value_hit(self, pdf_text, path, value_str):
        key = _last_key(path)
        value = value_str.strip().upper()

        if key == "sexo":
            return self._sex_hit(pdf_text, path, value)
        if key == "comunidadautonoma":
            return self._community_hit(pdf_text, value)
        if key == "tipotributacion":
            return value == "1" and bool(_INDIVIDUAL_TAXATION_RE.search(pdf_text))
        if key == "tipodeclaracion":
            pattern = _DECLARATION_TYPE_RES.get(value)
            return bool(pattern and pattern.search(pdf_text))
        if key == "domiciliasegundoplazo":
            return value == "SI" and bool(_SECOND_INSTALMENT_DEBIT_RE.search(pdf_text))

        if value not in {"1", "2", "3", "4"}:
            return False
        if key in ("estadocivil", "estado_civil"):
            return any(code == value for code in _CIVIL_STATUS_RE.findall(pdf_text))
        if key in ("situacion", "situación", "situacioncodigo"):
            return any(code == value for code in _PROPERTY_SITUATION_RE.findall(pdf_text))
        return False

    @staticmethod
    def _sex_hit(pdf_text, path, value):
        label = _SEX_LABELS.get(value)
        if not label:
            return False
        person = next((p for p in _SEX_BOX_BY_PERSON if f".{p}." in f".{path.casefold()}."), None)
        if person is None:
            return False
        box = _SEX_BOX_BY_PERSON[person]
        return bool(re.search(rf"\b{label}\s+{box}\b", pdf_text, re.IGNORECASE))

    @staticmethod
    def _community_hit(pdf_text, value):
        labels = _AUTONOMOUS_COMMUNITY_LABELS.get(value.zfill(2))
        if not labels:
            return False
        printed = [m.casefold() for m in _AUTONOMOUS_COMMUNITY_RE.findall(pdf_text)]
        return any(label in name for name in printed for label in labels)
