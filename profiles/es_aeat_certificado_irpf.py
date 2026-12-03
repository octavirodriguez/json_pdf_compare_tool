"""Rules for the Spanish AEAT IRPF certificate (certificado de IRPF / de imputaciones)."""

import re

from .base import DocumentProfile

_DETECT_RE = re.compile(r"certificado\b.{0,40}i\.?\s?r\.?\s?p\.?\s?f", re.IGNORECASE)

# `situacion` is an internal enum; the PDF states it as a sentence.
# Only values confirmed against real production PDFs are listed.
_SITUATION_PATTERNS = {
    "renta_no_presentada_imputaciones": (
        re.compile(r"no\s+consta\s+que\s+haya\s+presentado\s+declaraci[oó]n", re.IGNORECASE),
        re.compile(r"certificado\s+de\s+imputaciones", re.IGNORECASE),
    ),
}


class EsAeatCertificadoIrpfProfile(DocumentProfile):
    name = "aeat_certificado_irpf"

    def detect(self, pdf_text, json_data):
        return bool(_DETECT_RE.search(pdf_text)) and "modelo 100" not in pdf_text.casefold()

    def confident_short_value_hit(self, pdf_text, path, value_str):
        if path.rsplit(".", 1)[-1].casefold() != "situacion":
            return False
        patterns = _SITUATION_PATTERNS.get(value_str.strip().casefold())
        return bool(patterns) and all(p.search(pdf_text) for p in patterns)
