"""Document-model profiles for model-specific audit rules."""

from .es_aeat_modelo_100 import EsAeatModelo100Profile
from .es_aeat_modelo_130 import EsAeatModelo130Profile
from .es_aeat_modelo_303 import EsAeatModelo303Profile
from .es_aeat_modelo_390 import EsAeatModelo390Profile
from .es_aeat_certificado_irpf import EsAeatCertificadoIrpfProfile
from .es_aeat_datos_fiscales import EsAeatDatosFiscalesProfile
from .es_ss_bases_cotizacion import EsSsBasesCotizacionProfile
from .es_ss_certificado_integrado_prestaciones import EsSsCertificadoIntegradoPrestacionesProfile
from .es_ss_datos_personales import EsSsDatosPersonalesProfile
from .es_ss_vida_laboral import EsSsVidaLaboralProfile
from .fr_urssaf_autoentrepreneur import FrUrssafAutoentrepreneurProfile
from .it_agenzia_entrate_certificazione_unica import ItAgenziaEntrateCertificazioneUnicaProfile
from .it_agenzia_entrate_modello_730 import ItAgenziaEntrateModello730Profile
from .it_agenzia_entrate_ricevuta import ItAgenziaEntrateRicevutaProfile
from .it_anpr_certificato import ItAnprCertificatoProfile
from .it_inps_estratto_conto import ItInpsEstrattoContoProfile


PROFILES = (
    EsAeatModelo100Profile(),
    EsAeatModelo130Profile(),
    EsAeatModelo303Profile(),
    EsAeatModelo390Profile(),
    EsAeatDatosFiscalesProfile(),
    EsAeatCertificadoIrpfProfile(),
    EsSsBasesCotizacionProfile(),
    EsSsCertificadoIntegradoPrestacionesProfile(),
    EsSsDatosPersonalesProfile(),
    EsSsVidaLaboralProfile(),
    FrUrssafAutoentrepreneurProfile(),
    ItAgenziaEntrateCertificazioneUnicaProfile(),
    ItAgenziaEntrateModello730Profile(),
    ItAgenziaEntrateRicevutaProfile(),
    ItAnprCertificatoProfile(),
    ItInpsEstrattoContoProfile(),
)


def detect_profile(pdf_text, json_data):
    """Return the first profile that recognizes the document, if any."""
    return next(
        (profile for profile in PROFILES if profile.detect(pdf_text, json_data)),
        None,
    )