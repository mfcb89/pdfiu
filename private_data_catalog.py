"""What the private data search can look for: every kind, its variants by country or language, and an example of each."""

from dataclasses import dataclass


PLACES = {
    "es": "España", "la": "Latinoamérica", "pt": "Portugal y Brasil", "fr": "Francia y Bélgica", "it": "Italia",
    "de": "Alemania, Austria y Suiza", "gb": "Reino Unido e Irlanda", "us": "Estados Unidos y Canadá",
    "eu": "Resto de Europa", "xx": "Otros países",
}
KIND_LABELS = {
    "person": "Nombres y apellidos", "birth": "Fechas de nacimiento", "personal": "Otros datos personales",
    "address": "Direcciones y ubicaciones", "phone": "Teléfonos", "email": "Correos electrónicos",
    "online": "Internet y dispositivos", "id": "Documentos de identidad", "passport": "Pasaportes",
    "license": "Permisos de conducir", "social": "Seguridad Social", "health": "Salud",
    "organization": "Nombres de empresas", "company": "Identificación fiscal de empresas",
    "iban": "Cuentas bancarias", "card": "Tarjetas de pago", "money": "Importes", "cadastral": "Inmuebles",
    "plate": "Vehículos", "reference": "Expedientes y contratos", "secret": "Contraseñas y claves",
}
KINDS = tuple(KIND_LABELS)


@dataclass(frozen=True)
class Variant:
    code: str
    label: str
    places: str  # Keys of PLACES. Empty when it is written the same way everywhere.
    marked: str  # Invented example. «» encloses what the search finds.
    default: bool = True

    @property
    def kind(self):
        return self.code.partition(":")[0]

    @property
    def example(self):
        return self.marked.replace("«", "").replace("»", "")


VARIANTS = tuple(Variant(*row) for row in (
    ("person:es", "En español", "es la", "D. «Eustaquio Prado Gil»"),
    ("person:ca", "En catalán, gallego y euskera", "es", "Nom i cognoms: «Jordi Puig Ferrer»"),
    ("person:en", "En inglés", "gb us", "Mr «Oliver Bennett»"),
    ("person:fr", "En francés", "fr", "Mme «Claire Dubois»"),
    ("person:it", "En italiano", "it", "Sig.ra «Giulia Rossi»"),
    ("person:de", "En alemán", "de", "Herr «Klaus Weber»"),
    ("person:pt", "En portugués", "pt", "Nome: «João Pereira da Silva»"),

    ("birth:es", "En español", "es la", "Fecha de nacimiento: «03/05/1980»"),
    ("birth:ca", "En catalán, gallego y euskera", "es", "Data de naixement: «3 de maig de 1980»"),
    ("birth:en", "En inglés", "gb us", "Date of birth: «May 3, 1980»"),
    ("birth:fr", "En francés", "fr", "née le «3 mai 1980»"),
    ("birth:it", "En italiano", "it", "nata il «3 maggio 1980»"),
    ("birth:de", "En alemán", "de", "geboren am «3. Mai 1980»"),
    ("birth:pt", "En portugués", "pt", "Data de nascimento: «3 de maio de 1980»"),

    ("personal:nationality", "Nacionalidad", "", "Nacionalidad: «española»"),
    ("personal:birthplace", "Lugar de nacimiento", "", "natural de «Elche»"),
    ("personal:status", "Estado civil y sexo", "", "Estado civil: «casada»"),
    ("personal:parents", "Nombre de los padres", "", "hijo de «Juan y Carmen»"),
    ("personal:belief", "Religión, ideología, sindicato, origen u orientación sexual", "", "Afiliación sindical: «Sindicato Ejemplo»"),

    ("address:es", "España", "es", "«Calle Mayor, 5, 2.º B, 03001 Alicante»"),
    ("address:la", "Latinoamérica", "la", "«Carrera 15 # 93-47»"),
    ("address:pt", "Portugal y Brasil", "pt", "«Rua das Flores, 12, 1200-195 Lisboa»"),
    ("address:fr", "Francia y Bélgica", "fr", "«12 rue de la Paix, 75002 Paris»"),
    ("address:it", "Italia", "it", "«Via Garibaldi 12, 00184 Roma»"),
    ("address:de", "Alemania, Austria y Suiza", "de", "«Hauptstraße 5, 10115 Berlin»"),
    ("address:en", "Reino Unido, Irlanda, Estados Unidos y Canadá", "gb us", "«221B Baker Street, London NW1 6XE»"),
    ("address:coordinates", "Coordenadas", "", "«38.26987, -0.71253»"),

    ("phone:es", "España", "es", "«612 345 678»"),
    ("phone:intl", "Con prefijo internacional", "", "«+44 20 7946 0958»"),
    ("phone:label", "De cualquier país, con su etiqueta", "", "Phone: «(415) 555-0132»"),

    ("email:any", "Correos electrónicos", "", "«ana@ejemplo.es»"),

    ("online:user", "Usuarios y perfiles de redes sociales", "", "Usuario: «ana.prado80»"),
    ("online:ip", "Direcciones IP", "", "«192.168.1.20»"),
    ("online:mac", "Direcciones MAC", "", "«3C:5A:B4:12:9F:01»"),
    ("online:web", "Páginas web", "", "«https://www.ejemplo.es/ana»", False),

    ("id:dni", "DNI y NIF", "es", "«12345678Z»"),
    ("id:nie", "NIE", "es", "«X1234567L»"),
    ("id:la", "Cédula, DNI, RUT, CUIT, CURP y RFC", "la", "Cédula de ciudadanía: «1.020.304.050»"),
    ("id:pt", "NIF, Cartão de Cidadão y CPF", "pt", "NIF: «123 456 789»"),
    ("id:fr", "CNI, titre de séjour, número fiscal y registro nacional belga", "fr", "CNI n° «X4RTBPFW4»"),
    ("id:it", "Codice fiscale y carta d'identità", "it", "«RSSGLI85T50H501Q»"),
    ("id:de", "Personalausweis y Steuer-ID", "de", "Personalausweis: «L01X00T47»"),
    ("id:eu", "BSN, PESEL, CNP, personnummer y similares", "eu", "PESEL: «44051401359»"),
    ("id:xx", "CIN de Marruecos, China e India", "xx", "CIN: «BK123456»"),

    ("passport:number", "Número de pasaporte", "", "Pasaporte n.º «PAA123456»"),
    ("passport:mrz", "Líneas de lectura mecánica", "", "«P<ESPPRADO<GIL<<EUSTAQUIO<<<<<<<<<<<<<<<<<<<»"),
    ("license:any", "Permisos de conducir", "", "Permiso de conducir n.º «12345678Z»"),

    ("social:es", "Número de afiliación (NAF, NUSS)", "es", "«28 12345678 40»"),
    ("social:la", "NSS e IMSS", "la", "IMSS: «12345678903»"),
    ("social:pt", "NISS y PIS", "pt", "NISS: «12345678901»"),
    ("social:fr", "Numéro de sécurité sociale (NIR)", "fr", "«2 85 05 78 006 084 41»"),
    ("social:de", "Rentenversicherungsnummer y AHV", "de", "«756.1234.5678.97»"),
    ("social:gb", "National Insurance y PPS", "gb", "«AB 12 34 56 C»"),
    ("social:us", "Social Security Number y SIN", "us", "«123-45-6789»"),

    ("health:record", "Historia clínica", "", "Historia clínica n.º «456789»"),
    ("health:card", "Tarjeta sanitaria (CIP, SIP, NHS…)", "", "SIP: «1234567»"),
    ("health:condition", "Diagnósticos, alergias y medicación", "", "Diagnóstico: «diabetes tipo 2»"),
    ("health:blood", "Grupo sanguíneo", "", "Grupo sanguíneo: «A+»"),
    ("health:disability", "Discapacidad, dependencia e incapacidad", "", "Grado de discapacidad: «33 %»"),

    ("organization:es", "S. L., S. A., cooperativas y C. B.", "es", "«Ejemplo Obras, S. L.»"),
    ("organization:la", "S. A. de C. V., S. A. S., S. R. L.", "la", "«Constructora Ejemplo, S.A. de C.V.»"),
    ("organization:pt", "Lda. y Ltda.", "pt", "«Construções Exemplo, Lda.»"),
    ("organization:fr", "SARL, SAS, SCI y EURL", "fr", "«Durand Travaux SARL»"),
    ("organization:it", "S.r.l. y S.p.A.", "it", "«Esempio Costruzioni S.r.l.»"),
    ("organization:de", "GmbH, AG, KG, B.V. y N.V.", "de eu", "«Beispiel Bau GmbH»"),
    ("organization:en", "Ltd, PLC, LLC e Inc.", "gb us", "«Example Builders Ltd»"),

    ("company:es", "CIF", "es", "«B12345674»"),
    ("company:vat", "NIF-IVA de la Unión Europea y VAT", "es pt fr it de gb eu", "«FR40303265045»"),
    ("company:la", "RUC, NIT, RFC y CUIT de empresas", "la", "RUC: «20123456789»"),
    ("company:pt", "NIPC y CNPJ", "pt", "«12.345.678/0001-95»"),
    ("company:fr", "SIREN y SIRET", "fr", "SIRET: «732 829 320 00074»"),
    ("company:it", "Partita IVA", "it", "P. IVA «12345678903»"),
    ("company:de", "Handelsregister", "de", "HRB «123456»"),
    ("company:en", "Company number y EIN", "gb us", "Company number: «01234567»"),

    ("iban:es", "IBAN español y CCC", "es", "«ES91 2100 0418 4502 0005 1332»"),
    ("iban:other", "IBAN de otros países", "pt fr it de gb eu xx", "«DE89 3704 0044 0532 0130 00»"),
    ("iban:account", "Número de cuenta, CLABE, CBU, routing y sort code", "", "Account number: «12345678»"),
    ("iban:bic", "BIC y SWIFT", "", "BIC: «CAIXESBBXXX»"),
    ("iban:crypto", "Monederos de criptomonedas", "", "«0x52908400098527886E0F7030069857D2E4169EE7»"),

    ("card:number", "Número de tarjeta", "", "«4111 1111 1111 1111»"),
    ("card:security", "Caducidad y CVV", "", "CVV: «123»"),
    ("money:any", "Importes con su moneda", "", "«1.234,56 €»", False),

    ("cadastral:es", "Referencia catastral", "es", "«9872023VH5797S0001WX»"),
    ("cadastral:registry", "Finca registral, CRU e IDUFIR", "es", "Finca registral n.º «12.345»"),

    ("plate:es", "Matrícula española", "es", "«1234 BCD»"),
    ("plate:other", "Matrícula de otros países", "la pt fr it de gb us eu xx", "Number plate: «AB12 CDE»"),
    ("plate:vin", "Número de bastidor", "", "Bastidor: «VF1BB05CF12345678»"),

    ("reference:case", "Expedientes, autos y NIG", "", "Expediente: «2026/001234»"),
    ("reference:notary", "Protocolo notarial", "es la", "Protocolo «1.234»"),
    ("reference:policy", "Pólizas y siniestros", "", "Póliza n.º «AB-1234567»"),
    ("reference:member", "Número de colegiado", "", "Colegiado n.º «12345»"),
    ("reference:supply", "Suministros de luz y gas (CUPS)", "es", "«ES0021000000000001AB0F»"),
    ("reference:invoice", "Facturas, contratos y pedidos", "", "Factura n.º «F-2026-0012»", False),

    ("secret:password", "Contraseñas y PIN", "", "Contraseña: «Olivo.2026»"),
    ("secret:key", "Claves de servicios informáticos", "", "«ghp_16C7e42F292c6912E7710c838347Ae178B4a»"),
    ("secret:csv", "Código seguro de verificación", "es", "CSV: «GEN-a1b2-c3d4-e5f6»"),
))
DEFAULT_CODES = frozenset(variant.code for variant in VARIANTS if variant.default)


def codes_of(kinds):
    """Expand kinds ("id") and codes ("id:dni") to codes. None stands for the usual search."""
    if kinds is None:
        return DEFAULT_CODES
    return frozenset(variant.code for variant in VARIANTS if variant.code in kinds or variant.kind in kinds)


def markdown():
    """Write the list of docs/datos-privados.md. Run this file to update it."""
    lines = ["# Datos que busca PDFiu", "",
             "Todos los ejemplos son inventados. Si el ejemplo lleva una etiqueta, el dato solo se reconoce junto a ella o a otra equivalente.",
             "La búsqueda puede pasar datos por alto: revisa siempre el documento antes de compartirlo."]
    for kind, label in KIND_LABELS.items():
        lines += ["", f"## {label}", "", "| Clase | Países | Ejemplo | Marcado de inicio |", "|---|---|---|---|"]
        for variant in VARIANTS:
            if variant.kind == kind:
                places = ", ".join(PLACES[place] for place in variant.places.split()) or "Todos"
                lines.append(f"| {variant.label} | {places} | `{variant.example}` | {'Sí' if variant.default else 'No'} |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    from pathlib import Path

    (Path(__file__).parent / "docs" / "datos-privados.md").write_text(markdown(), encoding="utf-8")
