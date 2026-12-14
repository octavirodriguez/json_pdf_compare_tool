"""Tests for document-profile detection and profile-specific comparison rules."""

from auditor import compare_json_with_pdf
from profiles import detect_profile


class TestDocumentProfiles:
    def test_urssaf_zero_amounts_match_with_profile(self):
        pdf = (
            "DÉCLARATION MENSUELLE DE CHIFFRE D'AFFAIRES\n"
            "Régime micro-social simplifié\n"
            "Chiffre d'affaires des ventes de marchandises\n0 €\n"
            "Cotisations, contributions et impôts\n0 €\n"
        )
        profile = detect_profile(pdf, {})
        matches, mismatches, unverifiable = compare_json_with_pdf(
            {
                "declaration": {"chiffreAffairesDesVentesDeMarchandises": "0"},
                "montantAPayer": {"cotisationsEtContributions": [{"montant": "0"}]},
            },
            pdf,
            profile=profile,
        )
        assert any("chiffreAffairesDesVentesDeMarchandises" in path for path, _ in matches)
        assert any("cotisationsEtContributions[0].montant" in path for path, _ in matches)
        assert not mismatches
        assert not unverifiable

    def test_aeat_modelo_100_short_codes_match_with_profile(self):
        pdf = (
            "Agencia Tributaria Impuesto sobre la Renta de las Personas Físicas\n"
            "Modelo 100\nEstado civil (el 31-12-2025) (2) Casado/a 0007\n"
            "Situación. 1 0065\n"
        )
        profile = detect_profile(pdf, {})
        assert profile.name == "aeat_modelo_100"
        matches, mismatches, unverifiable = compare_json_with_pdf(
            {"estadoCivil": "2", "inmuebles": [{"situacion": "1"}]},
            pdf,
            profile=profile,
        )
        assert ("estadoCivil", "2") in matches
        assert ("inmuebles[0].situacion", "1") in matches
        assert not mismatches
        assert not unverifiable

    def test_aeat_modelo_100_unanchored_short_code_remains_unverifiable(self):
        pdf = "Agencia Tributaria\nModelo 100\nCódigo interno: 1\n"
        profile = detect_profile(pdf, {})
        matches, mismatches, unverifiable = compare_json_with_pdf(
            {"codigo": "1"}, pdf, profile=profile
        )
        assert not matches and not mismatches
        assert unverifiable == [("codigo", "1")]

    def test_aeat_modelo_130_profile_matches_anchored_short_codes(self):
        pdf = (
            "Agencia Tributaria Modelo 130\n"
            "INFORMACIÓN DE LA PRESENTACIÓN DE LA DECLARACIÓN\n"
            "NIF Presentador: 12345678Z\n"
            "Apellidos y Nombre: TEST PERSON\n"
            "Estado civil (1) Soltero/a\n"
            "Situación. 2 0065\n"
        )
        profile = detect_profile(pdf, {})
        assert profile.name == "aeat_modelo_130"
        matches, mismatches, unverifiable = compare_json_with_pdf(
            {"estadoCivil": "1", "inmuebles": [{"situacion": "2"}]},
            pdf,
            profile=profile,
        )
        assert ("estadoCivil", "1") in matches
        assert ("inmuebles[0].situacion", "2") in matches
        assert not mismatches and not unverifiable

    def test_aeat_modelo_130_unanchored_short_code_remains_unverifiable(self):
        pdf = (
            "Agencia Tributaria Modelo 130\n"
            "INFORMACIÓN DE LA PRESENTACIÓN DE LA DECLARACIÓN\n"
            "NIF Presentador: 12345678Z\n"
            "Apellidos y Nombre: TEST PERSON\n"
            "Código interno: 1\n"
        )
        profile = detect_profile(pdf, {})
        matches, mismatches, unverifiable = compare_json_with_pdf(
            {"codigo": "1"}, pdf, profile=profile
        )
        assert not matches and not mismatches
        assert unverifiable == [("codigo", "1")]

    def test_aeat_modelo_130_profile_matches_period(self):
        pdf = (
            "Modelo 130\n"
            "INFORMACIÓN DE LA PRESENTACIÓN DE LA DECLARACIÓN\n"
            "NIF Presentador: 47055169K\n"
            "Apellidos y Nombre: MARTINEZ-ACACIO BARNUEVO MANUEL\n"
            "Ejercicio 2026 Período 1T\n"
        )
        profile = detect_profile(pdf, {})
        matches, mismatches, unverifiable = compare_json_with_pdf(
            {"datosDevengo": {"ejercicio": "2026", "periodo": "1T"}},
            pdf,
            profile=profile,
        )
        assert ("datosDevengo.periodo", "1T") in matches
        assert not mismatches and not unverifiable

    def test_aeat_modelo_303_profile_matches_period(self):
        pdf = "Agencia Tributaria\nImpuesto sobre el Valor Añadido\nModelo 303 Autoliquidación\nEjercicio 2025 Período 4T\n"
        profile = detect_profile(pdf, {})
        assert profile.name == "aeat_modelo_303_iva_autoliquidacion"
        matches, mismatches, unverifiable = compare_json_with_pdf(
            {"devengo": {"periodo": "4T"}}, pdf, profile=profile
        )
        assert ("devengo.periodo", "4T") in matches
        assert not mismatches and not unverifiable

    def test_detects_aeat_modelo_390_profile(self):
        pdf = "Agencia Tributaria\nImpuesto sobre el Valor Añadido\nModelo 390\nDeclaración-Resumen anual\n"
        profile = detect_profile(pdf, {})
        assert profile.name == "aeat_modelo_390_iva_resumen_anual"

    def test_datos_fiscales_matches_name_and_nif(self):
        pdf = (
            "Consulta de Datos Fiscales\n"
            "DATOS IDENTIFICATIVOS\n"
            "NIF:\n12345678Z\n"
            "NOMBRE:\nTEST PERSON\n"
            "DOMICILIO FISCAL\n"
        )
        profile = detect_profile(pdf, {})
        assert profile.name == "aeat_datos_fiscales"

        matches, mismatches, unverifiable = compare_json_with_pdf(
            {
                "informacionPersonal": {
                    "identificacion": "12345678Z",
                    "nombre": "TEST PERSON",
                }
            },
            pdf,
            profile=profile,
        )

        assert ("informacionPersonal.identificacion", "12345678Z") in matches
        assert ("informacionPersonal.nombre", "TEST PERSON") in matches
        assert not mismatches
        assert not unverifiable

    def test_aeat_modelo_303_unanchored_short_code_remains_unverifiable(self):
        pdf = "Agencia Tributaria\nImpuesto sobre el Valor Añadido\nModelo 303 Autoliquidación\nCódigo interno 4T\n"
        profile = detect_profile(pdf, {})
        matches, mismatches, unverifiable = compare_json_with_pdf(
            {"codigo": "4T"}, pdf, profile=profile
        )
        assert not matches and not mismatches
        assert unverifiable == [("codigo", "4T")]

    def test_detects_anpr_profile(self):
        profile = detect_profile(
            "Protocollo ANPR: 4476086914\nCertificato contestuale Anagrafico di nascita\nAnagrafe Nazionale della Popolazione Residente",
            {},
        )
        assert profile.name == "anpr"

    def test_detects_agenzia_entrate_certification_profile(self):
        profile = detect_profile(
            "DATI ANAGRAFICI\nCERTIFICAZIONE LAVORO DIPENDENTE\nCertificazione redditi",
            {},
        )
        assert profile.name == "agenzia_entrate_certificazione_unica"

    def test_modello_730_skips_structural_labels_but_compares_values(self):
        pdf = "Agenzia delle Entrate Modello 730"
        data = {
            "prospettoLiquidazione730_3": {
                "quadros": [
                    {
                        "name": "Riepilogo della liquidazione",
                        "ref": "730-3",
                        "value": [{"value": "1234,56"}],
                    }
                ]
            },
            "quadros": [
                {
                    "name": "Credito d'imposta per l'abitazione principale",
                    "ref": "RIFERIMENTO-2024",
                    "value": [{"value": "9999,00"}],
                }
            ],
        }

        profile = detect_profile(pdf, data)
        assert profile.name == "agenzia_entrate_modello_730"
        matches, mismatches, unverifiable = compare_json_with_pdf(
            data, pdf, profile=profile
        )

        assert not matches
        assert mismatches == [
            ("prospettoLiquidazione730_3.quadros[0].value[0].value", "1234,56"),
            ("quadros[0].value[0].value", "9999,00"),
        ]
        assert unverifiable == []

    def test_modello_730_confirms_zero_cent_amount_on_its_referenced_row(self):
        pdf = "Agenzia delle Entrate Modello 730"
        row_name = "Acconto addizionale comunale IRPEF 2025"
        data = {
            "prospettoLiquidazione730_3": {
                "quadros": [
                    {
                        "name": row_name,
                        "ref": "78",
                        "value": [
                            {"name": "DICHIARANTE", "ref": "1", "value": "60.00"},
                            {"name": "CONIUGE", "ref": "2", "value": None},
                        ],
                    }
                ]
            },
            "quadros": [],
        }
        profile = detect_profile(pdf, data)

        matches, mismatches, unverifiable = compare_json_with_pdf(
            data,
            pdf,
            profile=profile,
            pdf_layout_text=f"{row_name} 78 60,00",
        )

        assert matches == [
            ("prospettoLiquidazione730_3.quadros[0].value[0].value", "60.00")
        ]
        assert not mismatches
        assert not unverifiable

    def test_modello_730_does_not_confirm_amount_without_row_reference(self):
        pdf = "Agenzia delle Entrate Modello 730 60 160"
        row_name = "Acconto addizionale comunale IRPEF 2025"
        data = {
            "prospettoLiquidazione730_3": {
                "quadros": [
                    {
                        "name": row_name,
                        "ref": "78",
                        "value": [
                            {"name": "DICHIARANTE", "ref": "1", "value": "60.00"},
                            {"name": "CONIUGE", "ref": "2", "value": None},
                        ],
                    }
                ]
            },
            "quadros": [],
        }
        profile = detect_profile(pdf, data)

        matches, mismatches, unverifiable = compare_json_with_pdf(
            data,
            pdf,
            profile=profile,
            pdf_layout_text=f"{row_name} 79 60,00",
        )

        assert not matches
        assert not mismatches
        assert unverifiable == [
            ("prospettoLiquidazione730_3.quadros[0].value[0].value", "60.00")
        ]

    def test_detects_inps_profile(self):
        profile = detect_profile(
            "Estratto conto previdenziale\nRegime generale\nCodice fiscale", {}
        )
        assert profile.name == "inps"

    def test_vida_laboral_profile_matches_visible_fields(self):
        pdf = (
            "INFORME DE VIDA LABORAL\nTesorería General de la Seguridad Social\n"
            "INFORME DE VIDA LABORAL - SITUACIONES\n"
            "nacido/a el 6 de octubre de 1981\nD.N.I. 04715345G\n"
            "22 Años 8.308 días 9 meses 0 días\n"
        )
        profile = detect_profile(pdf, {})
        matches, mismatches, unverifiable = compare_json_with_pdf(
            {
                "informacionPersonal": {"fechaNacimiento": "1981-10-06", "identificacion": "04715345G"},
                "resumen": {"periodoAlta": {"anos": "22", "meses": "9", "dias": "8308"}},
            },
            pdf,
            profile=profile,
        )
        assert ("informacionPersonal.fechaNacimiento", "1981-10-06") in matches
        assert not mismatches and not unverifiable

    def test_vida_laboral_unrelated_short_code_remains_unverifiable(self):
        pdf = "INFORME DE VIDA LABORAL\nTesorería General de la Seguridad Social\nINFORME DE VIDA LABORAL - SITUACIONES\n"
        profile = detect_profile(pdf, {})
        matches, mismatches, unverifiable = compare_json_with_pdf(
            {"codigoInterno": "1"}, pdf, profile=profile
        )
        assert not matches and not mismatches
        assert unverifiable == [("codigoInterno", "1")]

    def test_vida_laboral_profile_matches_table_values(self):
        pdf = (
            "INFORME DE VIDA LABORAL\nTesorería General de la Seguridad Social\n"
            "INFORME DE VIDA LABORAL - SITUACIONES\n"
            "01.09.2025 01.09.2025 31.08.2025 401 --- 01 1\n"
        )
        profile = detect_profile(pdf, {})
        assert profile.name == "seguridad_social_vida_laboral"
        matches, mismatches, unverifiable = compare_json_with_pdf(
            {"situaciones": [{"grupoCotizacion": "01", "dias": "1"}]},
            pdf,
            profile=profile,
        )
        assert ("situaciones[0].grupoCotizacion", "01") in matches
        assert ("situaciones[0].dias", "1") in matches
        assert not mismatches and not unverifiable

    def test_detects_seguridad_social_bases_cotizacion_profile(self):
        profile = detect_profile(
            "INFORME INTEGRAL DE BASES DE COTI\nZACIÓN\nRégimen: GENERAL\nEnero Febrero Marzo\n",
            {},
        )
        assert profile.name == "seguridad_social_bases_cotizacion"

    def test_bases_cotizacion_skips_derived_net_income_estimate(self):
        pdf = (
            "INFORME INTEGRAL DE BASES DE COTIZACIÓN\n"
            "Régimen: GENERAL Empresa/Razón Social: EMPRESA FICTICIA SL CCC: 00000000000\n"
            "Enero Febrero\n2099 1.234,56 1.111,11\n"
        )
        profile = detect_profile(pdf, {})
        matches, mismatches, unverifiable = compare_json_with_pdf(
            {
                "empresas": [{"bases": [{"periodo": "2099-01", "base": "1234.56"}]}],
                "ingresosNetosEstimadosAnualesCuentaAjena": "98765.43",
            },
            pdf,
            profile=profile,
        )
        assert ("empresas[0].bases[0].base", "1234.56") in matches
        assert not any("ingresosNetos" in path for path, _ in matches + mismatches + unverifiable)

    def test_bases_cotizacion_matches_zero_padded_dni(self):
        pdf = "INFORME INTEGRAL DE BASES DE COTIZACIÓN\nNOMBRE FICTICIO 000000000000 DNI: 000000001R\n"
        profile = detect_profile(pdf, {})
        ok, _, _ = compare_json_with_pdf({"informacionPersonal": {"identificacion": "00000001R"}}, pdf, profile=profile)
        assert ok == [("informacionPersonal.identificacion", "00000001R")]
        bad, _, _ = compare_json_with_pdf({"informacionPersonal": {"identificacion": "00000002W"}}, pdf, profile=profile)
        assert not bad

    def test_detects_ricevuta_agenzia_profile(self):
        profile = detect_profile(
            "COMUNICAZIONE DI AVVENUTO RICEVIMENTO\nDichiarazione 730 2024\nProtocollo",
            {},
        )
        assert profile.name == "ricevuta_agenzia_entrate"

    def test_vida_laboral_matches_identification_when_present(self):
        pdf = (
            "INFORME DE VIDA LABORAL\nTesorería General de la Seguridad Social\n"
            "INFORME DE VIDA LABORAL - SITUACIONES\nIdentificación: Y3475110P\n"
        )
        profile = detect_profile(pdf, {})
        matches, mismatches, unverifiable = compare_json_with_pdf(
            {"informacionPersonal": {"identificacion": "Y3475110P"}},
            pdf,
            profile=profile,
        )
        assert ("informacionPersonal.identificacion", "Y3475110P") in matches
        assert not mismatches and not unverifiable

    def test_vida_laboral_identification_ignores_leading_zero(self):
        pdf = (
            "INFORME DE VIDA LABORAL\nTesorería General de la Seguridad Social\n"
            "INFORME DE VIDA LABORAL - SITUACIONES\nD.N.I. 050894813E\n"
        )
        profile = detect_profile(pdf, {})
        matches, mismatches, unverifiable = compare_json_with_pdf(
            {"informacionPersonal": {"identificacion": "50894813E"}},
            pdf,
            profile=profile,
        )
        assert ("informacionPersonal.identificacion", "50894813E") in matches
        assert not mismatches and not unverifiable

AEAT_100_PDF = (
    "Agencia Tributaria Impuesto sobre la Renta de las Personas Físicas\nModelo 100\n"
    "Sexo del primer declarante\nMujer 0005\nSexo del cónyuge\nHombre 0059\n"
    "Comunidad Autónoma de residencia\nCOMUNITAT VALENCIANA 0070\n"
    "Opción de tributación\n Tributación individual\nX 0068\n"
    "Inmueble 1\n Situación. 1 0065\n"
    "El importe de la domiciliación se cargará el día\n: 30/06/2026\n"
    "Declaración a Ingresar. Datos del ingreso del segundo plazo\n"
)


class TestAeatModelo100Codes:
    def compare(self, data, pdf=AEAT_100_PDF):
        return compare_json_with_pdf(data, pdf, profile=detect_profile(pdf, data))

    def test_code_fields_printed_as_labels_match(self):
        data = {
            "datosIdentificativos": {"declarante": {"sexo": "M"}, "conyuge": {"sexo": "H"}},
            "datosEconomicos": {
                "comunidadAutonoma": "17",
                "tipoTributacion": "1",
                "titulares": [{"inmuebles": [{"situacionCodigo": "1"}]}],
            },
            "datosIngresoDevolucion": {
                "tipoDeclaracion": "U",
                "aIngresar": {"pagoFraccionado": {"domiciliaSegundoPlazo": "SI"}},
            },
        }
        matches, mismatches, unverifiable = self.compare(data)
        assert not mismatches and not unverifiable
        assert len(matches) == 7

    def test_wrong_codes_are_not_confirmed(self):
        data = {
            "declarante": {"sexo": "H"},
            "comunidadAutonoma": "02",
            "tipoDeclaracion": "D",
        }
        matches, _, unverifiable = self.compare(data)
        assert not matches
        assert len(unverifiable) == 3

    def test_unknown_community_code_stays_unverifiable(self):
        _, _, unverifiable = self.compare({"comunidadAutonoma": "09"})
        assert unverifiable == [("comunidadAutonoma", "09")]

    def test_raw_model_wrapper_type_is_skipped(self):
        matches, mismatches, unverifiable = self.compare({"rawModel": {"type": "AEAT_100_RENTA"}})
        assert not matches and not mismatches and not unverifiable


class TestSsCertificadoIntegradoPrestaciones:
    PDF = (
        "CERTIFICADO INTEGRADO \nDE PRESTACIONES\nDNI 012345678Z\n"
        "Sede Electrónica de la Seguridad Social\n"
    )

    def test_zero_padded_dni_matches(self):
        profile = detect_profile(self.PDF, {})
        assert profile.name == "ss_certificado_integrado_prestaciones"
        matches, mismatches, unverifiable = compare_json_with_pdf(
            {"datosIdentificativos": {"identificacion": "12345678Z"}}, self.PDF, profile=profile
        )
        assert matches == [("datosIdentificativos.identificacion", "12345678Z")]

    def test_different_dni_is_not_matched(self):
        profile = detect_profile(self.PDF, {})
        matches, _, _ = compare_json_with_pdf(
            {"datosIdentificativos": {"identificacion": "87654321X"}}, self.PDF, profile=profile
        )
        assert not matches


class TestAeatCertificadoIrpf:
    PDF = (
        "CERTIFICADO DE IMPUTACIONES DEL I.R.P.F. 2025\nCERTIFICA QUE:\n"
        "No consta que haya presentado declaración del Impuesto sobre la Renta de las Personas Físicas\n"
        "correspondiente al ejercicio 2025.\n"
    )

    def test_situation_enum_matches_sentence(self):
        profile = detect_profile(self.PDF, {})
        assert profile.name == "aeat_certificado_irpf"
        matches, mismatches, unverifiable = compare_json_with_pdf(
            {"situacion": "renta_no_presentada_imputaciones"}, self.PDF, profile=profile
        )
        assert matches == [("situacion", "renta_no_presentada_imputaciones")]

    def test_unknown_situation_is_not_confirmed(self):
        profile = detect_profile(self.PDF, {})
        matches, _, _ = compare_json_with_pdf({"situacion": "renta_presentada"}, self.PDF, profile=profile)
        assert not matches


class TestSsDatosPersonales:
    PDF = (
        "Datos personales\nNúmero de Seguridad Social\n-Domicilio\n"
        "Dirección completa\nCL MAYOR 12\n28001 MADRID (MADRID)\nES\n"
    )

    def test_short_address_codes_anchored_in_address_block(self):
        profile = detect_profile(self.PDF, {})
        assert profile.name == "ss_datos_personales"
        data = {"datosDireccion": {"tipoVia": "CL", "numero": "12", "pais": "ES"}}
        matches, mismatches, unverifiable = compare_json_with_pdf(data, self.PDF, profile=profile)
        assert len(matches) == 3 and not mismatches and not unverifiable

    def test_floor_door_and_glued_email_confirmed(self):
        pdf = (
            "Datos personales\nNúmero de Seguridad Social\n"
            "Correo electrónico\nfulano.ficticio@example.comDomicilio\n"
            "Dirección completa\nCL INVENTADA, 7, Piso 4, Puerta C\n00000 VILLAFICTICIA (NINGUNA)\nES\n"
        )
        profile = detect_profile(pdf, {})
        data = {
            "datosContacto": {"email": "fulano.ficticio@example.com"},
            "datosDireccion": {"numero": "7", "piso": "4", "puerta": "C"},
        }
        matches, mismatches, unverifiable = compare_json_with_pdf(data, pdf, profile=profile)
        assert len(matches) == 4 and not mismatches and not unverifiable

    def test_wrong_floor_door_and_email_not_confirmed(self):
        pdf = (
            "Datos personales\nNúmero de Seguridad Social\n"
            "Correo electrónico\nfulano.ficticio@example.comDomicilio\n"
            "Dirección completa\nCL INVENTADA 7, Piso 4, Puerta C\n00000 VILLAFICTICIA (NINGUNA)\nES\n"
        )
        profile = detect_profile(pdf, {})
        data = {
            "datosContacto": {"email": "ficticio@example.com"},
            "datosDireccion": {"numero": "4", "piso": "7", "puerta": "D"},
        }
        matches, _, _ = compare_json_with_pdf(data, pdf, profile=profile)
        assert not matches

    def test_wrong_address_codes_are_not_confirmed(self):
        profile = detect_profile(self.PDF, {})
        data = {"datosDireccion": {"tipoVia": "AV", "numero": "21", "pais": "FR"}}
        matches, _, unverifiable = compare_json_with_pdf(data, self.PDF, profile=profile)
        assert not matches and len(unverifiable) == 3
