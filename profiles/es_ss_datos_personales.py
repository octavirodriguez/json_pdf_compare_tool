"""Rules for the Spanish Social Security 'Datos personales' document."""

import re

from .base import DocumentProfile

# The address is printed as a block:
#   Dirección completa
#   <tipoVia> <nombreVia> <numero>
#   <codigoPostal> <localidad> (<provincia>)
#   <pais>
_ADDRESS_BLOCK_RE = re.compile(
    r"direcci[oó]n\s+completa\s*\n(?P<street>[^\n]+)\n(?P<city>[^\n]+)\n(?P<country>[^\n]+)",
    re.IGNORECASE,
)


class EsSsDatosPersonalesProfile(DocumentProfile):
    name = "ss_datos_personales"

    def detect(self, pdf_text, json_data):
        text = pdf_text.casefold()
        return "datos personales" in text and "número de seguridad social" in text

    def confident_short_value_hit(self, pdf_text, path, value_str):
        key = path.rsplit(".", 1)[-1].casefold()
        if not path.casefold().startswith("datosdireccion.") or key not in ("tipovia", "numero", "pais"):
            return False
        block = _ADDRESS_BLOCK_RE.search(pdf_text)
        if not block:
            return False
        street = block.group("street").strip()
        value = re.escape(value_str.strip())
        if key == "tipovia":
            return bool(re.match(rf"{value}\s", street, re.IGNORECASE))
        if key == "numero":
            return bool(re.search(rf"\s0*{value}$", street, re.IGNORECASE))
        return block.group("country").strip().casefold() == value_str.strip().casefold()
