"""Rules for the Spanish Social Security 'Datos personales' document."""

import re

from .base import DocumentProfile

# The address is printed as a block:
#   Dirección completa
#   <tipoVia> <nombreVia> <numero>[, Piso <piso>][, Puerta <puerta>]
#   (some documents also put a comma before the number: "CL X, 17, Piso 1")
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
        if path.casefold() == "datoscontacto.email":
            # Plain extraction glues the e-mail to the next label
            # ("...@mail.comDomicilio"), which defeats the generic word boundary.
            # An e-mail is distinctive enough to need only a leading boundary.
            return bool(re.search(rf"(?<![\w.@+-]){re.escape(value_str.strip())}", pdf_text, re.IGNORECASE))
        if not path.casefold().startswith("datosdireccion.") or key not in (
            "tipovia", "numero", "piso", "puerta", "pais"
        ):
            return False
        block = _ADDRESS_BLOCK_RE.search(pdf_text)
        if not block:
            return False
        street = block.group("street").strip()
        value = re.escape(value_str.strip())
        if key == "tipovia":
            return bool(re.match(rf"{value}\s", street, re.IGNORECASE))
        if key == "numero":
            base = re.sub(r",\s*(?:piso|puerta)\b.*$", "", street, flags=re.IGNORECASE)
            return bool(re.search(rf"[\s,]0*{value}\s*$", base, re.IGNORECASE))
        if key == "piso":
            return bool(re.search(rf",\s*piso\s+0*{value}\s*(?:,|$)", street, re.IGNORECASE))
        if key == "puerta":
            return bool(re.search(rf",\s*puerta\s+0*{value}\s*(?:,|$)", street, re.IGNORECASE))
        return block.group("country").strip().casefold() == value_str.strip().casefold()
