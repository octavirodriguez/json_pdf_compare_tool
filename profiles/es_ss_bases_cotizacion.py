"""Rules for Spanish Seguridad Social contribution-base reports."""

import re

from .base import DocumentProfile


_REPORT_TITLE_RE = re.compile(
    r"informe\s+integral\s+de\s+bases\s+de\s+coti\s*zaci[oó]n",
    re.IGNORECASE,
)


class EsSsBasesCotizacionProfile(DocumentProfile):
    name = "seguridad_social_bases_cotizacion"

    def detect(self, pdf_text, json_data):
        return bool(_REPORT_TITLE_RE.search(pdf_text))
    def should_skip_field(self, path):
        # Parser-derived estimate (computed from the monthly bases); the TGSS
        # "Informe integral de bases" never prints it, so it cannot be checked
        # against the PDF.
        return path.casefold() == "ingresosnetosestimadosanualescuentaajena"

    def confident_short_value_hit(self, pdf_text, path, value_str):
        # The report prints the DNI/NIE left-padded to 10 characters
        # ("DNI: 012345678Z"), so the unpadded JSON value never matches as a word.
        if path.casefold() != "informacionpersonal.identificacion":
            return False
        value = re.escape(value_str.strip())
        return bool(re.search(rf"(?:DNI|NIE|NIF)\s*:\s*0*{value}(?!\w)", pdf_text, re.IGNORECASE))
