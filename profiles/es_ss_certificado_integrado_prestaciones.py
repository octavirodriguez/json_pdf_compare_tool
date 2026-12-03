"""Rules for the Spanish Social Security 'Certificado integrado de prestaciones'."""

import re

from .base import DocumentProfile

_DNI_RE = re.compile(r"^\d{8}[A-Z]$")


class EsSsCertificadoIntegradoPrestacionesProfile(DocumentProfile):
    name = "ss_certificado_integrado_prestaciones"

    def detect(self, pdf_text, json_data):
        text = pdf_text.casefold()
        return (
            "certificado integrado" in text
            and "prestaciones" in text
            and "seguridad social" in text
        )

    def confident_short_value_hit(self, pdf_text, path, value_str):
        # The PDF prints the DNI zero-padded to 9 digits ("DNI 012345678Z")
        # while the JSON stores the usual 8-digit form ("12345678Z").
        if path.casefold().endswith("identificacion") and _DNI_RE.match(value_str.upper()):
            return bool(re.search(rf"\bDNI\s+0?{re.escape(value_str)}\b", pdf_text, re.IGNORECASE))
        return False
