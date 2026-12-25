"""Number patterns by country, and the check digits that tell them from ordinary numbers.

Numbers without a distinctive shape or a check digit are only accepted next to a label such as "PESEL:".
"""

import re


# "n.º", "number:", "nº -" and so on, between a label and its value.
SIGN = (r"(?:[ ]?(?:(?i:number|numero|número|numéro|nummer|n\.?[ºo°]?\.?|n[úu]m\.?|no\.|nr\.?)(?!\w)|:|-)){0,3}[ :.]{0,3}")
CODE = r"(?=[\w./-]*\d)[A-Z0-9](?:[A-Z0-9./-]{2,28}[A-Z0-9])"
_WORD = r"[A-ZÀ-ÖØ-Þ][\wß'’.-]*[\wß]"


def labelled(label, value):
    return rf"(?i:{label}){SIGN}(?P<value>{value})"


def _digits(text):
    return [int(char) for char in text if char.isdigit()]


def _weighted(digits, weights):
    return sum(digit * weight for digit, weight in zip(digits, weights))


def is_pt_nif(text):
    digits = _digits(text)
    check = 11 - _weighted(digits, range(9, 1, -1)) % 11
    return len(digits) == 9 and digits[8] == (check if check < 10 else 0)


def is_cpf(text):
    digits = _digits(text)
    return len(digits) == 11 and len(set(digits)) > 1 and all(
        digits[size] == _weighted(digits, range(size + 1, 1, -1)) * 10 % 11 % 10 for size in (9, 10))


def is_cnpj(text):
    digits, weights = _digits(text), (6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)
    return len(digits) == 14 and all(
        digits[size] == (lambda rest: 0 if rest < 2 else 11 - rest)(_weighted(digits, weights[13 - size:]) % 11) for size in (12, 13))


def is_cuit(text):
    digits = _digits(text)
    return len(digits) == 11 and digits[10] == (0, 9, 9, 8, 7, 6, 5, 4, 3, 2, 1)[_weighted(digits, (5, 4, 3, 2, 7, 6, 5, 4, 3, 2)) % 11]


def is_rut(text):
    body, check = "".join(char for char in text[:-1] if char.isdigit()), text[-1].upper()
    total = sum(int(digit) * (2 + position % 6) for position, digit in enumerate(reversed(body)))
    return "0123456789K0"[11 - total % 11] == check


def is_be_number(text):
    digits = "".join(map(str, _digits(text)))
    # People born from 2000 on have the check digits of the number preceded by a 2.
    return any(97 - int(century + digits[:9]) % 97 == int(digits[9:]) for century in ("", "2"))


def is_nir(text):
    plain = re.sub(r"\s", "", text).upper().replace("2A", "19", 1).replace("2B", "18", 1)
    return len(plain) == 15 and plain.isdigit() and 97 - int(plain[:13]) % 97 == int(plain[13:])


def is_ahv(text):
    digits = _digits(text)
    return digits[12] == -_weighted(digits[:12], (1, 3) * 6) % 10


def is_cn_id(text):
    weights = (7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2)
    return "10X98765432"[_weighted(_digits(text[:17]), weights) % 11] == text[17]


def has_birth_date(text):
    date = re.search(r"\d{6}", text).group()
    return 1 <= int(date[2:4]) <= 12 and 1 <= int(date[4:]) <= 31


def is_ip(text):
    # "4.2.1.3" is more often a section of a document than an address.
    return int(text.split(".")[0]) >= 10


def has_enough_digits(text):
    return len(_digits(text)) >= 6


_MONTHS = {
    "ca": "gener|febrer|març|abril|maig|juny|juliol|agost|setembre|octubre|novembre|desembre|xaneiro|febreiro|marzo|maio|xuño|xullo|agosto|outubro|novembro|decembro",
    "en": "jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?",
    "fr": "janvier|février|fevrier|mars|avril|mai|juin|juillet|août|aout|septembre|octobre|novembre|décembre|decembre",
    "it": "gennaio|febbraio|marzo|aprile|maggio|giugno|luglio|agosto|settembre|ottobre|novembre|dicembre",
    "de": "januar|jänner|februar|märz|april|mai|juni|juli|august|september|oktober|november|dezember",
    "pt": "janeiro|fevereiro|março|abril|maio|junho|julho|agosto|setembro|outubro|novembro|dezembro",
}
_BIRTH = {
    "ca": r"nascu(?:t|da)(?:[ ]a[ ][^\n.;\d]{1,30})?[ ]el|data[ ]de[ ]naixement|data[ ]de[ ]nacemento|nad[oa][ ]o|jaioteguna|jaiotze[ -]data",
    "en": r"born(?:[ ]in[ ][^\n.;\d]{1,30})?(?:[ ]on)?|date[ ]of[ ]birth|birth[ ]?date|D\.?O\.?B\.?",
    "fr": r"née?(?:\(e\))?(?:[ ]à[ ][^\n.;\d]{1,30})?[ ]le|date[ ]de[ ]naissance",
    "it": r"nat[oa](?:[ ]a[ ][^\n.;\d]{1,30})?[ ]il|data[ ]di[ ]nascita",
    "de": r"geboren(?:[ ]am)?|geb\.|geburtsdatum",
    "pt": r"nascid[oa](?:[ ]em[ ][^\n.;\d]{1,30})?[ ][ae]m?|data[ ]de[ ]nascimento",
}


def _birth(code):
    month = rf"(?i:{_MONTHS[code]})\.?"
    return (rf"(?i:{_BIRTH[code]})[ .:\r\n]{{1,4}}(?P<value>\d{{4}}-\d{{2}}-\d{{2}}|\d{{1,2}}[/.-]\d{{1,2}}[/.-]\d{{2,4}}|"
            rf"\d{{1,2}}(?:st|nd|rd|th|er|\.|º)?[ ](?:(?:of|de|di|d['’])[ ]?)?{month},?[ ](?:(?:de|del)[ ])?\d{{4}}|{month}[ ]\d{{1,2}}(?:st|nd|rd|th)?,?[ ]\d{{4}})")


# Rows are (code, pattern, check). These have a label or a shape of their own, so they go before the loose Spanish ones.
FIRST = (
    ("reference:supply", r"ES[ ]?\d{4}[ ]?\d{4}[ ]?\d{4}[ ]?\d{4}[ ]?[A-Z]{2}(?:[ ]?\d[FPCRXYZ])?", None),
    ("passport:mrz", r"(?=[A-Z0-9<]*<<)[PIACV][A-Z0-9<][A-Z<]{3}[A-Z0-9<]{25,39}(?:[ ]*\r?\n[A-Z0-9<]{30,44}){0,2}", None),
    ("passport:number", labelled(r"pasaporte|passport|passeport|passaporto|passaporte|passaport|reisepass|pasaportea",
                                 r"[A-Z]{1,3}[ -]?\d{6,8}|(?=[A-Z0-9]*\d[A-Z0-9]*\d)[A-Z0-9]{7,10}"), None),
    ("license:any", labelled(r"(?:permiso|carn[eé]t?|licencia)[ ]de[ ]condu[cz]ir|driv(?:ing|er['’]?s?)[ ]licen[cs]e|permis[ ]de[ ]condui(?:re|r)|"
                             r"patente[ ]di[ ]guida|führerschein|carta[ ]de[ ]condução|CNH", CODE), None),
    ("id:la", r"[A-Z][AEIOUX][A-Z]{2}\d{6}[HMX][A-Z]{5}[A-Z0-9]\d", has_birth_date),
    ("id:la", r"[A-ZÑ][AEIOUX][A-ZÑ]{2}\d{6}[A-Z0-9]{3}", has_birth_date),
    ("id:la", r"2[0-7]-?\d{8}-?\d", is_cuit),
    ("id:la", r"\d{1,2}\.\d{3}\.\d{3}-[\dKk]", is_rut),
    ("id:la", rf"(?:(?i:c[ée]dula(?:[ ]de[ ](?:ciudadanía|identidad|extranjería))?|RU[TN]|CUI[TL]|carn[ée]t?[ ]de[ ]identidad){SIGN}|C\.?C\.?[ :.nNº°]{{1,5}})"
              r"(?P<value>\d{1,4}(?:\.\d{3}){2,3}(?:-[\dkK])?|\d{2}-\d{8}-\d|\d{6,11}(?:-[\dkK])?)", None),
    ("id:pt", r"\d{8}[ ]?\d[ ]?[A-Z]{2}\d", None),
    ("id:pt", r"\d{3}\.\d{3}\.\d{3}-\d{2}", is_cpf),
    ("id:pt", labelled("CPF", r"\d{11}"), is_cpf),
    ("id:pt", labelled(r"NIF|n[.º°o]*[ ]?(?:de[ ])?contribuinte|contribuinte", r"[1235689]\d{2}[ .]?\d{3}[ .]?\d{3}"), is_pt_nif),
    ("id:pt", labelled(r"cartão[ ]de[ ]cidadão|bilhete[ ]de[ ]identidade", r"\d{7,8}(?:[ -]?\d)?"), None),
    ("id:fr", r"\d{2}\.\d{2}\.\d{2}-\d{3}\.\d{2}", is_be_number),
    ("id:fr", labelled(r"carte[ ](?:nationale[ ])?d['’]identité|CNI|titre[ ]de[ ]séjour|registre[ ]national", r"(?=[A-Z]*\d)[A-Z0-9]{9,12}|\d{11}"), None),
    ("id:fr", labelled(r"(?:numéro|n°)[ ]fiscal|SPI", r"[0-3]\d[ ]?\d{2}[ ]?\d{3}[ ]?\d{3}[ ]?\d{3}"), None),
    ("id:it", r"[A-Z]{6}\d{2}[A-EHLMPRST]\d{2}[A-Z]\d{3}[A-Z]", None),
    ("id:it", labelled(r"carta[ ]d['’]identità|C\.I\.", r"[A-Z]{2}[ ]?\d{5}[ ]?[A-Z]{2}|[A-Z]{2}[ ]?\d{7}"), None),
    ("id:de", labelled(r"personalausweis(?:nummer)?|ausweis(?:nummer)?", r"(?=[A-Z]*\d)[A-Z0-9]{9,10}"), None),
    ("id:de", labelled(r"steuer-?id(?:entifikationsnummer)?|steuerliche[ ]identifikationsnummer|steuer(?:nummer|-?nr\.?)|IdNr\.?",
                       r"\d{2}[ ]?\d{3}[ ]?\d{3}[ ]?\d{3}|\d{2,3}/\d{3}/\d{4,5}"), None),
    ("id:eu", labelled(r"BSN|burgerservicenummer", r"\d{3}[ .]?\d{2}[ .]?\d{4}|\d{4}\.\d{2}\.\d{3}"), None),
    ("id:eu", labelled(r"PESEL|OIB", r"\d{11}"), None),
    ("id:eu", labelled(r"CNP|cod[ ]numeric[ ]personal|EGN|ЕГН|JMBG", r"\d{10}|\d{13}"), None),
    ("id:eu", labelled(r"personnummer|CPR(?:-n(?:umme)?r\.?)?|henkilötunnus|HETU|rodné[ ]číslo|fødselsnummer",
                       r"\d{6}(?:\d{2})?[ +A/-]?\d{3,5}[0-9A-Y]?"), None),
    ("id:xx", labelled(r"C\.?N?\.?I\.?[NE]\.?", r"[A-Z]{1,2}[ ]?\d{5,6}"), None),
    ("id:xx", r"[1-8]\d{5}(?:19|20)\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])\d{3}[\dX]", is_cn_id),
    ("id:xx", labelled(r"aadhaar", r"\d{4}[ ]?\d{4}[ ]?\d{4}"), None),
    ("id:xx", labelled(r"PAN", r"[A-Z]{5}\d{4}[A-Z]"), None),
    ("social:fr", r"[12][ ]?\d{2}[ ]?\d{2}[ ]?(?:\d{2}|2[AB])[ ]?\d{3}[ ]?\d{3}[ ]?\d{2}", is_nir),
    ("social:de", r"756\.\d{4}\.\d{4}\.\d{2}", is_ahv),
    ("social:de", labelled(r"(?:renten|sozial)(?:versicherungs)?-?(?:nummer|nr\.?)|RVNR|SV-?(?:nummer|nr\.?)",
                           r"\d{2}[ ]?\d{6}[ ]?[A-Z][ ]?\d{3}|\d{4}[ ]?\d{6}"), None),
    ("social:gb", r"[A-CEGHJ-PR-TW-Z][A-CEGHJ-NPR-TW-Z][ ]?\d{2}[ ]?\d{2}[ ]?\d{2}[ ]?[A-D]", None),
    ("social:gb", labelled(r"PPSN?", r"\d{7}[A-W][A-IW]?"), None),
    ("social:us", r"(?!000|666|9)\d{3}-(?!00)\d{2}-(?!0000)\d{4}", None),
    ("social:us", labelled(r"SSN|social[ ]security(?:[ ](?:number|no\.?))?", r"\d{3}[ -]?\d{2}[ -]?\d{4}"), None),
    ("social:us", labelled(r"SIN|social[ ]insurance(?:[ ](?:number|no\.?))?", r"\d{3}[ -]?\d{3}[ -]?\d{3}"), None),
    ("social:pt", labelled(r"NISS|PIS(?:/PASEP)?|NIT", r"\d{11}|\d{3}\.\d{5}\.\d{2}-\d"), None),
    ("social:la", labelled(r"NSS|IMSS|CUSS", r"\d{11}|\d{2}-\d{2}-\d{2}-\d{4}-\d"), None),
    ("health:record", labelled(r"historia[ ]clínica|història[ ]clínica|N\.?H\.?C\.?|n[.ºo°]*[ ]de[ ]paciente|medical[ ]record|MRN|patient[ ]id|dossier[ ]médical|cartella[ ]clinica",
                               CODE), None),
    ("health:card", r"[A-Z]{4}[ ]?[01][ ]?\d{6}[ ]?\d{2}[ ]?\d", None),
    ("health:card", labelled(r"CIP(?:A|-SNS)?|SIP|TSI|NUHSA|CITE|tarjeta[ ]sanitaria|NHS|carte[ ]vitale|tessera[ ]sanitaria|medicare|krankenversicherten-?n(?:umme)?r\.?",
                             r"[A-Z]{2,4}[ ]?\d{6,14}|[A-Z]\d{9}|\d{3}[ ]\d{3}[ ]\d{4}|\d{6,20}"), None),
    ("company:vat", r"(?:ATU\d{8}|BE[ ]?[01]\d{3}\.?\d{3}\.?\d{3}|BG\d{9,10}|CY\d{8}[A-Z]|CZ\d{8,10}|DE[ ]?\d{3}[ ]?\d{3}[ ]?\d{3}|DK[ ]?\d{8}|EE\d{9}|EL\d{9}|"
                    r"ES[ -]?(?:[A-Z]\d{7}[A-Z0-9]|\d{8}[A-Z])|FI\d{8}|FR[ ]?[A-Z0-9]{2}[ ]?\d{3}[ ]?\d{3}[ ]?\d{3}|(?:GB|XI)[ ]?\d{3}[ ]?\d{4}[ ]?\d{2}|HR\d{11}|HU\d{8}|"
                    r"IE\d[A-Z0-9]\d{5}[A-Z]{1,2}|IT[ ]?\d{11}|LT(?:\d{9}|\d{12})|LU\d{8}|LV\d{11}|MT\d{8}|NL\d{9}B\d{2}|PL\d{10}|PT[ ]?\d{9}|"
                    r"RO\d{6,10}|SE\d{12}|SI\d{8}|SK\d{10}|CHE-?\d{3}\.\d{3}\.\d{3})", None),
    ("company:pt", r"\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}", is_cnpj),
    ("company:pt", labelled(r"NIPC|CNPJ", r"\d{3}[ .]?\d{3}[ .]?\d{3}|\d{14}"), None),
    ("company:la", r"3[034]-?\d{8}-?\d", is_cuit),
    ("company:la", labelled(r"RUC", r"\d{10,13}"), None),
    ("company:la", labelled(r"NIT", r"\d{3}\.?\d{3}\.?\d{3}(?:[ ]?-[ ]?\d)?"), None),
    ("company:la", labelled(r"R\.?F\.?C\.?", r"[A-ZÑ&]{3}[ -]?\d{6}[ -]?[A-Z0-9]{3}"), has_birth_date),
    ("company:fr", labelled(r"SIREN|SIRET|RCS(?:[ ][A-ZÀ-Þa-zß-ÿ-]+)?(?:[ ]B)?", r"\d{3}[ ]?\d{3}[ ]?\d{3}(?:[ ]?\d{5})?"), None),
    ("company:it", labelled(r"P\.?[ ]?IVA|partita[ ]IVA", r"\d{11}"), None),
    ("company:de", labelled(r"HR[AB]|Firmenbuchnummer|FN", r"\d{3,6}(?:[ ]?[a-zA-Z])?"), None),
    ("company:en", labelled(r"(?:registered[ ])?company[ ](?:registration[ ])?(?:number|no\.?|reg\.?)|registered[ ](?:in[ ]\w+[ ](?:and[ ]\w+[ ])?)?(?:number|no\.?)|CRN",
                            r"[A-Z]{2}\d{6}|\d{6,8}"), None),
    ("company:en", labelled(r"F?EIN|(?:federal[ ])?tax[ ]ID|employer[ ]identification", r"\d{2}-?\d{7}"), None),
    ("iban:bic", labelled(r"BIC(?:[ ]?/[ ]?SWIFT)?|SWIFT(?:[ ]?/[ ]?BIC)?(?:[ ]code)?", r"[A-Z]{6}[A-Z0-9]{2}(?:[A-Z0-9]{3})?"), None),
    ("iban:crypto", r"0x[0-9a-fA-F]{40}|bc1[02-9ac-hj-np-z]{25,60}", None),
    ("iban:crypto", labelled(r"bitcoin|BTC|wallet", r"[13][1-9A-HJ-NP-Za-km-z]{25,34}"), None),
    ("cadastral:registry", labelled(r"C\.?R\.?U\.?|IDUFIR(?:/CRU)?|CRU/IDUFIR|código[ ]registral[ ]único", r"\d{14}|\d{5}[ ]?\d{9}"), None),
    ("cadastral:registry", labelled(r"finca(?:[ ]registral)?", r"\d{1,3}(?:\.\d{3})+|\d{3,6}(?:/\w{1,5})?"), None),
    ("cadastral:registry", r"(?i:tomo)[ ][\d.]+,?[ ](?i:libro)[ ][\d.]+(?:[ ]de[ ]\w+)?,?[ ](?i:folio)[ ]\d+", None),
    ("plate:vin", labelled(r"(?:n[.ºo°]*[ ]de[ ])?bastidor|VIN|chassis|châssis|telaio|fahrgestellnummer|FIN", r"[A-HJ-NPR-Z0-9]{17}"), None),
    ("reference:case", labelled(r"N\.?I\.?G\.?", r"\d[\d ./-]{14,25}\d"), None),
    ("reference:case", labelled(r"expedientes?|expte\.?|exp\.|dossier|case|aktenzeichen|az\.|autos|(?:procedimiento|juicio|diligencias|ejecución)(?:[ ][a-zíó]+){0,3}|"
                                r"registro[ ]de[ ]entrada|[ns]/ref\.?", r"\d{1,7}/\d{2,4}(?:-\w{1,5})?|(?=[A-Z0-9./-]*\d{3})[A-Z0-9][A-Z0-9./-]{3,28}[A-Z0-9]"), None),
    ("reference:notary", labelled(r"protocolo", r"\d{1,3}\.\d{3}|\d{2,5}"), None),
    ("reference:policy", labelled(r"póliza(?:[ ]de[ ]seguro)?|pòlissa|policy|siniestro|polizza|police", r"(?=(?:[A-Z./-]*\d){5})" + CODE), None),
    ("reference:member", labelled(r"colegiad[oa]|(?:n[.ºo°]*|número)[ ]de[ ]colegiad[oa]|col\.|col·legiat", r"\d{1,3}\.\d{3}|\d{3,9}"), None),
    ("secret:key", r"(?:sk|pk|rk)[-_][A-Za-z0-9_-]{16,}|gh[pousr]_\w{30,}|github_pat_\w{30,}|AKIA[0-9A-Z]{16}|AIza[\w-]{35}|xox[abpr]-[\w-]{10,}|"
                   r"nvapi-[\w-]{20,}|eyJ[\w-]{8,}\.[\w-]{8,}\.[\w-]{8,}", None),
    ("secret:csv", rf"(?i:código[ ](?:seguro[ ])?(?:electrónico[ ])?de[ ]verificación|codi[ ]segur[ ]de[ ]verificació|C\.?S\.?V\.?)(?:[ ]?\([^)\r\n]{{1,20}}\))?{SIGN}"
                   r"(?P<value>(?=[\w-]*\d)[A-Za-z0-9][\w-]{7,63})", None),
    ("secret:password", r"(?i:contraseña|contrasenya|clave(?:[ ]de[ ]acceso)?|password|passwd|pwd|mot[ ]de[ ]passe|passwort|kennwort|senha|PIN|PUK)[ ]?[:=][ ]*"
                        r"(?P<value>[^\s]{3,63}[^\s.,;)])", None),
    ("card:security", labelled(r"CVV2?|CVC2?", r"\d{3,4}"), None),
    ("card:security", r"(?i:caducidad|válida[ ]hasta|valid[ ]thru|expiry(?:[ ]date)?|gültig[ ]bis|scadenza)[ :]{1,3}(?P<value>(?:0[1-9]|1[0-2])/\d{2}(?:\d{2})?)", None),
    ("online:mac", r"(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}|(?:[0-9A-F]{2}-){5}[0-9A-F]{2}", None),
    ("online:ip", r"(?<!\d\.)(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)(?!\.?\d)", is_ip),
    ("online:ip", r"(?:[0-9A-Fa-f]{1,4}:){7}[0-9A-Fa-f]{1,4}|(?:[0-9A-Fa-f]{1,4}:){1,6}(?::[0-9A-Fa-f]{1,4}){2,6}|(?:[0-9A-Fa-f]{1,4}:){2,6}:[0-9A-Fa-f]{1,4}", None),
    ("online:user", r"(?i:(?:https?://)?(?:[a-z]{2,3}\.)?(?:linkedin|facebook|instagram|twitter|tiktok|x)\.com/)[\w./@-]*[\w/]", None),
    ("online:user", r"@[A-Za-z][\w.]{2,28}\w", None),
    ("online:user", r"(?i:usuario|user(?:[ ]?name)?|login|utilisateur|benutzername|instagram|twitter|facebook|linkedin|tiktok|telegram|skype)[ ]?:[ ]*(?P<value>[\w.@-]{2,40}\w)", None),
    ("address:coordinates", r"[+-]?\d{1,2}\.\d{4,},[ ]?[+-]?\d{1,3}\.\d{4,}", None),
    ("address:coordinates", r"\d{1,2}°[ ]?\d{1,2}['′’][ ]?\d{1,2}(?:[.,]\d+)?(?:[\"″”]|'')[ ]?[NS][ ,;]{0,3}\d{1,3}°[ ]?\d{1,2}['′’][ ]?\d{1,2}(?:[.,]\d+)?(?:[\"″”]|'')[ ]?[EWO]", None),
    ("address:coordinates", r"X[ :=]{1,3}\d{6}(?:[.,]\d+)?(?:[ ]?m)?[ ;,]{1,3}Y[ :=]{1,3}\d{7}(?:[.,]\d+)?", None),
    *((f"birth:{code}", _birth(code), None) for code in _BIRTH),
    ("health:blood", r"(?i:(?:grupo|grup)[ ]sangu[ií]n[ei]o?|blood[ ](?:type|group)|groupe[ ]sanguin|gruppo[ ]sanguigno|blutgruppe)[ :]{1,3}"
                     r"(?P<value>(?:AB|A|B|O|0)[ ]?(?:(?i:Rh)[ ]?)?(?:[+−-]|(?i:positiv[oe]?|negativ[oe]?))?)", None),
    ("health:disability", r"(?i:(?:grado|grau)(?:[ ]\w+)?[ ]de[ ](?:discapacidad|minusvalía|dependencia|incapacidad|discapacitat))[^\n.;\d]{0,25}?[ :](?P<value>\d{1,3}(?:[.,]\d+)?[ ]?%|I{1,3}(?!\w))", None),
)

# Loose shapes. They only get what no other pattern wanted.
LAST = (
    ("id:la", labelled(r"D\.?N\.?I\.?", r"\d{7,8}|\d{1,2}\.\d{3}\.\d{3}"), None),
    ("phone:label", r"\([2-9]\d{2}\)[ ]?[2-9]\d{2}-\d{4}", None),
    ("phone:label", r"(?i:t[ée]l(?:[ée]fono|ephone|éphone|efon|efono|efone)?|telf|tlfn?o?|phone|mobile|mobil|móvil|cell(?:ulare)?|celular|portable|handy|telemóvel|whatsapp|fax)"
                    r"\.?(?:[ ](?:number|no\.?))?[ :]{1,3}(?P<value>\(?\d[\d ()./-]{5,16}\d)", has_enough_digits),
    ("iban:account", labelled(r"(?:n[.ºo°]*[ ]de[ ])?cuenta(?:[ ](?:bancaria|corriente|de[ ]ahorro))?|(?:bank[ ])?account|konto(?:nummer)?|conto(?:[ ]corrente)?|"
                              r"conta(?:[ ]corrente)?|compte(?:[ ]bancaire)?|CLABE|CBU|CVU|NIB|routing|ABA|sort[ ]code|BLZ|bankleitzahl",
                              r"\d{2}-\d{2}-\d{2}|\d[\d -]{4,28}\d(?![.,]\d)"), has_enough_digits),
    ("plate:other", r"[A-HJ-NP-TV-Z]{2}-\d{3}-[A-HJ-NP-TV-Z]{2}", None),
    ("plate:other", labelled(r"matrícula|matricule|licen[cs]e[ ]plate|number[ ]plate|plate|vehicle[ ]registration|immatriculation|targa|kennzeichen|placas?|patente",
                             r"(?=[A-ZÄÖÜ -]{0,8}\d)[A-ZÄÖÜ0-9]{1,3}[ -]?[A-Z0-9]{2,4}(?:[ -]?[A-Z0-9]{1,4})?"), None),
    ("money:any", r"(?:€|£|\$|US\$|EUR|USD)[ ]?\d+(?:[., ]\d{3})*(?:[.,]\d{1,2})?|\d+(?:[. ,]\d{3})*(?:[.,]\d{1,2})?[ ]?(?:€|£|\$|(?i:euros?|EUR|USD|dólares|libras|GBP|CHF|pesetas|pesos|reais))", None),
    ("reference:invoice", labelled(r"factura|invoice|facture|fattura|rechnung|pedido|albarán|contrato|contract", CODE), None),
    ("online:web", r"(?i:https?://|www\.)[^\s<>()\"]+[\w/]", None),
)

_REST_OF_LINE = r"[^\r\n]{2,160}?)(?=[ ]*(?:[.;](?:\s|\Z)|\r|\n|\Z))"
_PLACE_NAME = rf"{_WORD}(?:[ -](?:(?:de|del|la|las|los|el|da|do|di|le|sur)[ ]){{0,2}}{_WORD}){{0,3}}(?:[ ]\({_WORD}\))?"
# Free text after a label. They come last so that a name inside them still counts as a name.
TEXT = (
    ("personal:nationality", r"(?i:nacionalidad|nacionalitat|nacionalidade|nationality|citizenship|nationalité|nazionalità|cittadinanza|staatsangehörigkeit)[ ]?:?[ ]*(?P<value>[^\W\d_]{4,})", None),
    ("personal:birthplace", rf"(?i:lugar[ ]de[ ]nacimiento|natural[ ]de|nacid[oa][ ]en|place[ ]of[ ]birth|born[ ]in|lieu[ ]de[ ]naissance|née?[ ]à|luogo[ ]di[ ]nascita|nat[oa][ ]a|geburtsort|"
                            rf"geboren[ ]in|naturalidade|nascid[oa][ ]em|lloc[ ]de[ ]naixement|nascu(?:t|da)[ ]a)[ ]?:?[ ]*(?P<value>{_PLACE_NAME})", None),
    ("personal:status", r"(?i:estado[ ]civil|estat[ ]civil|marital[ ]status|état[ ]civil|situation[ ]familiale|stato[ ]civile|familienstand)[ ]?:?[ ]*(?P<value>[^\W\d_]{4,}(?:/a)?)", None),
    ("personal:status", r"(?i:sexo|género|sexe|sex|gender|sesso|geschlecht)[ ]?:[ ]*(?P<value>[^\W\d_]+)", None),
    ("personal:parents", rf"(?i:hij[oa][ ]de|fill[a]?[ ]de|son[ ]of|daughter[ ]of|fils[ ]de|fille[ ]de|figli[oa][ ]di|filh[oa][ ]de)[ ](?:D\.[ ]|Dña\.[ ])?(?P<value>{_WORD}(?:[ ](?:(?:y|i|e|et|and|de|da|di)[ ])*{_WORD}){{0,5}})", None),
    ("personal:parents", rf"(?i:nombre[ ](?:del[ ]padre|de[ ]la[ ]madre)|(?:father|mother)['’]s[ ]name|nom[ ](?:du[ ]père|de[ ]la[ ]mère))[ ]?:[ ]*(?P<value>{_WORD}(?:[ ]{_WORD}){{0,3}})", None),
    ("personal:belief", r"(?i:religión|confesión(?:[ ]religiosa)?|creencias|ideología|afiliación[ ](?:sindical|política)|sindicato|orientación[ ]sexual|origen[ ](?:étnico|racial)|"
                        r"religion|trade[ ]union|political[ ]party|sexual[ ]orientation|ethnic(?:ity|[ ]origin)|race)[ ]?:[ ]*(?P<value>" + _REST_OF_LINE, None),
    ("health:condition", r"(?i:diagnóstico(?:[ ](?:principal|médico|clínico))?|diagnosis|diagnostic|diagnosi|diagnose|alergias?|allergies|allergien|medicación(?:[ ]habitual)?|medication|"
                         r"tratamiento[ ]médico|antecedentes[ ](?:médicos|clínicos|patológicos)|enfermedad(?:es)?|medical[ ]history|motivo[ ]de[ ](?:la[ ])?baja)[ ]?:[ ]*(?P<value>" + _REST_OF_LINE, None),
)
