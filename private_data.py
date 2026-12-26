"""Recognize names, addresses, identity numbers, accounts, and contact details in plain text."""

from dataclasses import dataclass
import re
import unicodedata

from private_data_catalog import codes_of
from private_data_world import FIRST, LAST, SIGN, TEXT


IBAN_LENGTHS = {
    "AD": 24, "AE": 23, "AT": 20, "BE": 16, "BG": 22, "BR": 29, "CH": 21, "CY": 28, "CZ": 24, "DE": 22, "DK": 18, "EE": 20,
    "FI": 18, "FR": 27, "GB": 22, "GR": 27, "HR": 21, "HU": 28, "IE": 22, "IS": 26, "IT": 27, "LI": 21, "LT": 20, "LU": 20,
    "LV": 21, "MA": 28, "MC": 27, "MT": 31, "NL": 18, "NO": 15, "PL": 28, "PT": 25, "RO": 24, "SE": 24, "SI": 19, "SK": 24,
    "TR": 26, "UA": 29,
}
_GAP = r"[ \u00a0\r\n-]{0,3}"
_IBAN = "|".join(rf"{country}\d{{2}}(?:{_GAP}[A-Z0-9*•]){{{length - 4}}}" for country, length in IBAN_LENGTHS.items())
_IBAN_ES = rf"ES\d{{2}}(?:{_GAP}[A-Z0-9*•]){{20}}"


@dataclass(frozen=True)
class Finding:
    kind: str
    start: int
    end: int
    code: str = ""  # Variant of the catalog. Empty when the text was given.


def digits(text):
    return "".join(char for char in text if char.isdigit())


def is_card(text):
    number = digits(text)
    if not 13 <= len(number) <= 19 or len(set(number)) == 1:
        return False
    doubled = (int(digit) * (1 + position % 2) for position, digit in enumerate(reversed(number)))
    return sum(value - 9 if value > 9 else value for value in doubled) % 10 == 0


def is_social_security(text):
    number = digits(text)
    province, serial, control = number[:2], int(number[2:10]), int(number[10:])
    base = int(province) * 10_000_000 + serial if serial < 10_000_000 else int(province + number[2:10])
    return base % 97 == control


# Common first names in Spain. They only need to cover names written without "D.", "Sra." and so on.
FIRST_NAMES = """
Aarón Abel Abraham Adela Adolfo Adrián Adriana Agustín Agustina Aina Ainara Ainhoa Aitana Aitor Alba Albert Alberto
Alejandra Alejandro Alejo Álex Alexandra Alfonso Alfredo Alicia Almudena Alonso Álvaro Amalia Amanda Amparo Ana Anabel
Andrea Andreu Andrés Ángel Ángela Ángeles Àngels Anna Antoni Antonia Antonio Araceli Ariadna Arnau Arturo Asunción
Aurelio Aurora Bárbara Bartolomé Beatriz Begoña Belén Benito Benjamín Bernardo Berta Blanca Borja Bruno Carla Carles
Carlos Carlota Carme Carmen Carolina Catalina Cayetano Cecilia Celia César Clara Claudia Concepción Consuelo Cristian
Cristina Cristóbal Dafne Damián Daniel Daniela David Desirée Diana Diego Dolores Domingo Eduardo Elena Elías Elisa
Eloy Elsa Elvira Emilia Emilio Encarnación Enric Enrique Ernesto Esperanza Esteban Estefanía Ester Esther Eugenia
Eugenio Eulalia Eusebio Eva Fátima Federico Felipe Félix Fermín Fernanda Fernando Ferran Fidel Florencio Francesc
Francisca Francisco Gabriel Gabriela Gema Gemma Gerardo Germán Gloria Gonzalo Gregorio Guadalupe Guillem Guillermo
Gustavo Héctor Helena Hugo Ignacio Ignasi Iker Inés Inmaculada Irene Iria Isaac Isabel Isidro Ismael Iván Jacinto
Jacobo Jaime Jaume Javier Jerónimo Jesús Jimena Joan Joaquín Joaquina Jon Jordi Jorge José Josefa Josefina Josep Juan
Juana Judit Judith Julia Julián Julio Justo Laia Lara Laura Leandro Leire Leonor Leticia Lidia Lola Lorena Lorenzo
Lourdes Lucas Lucía Luis Luisa Lluís Magdalena Manuel Manuela Mar Marc Marcelino Marcos Margarita María Mariano Marina
Mario Marisa Marta Martín Mateo Matías Matilde Mauricio Maximiliano Mercedes Mercè Miguel Miquel Milagros Mireia Miriam
Mónica Montserrat Nadia Natalia Nerea Nicolás Nieves Noelia Noemí Nuria Olga Óliver Omar Óscar Pablo Paloma Paola
Pascual Patricia Patricio Pau Paula Paulino Pedro Pere Pilar Purificación Rafael Rafaela Ramiro Ramón Raquel Raúl
Rebeca Remedios Ricardo Rita Roberto Rocío Rodrigo Rogelio Román Rosa Rosalía Rosario Rubén Ruth Salvador Samuel Sandra
Santiago Santos Sara Saúl Sebastián Sergi Sergio Silvia Simón Sofía Sonia Susana Tamara Teodoro Teresa Tomás Trinidad
Txema Unai Valentín Valentina Valeria Verónica Vicent Vicenta Vicente Víctor Victoria Virginia Xavier Yolanda Zoe
Adoración Alexia Amador Amelia Ámbar Anastasia Anselmo Ascensión Azucena Baltasar Bernarda Blas Brígida Calixto Camila
Camilo Candela Cándido Casimiro Celestino Cipriano Claudio Clemente Constantino Cosme Custodia Débora Demetrio Dionisio
Edmundo Edurne Efrén Eladio Eleuterio Emma Erika Esmeralda Eustaquio Evaristo Fabián Fabiola Faustino Feliciano Felisa Fernán
Flora Florentina Francesca Fulgencio Gala Genoveva Gerard Herminia Hilario Hipólito Honorio Humberto Imanol
Indalecio Isabela Isaías Isidoro Itziar Jennifer Jéssica Jonathan Josefina Karina Kevin Koldo Leocadia Leopoldo Lina
Luciano Lucrecia Macarena Maite Marcela Marcelo Marcial Maribel Martina Mauro Máximo Melisa Micaela Miren Modesto Moisés
Narciso Natividad Nazaret Norberto Octavio Odón Olivia Oriol Paulina Petra Plácido Primitivo Quique Quintín Ramona
Rodolfo Roger Rufino Sabina Saturnino Serafín Silvestre Silvio Soledad Tatiana Telmo Teófilo Tobías
Ulises Úrsula Valeriano Ventura Vicenç Violeta Wenceslao Ximo Yago Yaiza Yasmina Zacarías Zaira Zulema
Mohamed Mohammed Muhammad Ahmed Ahmad Fatima Youssef Yusuf Hassan Hussein Ibrahim Karim Khadija Ikram Omar Rachid Said
Samir Abdel Abdul Abdelkader Aicha Amina Hamza Hicham Jamal Leila Malika Mustafa Naima Nadia Salma Zineb Fatoumata Mamadou
Ion Andrei Alexandru Alina Cristian Elena Florin Gheorghe Ioana Ionela Marius Mihai Mihaela Nicoleta Radu Stefan Vasile
Olena Oleksandr Olha Svitlana Tetiana Volodymyr Yuliia Iryna Natalia Irina Ivan Dmitri Sergey Vladimir Boris Igor
Giulia Giuseppe Giovanni Francesco Marco Matteo Paolo Luca Chiara Pierre Jean Michel Philippe Françoise Nathalie Hans
Klaus Jürgen Wolfgang Peter Paul Elisabeth Elizabeth John James David Michael Robert William Mary Thomas Richard Charles
George Edward Susan Sarah Margaret Karen Emily Wei João Paulo Rui Luiz Thiago
""".split()
# Common surnames that are not also ordinary words. They give away names whose first name is not in the list.
SURNAMES = """
García González Rodríguez Fernández López Martínez Sánchez Pérez Gómez Martín Jiménez Ruiz Hernández Díaz Álvarez Muñoz
Romero Gutiérrez Navarro Domínguez Vázquez Ramírez Gil Serrano Molina Suárez Ortega Ortiz Marín Sanz Núñez Medina Garrido
Cortés Lozano Guerrero Méndez Vidal Vega Fuentes Herrera Peña Aguilar Márquez Cabrera Calvo Gallego Vicente Reyes Carrasco
Giménez Velasco Montero Benítez Arias Ferrer Durán Carmona Ibáñez Pascual Bermúdez Vargas Moya Soler Esteban Parra Bravo
Gallardo Rojas Espinosa Segura Ávila Soto Rivas Silva Arroyo Rubio Morales Delgado Castro Ramos Santana Sáez Redondo Merino
Lorenzo Pastor Sáenz Izquierdo Barrera Rivero Guillén Galán Trujillo Vila Beltrán Menéndez Mendoza Aranda Mora Peinado
Escudero Otero Valero Maldonado Ballesteros Quintana Contreras Lara Bernal Roldán Lázaro Miranda Rosales Tomé Mateos Cuesta
Villanueva Robles Pardo Casado Bueno Alonso Crespo Santiago Vera Andreu Heredia Marcos Cano Prieto Moreno Popescu Ionescu
Agulló Sempere Coves Botella Brotons Antón Quiles Maciá Alarcón Belmonte Esclapez Pomares Boix Ripoll Payá Llorens Puig
""".split()
# Words that are also common in headings only count as surnames after a first name.
_ORDINARY = set("Vega Fuentes Peña Reyes Parra Rojas Silva Barrera Vila Mora Cuesta Robles Pardo Casado Bueno Calvo Rubio "
                "Arroyo Bravo Gallego Vicente Santiago Marcos Pastor Lorenzo Pascual Esteban Redondo Izquierdo Segura "
                "Villanueva Rosales Moreno Castro Ramos Quintana Aguilar Aranda Medina Ávila Guerrero Trujillo".split())
_ACCENTS = {"a": "aáà", "e": "eéè", "i": "iíï", "o": "oóò", "u": "uúü"}
_STOP = (
    "calle|avenida|avda|plaza|paseo|camino|carretera|carrer|don|doña|dña|sr|sra|dni|nif|nie|cif|iban|domicilio|correo|"
    "tel|teléfono|telf|email|fecha|asunto|fdo|firmado|notario|registro|código|colegiad[oa]|letrad[oa]|abogad[oa]|"
    "parte|titular(?:es)?|en|el|la|los|las|se|por|para|con|que|del?|su|sus|al|y|artículo|ley|españa|ayer|hoy|según|señor|señora|"
    "apellidos?|nombre|nº|núm|número|página|datos|firma|comunidad|propietarios|sociedad|ayuntamiento|tribunal|juzgado|audiencia|"
    "ministerio|colegio|consejo|seguridad|social|civil|técnic[oa]|municipal|general|provincial|superior|oficial|propiedad|"
    "dirección|localidad|provincia|municipio|población|pasaporte|expediente|referencia|importe|total|memoria|proyecto|"
    "tenant|landlord|buyer|seller|witness|signature|signed|date|address|telephone|email"
)
_GAP_LINE = r"(?:[ \u00a0]+(?:\r?\n[ \u00a0]*)?|\r?\n[ \u00a0]*)"
_SPACE = r"[ \u00a0]+"
_WORD = rf"(?!(?i:{_STOP})(?!\w))(?:[A-ZÀ-ÖØ-Þ][a-zß-öø-ÿ·'’]+(?:-[A-ZÀ-ÖØ-Þ][a-zß-öø-ÿ]+)?|[A-Z]['’][A-ZÀ-ÖØ-Þ][a-zß-öø-ÿ]+|[A-ZÀ-ÖØ-Þ][A-ZÀ-ÖØ-Þ·'’-]+)"


def _any_of(names, upper=(False, True)):
    """Match any of the names with or without accents, as written or in capitals."""
    options = set()
    for name in names:
        plain = "".join(char for char in unicodedata.normalize("NFD", name) if unicodedata.category(char) != "Mn" or char == "\u0303")
        plain = unicodedata.normalize("NFC", plain)
        for form in (plain.upper() if capitals else plain for capitals in upper):
            options.add("".join(f"[{_ACCENTS[char.lower()] if char.islower() else _ACCENTS[char.lower()].upper()}]"
                                if char.lower() in _ACCENTS else char for char in form))
    return "(?:" + "|".join(sorted(options, key=len, reverse=True)) + r")(?!\w)"


_FIRST = rf"(?:{_any_of(FIRST_NAMES)}|M\.?ª\.?)"
_FIRST_UPPER = _any_of(FIRST_NAMES, upper=(True,))
_SURNAME = _any_of(name for name in SURNAMES if name not in _ORDINARY)
# "Ortega y Gasset" is one person. "Pablo Oca y Rosa Prado" and "E. Oca y Prado Gil, Rosa" are two.
_ANOTHER = rf"(?:{_FIRST}|{_WORD}{_SPACE}{_WORD},{_SPACE}{_FIRST})".replace("{", "{{").replace("}", "}}")
_LINK = rf"(?:(?:(?i:de{{0}}las?|de{{0}}los|del|de)|El|Al|Ben|Van|Von|(?i:y|i)(?!{{0}}{_ANOTHER})){{0}})?"


def _tails(gap, low, high, word=_WORD):
    # A first name at the start of a line begins another person.
    after = rf"(?![ \u00a0]*\r?\n[ \u00a0]*{_FIRST})" if gap is _GAP_LINE else ""
    return rf"(?:{after}{gap}{_LINK.format(gap)}{word}){{{low},{high}}}"


# A name can wrap to the next line near its start. Further on, a new line is usually another field,
# unless punctuation follows the word, as in running text.
_WRAPPED = rf"(?:(?![ \u00a0]*\r?\n[ \u00a0]*{_FIRST}){_GAP_LINE}{_WORD}(?=[ ]?[,.;()]))?"
_INITIALS = r"(?:[ ]?[A-ZÀ-Þ]\.){0,2}"
_REST = _INITIALS + _tails(_GAP_LINE, 0, 2) + _tails(_SPACE, 0, 3) + _WRAPPED
_FULL = rf"(?:M\.?ª\.?|{_WORD}){_INITIALS}{_tails(_GAP_LINE, 1, 2)}{_tails(_SPACE, 0, 3)}{_WRAPPED}"
_GIVEN = rf"{_FIRST}(?:{_SPACE}(?:(?i:del?){_SPACE})?{_FIRST})?"
# "Prado Ruiz, Ana María", but not the end of one name and the start of the next in a list.
_SURNAMES_FIRST = rf"(?!{_FIRST})(?:{_SURNAME}|{_WORD}{_SPACE}{_LINK.format(_SPACE)}{_WORD})(?:{_SPACE}{_WORD})?,{_SPACE}{_GIVEN}(?!{_SPACE}[A-ZÀ-Þ][a-zß-ÿ])"
_TITLED = rf"(?:D\.?[ªa]\.?|D[ªa]\.?|D[ñn]a\.?|Dn?\.|[Dd]on|[Dd]oña|DON|DOÑA|Sra?\.|Sres\.|Srta\.|Dra?\.|[Ss]eñora?|Fdo\.?:?){_GAP_LINE}?(?P<value>{_WORD}{_REST})"
_LABEL = (r"(?i:nombre(?:[ ]y[ ]apellidos|[ ]completo)?|apellidos(?:[ ]y[ ]nombre|,[ ]nombre)?|titular(?:es)?|cotitular|pacientes?|clientes?|"
          r"arrendador(?:a|es)?|arrendatari[oa]s?|inquilin[oa]|propietari[oa]s?|comprador(?:a|es)?|vendedor(?:a|es)?|avalistas?|fiador(?:a|es)?|"
          r"trabajador(?:a|es)?|emplead[oa]|representantes?(?:[ ]legal(?:es)?)?|apoderad[oa]|destinatari[oa]s?|remitentes?|expedidor|solicitante|"
          r"interesad[oa]s?|demandantes?|demandad[oa]s?|denunciantes?|denunciad[oa]s?|testigos?|herederos?|beneficiari[oa]s?|asegurad[oa]|tomador|"
          r"promotor(?:a|es)?|autor(?:a|es)?|firmante|firmado|contacto|alumn[oa]|padre|madre|tutor(?:a|es)?|cónyuge|administrador(?:a|es)?|"
          r"president[ea]|secretari[oa]|arquitect[oa]|ingenier[oa]|abogad[oa]|letrad[oa]|procurador(?:a|es)?|notari[oa]|perit[oa]|médic[oa])")
_LABELLED = (rf"(?:{_LABEL}[ ]?:|(?i:firmado(?:[ ](?:digital|electrónica)mente)?[ ]por:?|atte\.?[:,]?|a[ ]la[ ]atención[ ]de:?|a/a:?|att\.?:?))"
             rf"[ \u00a0]*(?:\r?\n[ \u00a0]*)?(?P<value>{_SURNAMES_FIRST}|{_FULL})")
_ROLE = (rf"(?:arquitect[oa]|ingenier[oa]|aparejador|abogad[oa]|letrad[oa]|procurador|procuradora|notari[oa]|perit[oa]|médic[oa]|doctora?|"
         rf"administrador|administradora|president[ea]|secretari[oa]|testigo|hereder[oa]|vecin[oa]|hij[oa]|espos[oa]|viud[oa]){_SPACE}(?P<value>{_FULL})")
_KNOWN = rf"(?<!San )(?<!SAN )(?<!Santa )(?<!SANTA )(?<!El )(?!Santiago de Comp)(?P<value>{_FIRST}{_INITIALS}{_tails(_GAP_LINE, 1, 2)}{_tails(_SPACE, 0, 3)}{_WRAPPED})"
_BY_SURNAME = rf"(?P<value>(?:(?:[A-ZÀ-Þ]\.[ ]?){{1,3}}|{_WORD}{_SPACE}(?:{_WORD}{_SPACE})?){_SURNAME}{_tails(_SPACE, 0, 2)})"
# Certificates write the surnames first and in capitals: "PRADO RUIZ ANA MARIA".
_UPPER = rf"(?!(?i:{_STOP}|san|santa)(?!\w))[A-ZÀ-ÖØ-Þ][A-ZÀ-ÖØ-Þ·'’-]+"
_CERTIFICATE = rf"(?P<value>{_UPPER}(?:{_GAP_LINE}{_UPPER}){{0,3}}?,?{_GAP_LINE}{_FIRST_UPPER}(?:{_SPACE}{_UPPER}){{0,2}})"

_STREET = (r"(?:(?i:C/|C\.|(?:calle|cl|callejón|avda\.?|avenida|av\.?|plaza|pza\.?|plza\.?|pl\.|paseo|p\.?º|camino|cno\.?|carretera|ctra\.?|carrer|ronda|"
           r"rúa|rambla|bulevar|cuesta|travesía|trav\.|partida|pda\.?|ptda\.?|urbanización|urb\.?|polígono(?:[ ]industrial)?|pol\.(?:[ ]?ind\.)?|glorieta|"
           r"pasaje|vía|barrio)(?!\w)))")
_STREET_WORD = r"(?:[A-ZÀ-ÖØ-Þ][\wªº·'’-]*\.?)"
# The line can end anywhere inside the name, as in "Calle del\nAlmendro, 14". The number after it keeps this safe.
_STREET_NAME = (rf"(?:(?i:de{_GAP_LINE}las?|de{_GAP_LINE}los|del|dels|de|do|da|la|el|las|los|les){_GAP_LINE}){{0,2}}(?:{_STREET_WORD}|\d{{1,2}}[ºo]?{_GAP_LINE}de{_GAP_LINE}{_STREET_WORD})"
                rf"(?:{_GAP_LINE}(?:(?i:de{_GAP_LINE}las?|de{_GAP_LINE}los|del|de|y|i|la|el){_GAP_LINE})?{_STREET_WORD}){{0,5}}")
_NUMBER = (r"(?:(?i:s/n)|(?i:km\.?|kilómetro)[ ]?\d{1,3}(?:[.,]\d{1,3})?|(?i:parcela|nave|polígono)[ ]\d{1,4}|"
           r"(?:(?i:n\.?[ºo°]|no|núm\.?|número)[ .:]{0,2})?\d{1,4}(?:[ ]?(?i:bis))?)(?!\d)")
_FLOOR = (r"(?:[ ,\u00a0\r\n-]{1,4}(?:\d{1,2}[ ]?\.?[ºª°]|(?i:piso|planta|puerta|pta\.?|escalera|esc\.?|bloque|blq\.?|portal|bajo|ático|"
          r"entresuelo|local|parcela|nave|polígono)(?:[ ](?:\d{1,4}|[A-Z])(?!\w))?|(?i:dcha\.?|izda\.?|izq\.?|derecha|izquierda)|\d{1,2}[ ]?[A-Z](?!\w)|[A-Z](?!\w)))*")
_TOWN = rf"(?i:C\.?[ ]?P\.?[ :]*)?(?:0[1-9]|[1-4]\d|5[0-2])\d{{3}}[ ,\u00a0\r\n-]{{1,4}}{_WORD}(?:[ /-]{_LINK.format(_SPACE)}{_WORD}){{0,3}}(?:[ ]\({_WORD}\))?"
_ADDRESS = (rf"(?:{_STREET}[ ,\u00a0\r\n]{{0,4}}{_STREET_NAME}|(?i:gran[ ]vía)(?:[ ]{_STREET_NAME})?)"
            rf"[ ,\u00a0\r\n]{{0,4}}{_NUMBER}{_FLOOR}(?:[ ,.\u00a0\r\n-]{{1,4}}{_TOWN})?")

_MONTH = "(?i:enero|febrero|marzo|abril|mayo|junio|julio|agosto|sep?tiembre|octubre|noviembre|diciembre)"
_DATE = rf"(?:\d{{4}}-\d{{2}}-\d{{2}}|\d{{1,2}}[/.-]\d{{1,2}}[/.-]\d{{2,4}}|\d{{1,2}}\s+(?i:de)\s+{_MONTH}\s+(?i:del?)\s+\d{{4}})"
_PROVINCE = "(?:A|AB|AL|AV|B|BA|BI|BU|C|CA|CC|CE|CO|CR|CS|CU|GC|GE|GI|GR|GU|H|HU|IB|J|L|LE|LO|LU|M|MA|ML|MU|NA|O|OR|OU|P|PM|PO|S|SA|SE|SG|SO|SS|T|TE|TF|TO|V|VA|VI|Z|ZA)"

# Earlier rows win when two number patterns overlap. Identity numbers and IBAN skip their check digit
# on purpose: one with a typo or an OCR error still identifies a person.
NUMBERS = (
    *FIRST,
    ("email:any", r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", None),
    ("iban:es", rf"(?i:{_IBAN_ES})", None),
    ("iban:other", rf"(?i:{_IBAN})", None),
    ("iban:es", r"\d{4}[ -]\d{4}[ -]\d{2}[ -]\d{10}", None),
    ("cadastral:es", r"\d{7}[ ]?[A-Z]{2}[ ]?\d{4}[A-Z](?:[ ]?\d{4}[ ]?[A-Z]{2})?", None),
    ("cadastral:es", r"\d{5}[A-Z][ ]?\d{3}[ ]?\d{5}(?:[ ]?\d{4}[ ]?[A-Z]{2})?", None),
    ("card:number", r"\d(?:[ \u00a0-]?\d){12,18}", is_card),
    ("social:es", r"\d{2}[ /-]?\d{8}[ /-]?\d{2}", is_social_security),
    ("birth:es", rf"(?i:nacid[oa]s?(?!\w)[^\n.;\d]{{0,40}}?\s(?:el(?:\s+día)?)|(?:fecha|f\.?)(?:[ ]de)?[ ]nac(?:imiento|\.)?|nacimiento)[ .:\r\n]{{0,4}}(?P<value>{_DATE})", None),
    ("id:nie", r"[XYZ][ .\u00a0-]{0,3}\d(?:\.?\d{3}){2}[ .\u00a0-]{0,3}[A-Z]", None),
    ("id:dni", r"[KLM]\d{7}[A-Z]", None),
    ("id:dni", r"(?:\d{7,8}|\d{1,2}\.\d{3}\.\d{3}|\d{1,2}[ ]\d{3}[ ]\d{3})(?:[ \u00a0-]{0,3}[A-Z]|[a-z])", None),
    ("id:dni", rf"(?i:D\.?N\.?I\.?|N\.?I\.?F\.?|documento[ ]nacional[ ]de[ ]identidad){SIGN}(?P<value>\d{{7,8}}|\d{{1,2}}\.\d{{3}}\.\d{{3}})", None),
    ("company:es", r"[ABCDEFGHJNPQRSUVW][ \u00a0-]?(?:\d{7}|\d{2}\.\d{3}\.\d{2})[ \u00a0-]?[0-9A-J]", None),
    ("company:es", rf"(?i:C\.?I\.?F\.?){SIGN}(?P<value>[a-hjnp-suvw]\d{{7}}[0-9a-j])", None),
    ("phone:es", r"(?<!\d[.,])(?:\(?(?:\+|00)34\)?[ .-]?)?(?:[6-9]\d{2}[ ./-]?(?:\d{3}[ .-]?\d{3}|\d{2}[ .-]?\d{2}[ .-]?\d{2})|"
              r"[6-9]\d[ .-]\d{3}[ .-]?\d{2}[ .-]?\d{2}|\([89]\d\)[ ]?\d{3}[ .-]?\d{2}[ .-]?\d{2}|"
              r"\([89]\d{2}\)[ ]?(?:\d{3}[ .-]?\d{3}|\d{2}[ .-]?\d{2}[ .-]?\d{2})|[6-9](?:[ ]\d){8})(?![.,]?\d|[ ]?(?:€|euros))", None),
    ("phone:intl", r"(?:\+|00)\d{1,3}(?:[ .-]?\d){7,12}", None),
    ("plate:es", rf"{_PROVINCE}-\d{{4}}-[A-Z]{{1,2}}", None),
    ("plate:es", rf"(?i:matrícula)[ :]{{1,3}}(?P<value>{_PROVINCE}[ -]?\d{{4}}[ -]?[A-Z]{{1,2}})", None),
    ("plate:es", r"(?:[CEHPRSTV][ -])?\d{4}[ -]?[BCDFGHJKLMNPRSTVWXYZ]{3}", None),
    *LAST,
)


def _organization(forms):
    return rf"{_ORGANIZATION_WORD}(?:[ ](?:(?:de|del|la|y|e|&|and|und|et|da|do|di)[ ])*{_ORGANIZATION_WORD}){{0,5}},?[ ](?:{forms})"


def _person(titles, labels, names):
    """Names after a title ("Herr Weber"), after a label ("Nom : Dubois"), or starting with a common first name."""
    first = _any_of(names.split())
    more = rf"(?:[ ](?:[A-ZÀ-Þ]\.|{_LINK.format(' ')}(?:(?:dos|das|da|do|di|della|von der|zu|le|la)[ ])?{_WORD}))"
    return (rf"(?:{titles})[ ](?P<value>{_WORD}{more}{{0,3}})",
            rf"(?i:{labels})[ ]?:[ ]*(?:(?:{titles})[ ])?(?P<value>{_WORD}{more}{{0,4}})",
            rf"(?P<value>{first}{more}{{1,4}})")


_PEOPLE = {
    "person:ca": (r"Sra?\.|Srta\.|Senyora?|Señora?|Andrea|Jauna|(?i:signat[ ]per|asinado[ ]por):?", r"nom(?:[ ]i[ ]cognoms)?|cognoms(?:[ ]i[ ]nom)?|nome[ ]e[ ]apelidos|apelidos|izen-?abizenak|izena",
                  "Jordi Montserrat Oriol Pol Roser Neus Núria Joana Biel Aleix Gerard Meritxell Txomin Aritz Amaia Nekane Gorka Mikel Ander Uxía Xoán Antía Brais Breixo Xurxo Sabela"),
    "person:en": (r"Mr\.?|Mrs\.?|Ms\.?|Miss|Mx\.?|Dr\.?|Prof\.?|Sir|Lady|(?i:signed[ ]by):?", r"(?:full[ ]|first[ ]|last[ ]|family[ ])?name|surname|patient|tenant|landlord|employee|employer|buyer|seller|witness|attn|attention|prepared[ ]by",
                  "James John Robert Michael William David Richard Joseph Thomas Charles Christopher Matthew Anthony Mark Steven Andrew Joshua Kenneth George Edward Brian Ronald Timothy Jason Jeffrey Ryan Jacob Gary Nicholas Eric Stephen Justin Scott Brandon Benjamin Gregory Patrick Jack Oliver Harry Liam Noah Ethan Mary Patricia Jennifer Linda Elizabeth Barbara Susan Jessica Sarah Karen Nancy Lisa Margaret Betty Sandra Ashley Emily Donna Michelle Carol Amanda Melissa Deborah Stephanie Rebecca Laura Sharon Cynthia Kathleen Amy Angela Shirley Emma Olivia Charlotte Amelia Sophie Chloe Lucy Hannah Megan Siobhan Sean Aidan"),
    "person:fr": (r"M\.|Mme\.?|Mlle\.?|MM\.|Monsieur|Madame|Mademoiselle|Me|Maître|(?i:signé[ ]par):?", r"nom(?:[ ]et[ ]prénoms?|[ ]de[ ]famille)?|prénoms?|locataire|bailleur|salariée?|employeur|patiente?",
                  "Jean Pierre Michel André Philippe Alain Jacques Bernard Christophe Nicolas Laurent Frédéric Stéphane Sébastien Julien Thierry Olivier Guillaume Antoine Mathieu François Étienne Luc Hugues Marie Nathalie Isabelle Sylvie Catherine Françoise Monique Christine Valérie Sandrine Véronique Céline Aurélie Claire Camille Léa Manon Chloé Élodie Jacqueline Brigitte Hélène Geneviève Pauline"),
    "person:it": (r"Sig\.(?:ra|na)?|Signora?|Signorina|Dott\.(?:ssa)?|Avv\.|Ing\.|Arch\.|Geom\.|(?i:firmato[ ]da):?", r"nome(?:[ ]e[ ]cognome)?|cognome(?:[ ]e[ ]nome)?|paziente|locatore|conduttore|inquilino",
                  "Giuseppe Giovanni Antonio Mario Luigi Francesco Angelo Vincenzo Pietro Salvatore Carlo Franco Domenico Bruno Paolo Michele Giorgio Aldo Sergio Luciano Marco Andrea Matteo Lorenzo Alessandro Davide Stefano Simone Riccardo Giulia Francesca Chiara Federica Sara Martina Valentina Alessia Silvia Elisa Giovanna Rosa Angela Teresa Lucia Paola Giuseppina"),
    "person:de": (r"Herrn?|Frau|Hr\.|Fr\.|Dipl\.-Ing\.|(?i:unterzeichnet[ ]von):?", r"(?:vor-?[ ]?und[ ]nach|vor|nach|familien)?name|mieter(?:in)?|vermieter(?:in)?|patient(?:in)?|arbeitnehmer(?:in)?",
                  "Hans Peter Wolfgang Klaus Werner Manfred Uwe Jürgen Helmut Günter Dieter Gerhard Heinz Andreas Stefan Michael Thomas Matthias Markus Jens Sven Tobias Florian Sebastian Lukas Felix Maximilian Karl Friedrich Heinrich Ursula Renate Helga Monika Sabine Petra Ingrid Gisela Brigitte Heike Susanne Birgit Claudia Stefanie Katrin Anja Lena Hannah Lea Johanna"),
    "person:pt": (r"Sra?\.|Senhora?|Dona|D\.|Exm[oa]\.[ ]Sra?\.|Dra?\.|Eng\.º?|(?i:assinado[ ]por):?", r"nome(?:[ ]completo)?|apelidos?|sobrenome|inquilin[oa]|senhori[oa]|proprietári[oa]|requerente|paciente",
                  "João José António Manuel Francisco Luís Paulo Carlos Pedro Rui Nuno Tiago Miguel Ricardo Bruno Diogo Gonçalo Duarte Afonso Vasco Joaquim Fernando Jorge Luiz Thiago Felipe Gustavo Rafael Maria Ana Isabel Fernanda Teresa Joana Inês Beatriz Catarina Mariana Carolina Rita Sofia Margarida Helena Lurdes Conceição Fátima Juliana Larissa Camila"),
}
_PARTICLES = r"(?:(?:de|del|della|delle|dei|di|da|do|dos|das|du|des|la|le|les|e|et|y)[ ]|(?i:de[ ]l|l|d|dell)['’])"
_TOWN_WORDS = rf"{_WORD}(?:[ -](?:{_PARTICLES}){{0,2}}{_WORD}){{0,3}}"
_THEN = r"[ ,\u00a0\r\n-]{1,4}"
_STREET_WORDS = rf"(?:{_PARTICLES}){{0,2}}[A-ZÀ-ÖØ-Þ\d][\w'’.-]*(?:[ ](?:{_PARTICLES}){{0,2}}[A-ZÀ-ÖØ-Þ][\w'’-]*){{0,4}}"
_ENGLISH_STREET = (rf"\d{{1,5}}[A-Z]?,?[ ](?:[NSEW]\.?[ ])?(?:(?:[A-Z][\w'’-]*|\d{{1,3}}(?:st|nd|rd|th))[ ]){{1,4}}(?:Street|St|Road|Rd|Avenue|Ave|Lane|Ln|Drive|Dr|Boulevard|Blvd|Court|Ct|"
                   r"Square|Sq|Place|Pl|Terrace|Crescent|Close|Way|Gardens|Grove|Highway|Hwy|Parkway|Pkwy|Row|Mews|Hill)(?!\w)\.?(?:[ ,]{1,3}(?:(?i:apt|suite|ste|flat|unit|floor)\.?[ ]?|\#)\w{1,5})?")
_ENGLISH_TOWN = rf"(?:(?:{_TOWN_WORDS},?{_THEN}){{1,2}}(?:[A-Z]{{1,2}}\d[A-Z\d]?[ ]?\d[A-Z]{{2}}|[A-Z]{{2}}[ ]\d{{5}}(?:-\d{{4}})?|[A-Z]{{2}}[ ][A-Z]\d[A-Z][ ]?\d[A-Z]\d|[A-Z]\d\d[ ][A-Z0-9]{{4}}))"
WORLD_ADDRESSES = (
    ("address:la", rf"(?i:calle|cl\.?|carrera|cra\.?|kra\.?|cr\.|diagonal|dg\.?|transversal|tv\.?|avenida|av\.?)[ ]\d{{1,3}}[ ]?[A-Z]?(?:[ ](?i:bis|sur|norte|este|oeste))?[ ]?(?:\#|(?i:n[ºo°]\.?))[ ]?\d{{1,3}}[ ]?[A-Z]?[ ]?-[ ]?\d{{1,3}}(?:,[ ]{_TOWN_WORDS})?"),
    ("address:la", rf"(?:Col\.|Colonia|Barrio)[ ]{_STREET_WORDS},[ ](?:C\.?P\.?[ ]?)?\d{{4,5}}(?:[ ,]{{1,3}}{_TOWN_WORDS})?"),
    ("address:pt", rf"(?i:rua|r\.|avenida|av\.|travessa|praça|largo|estrada|alameda|rodovia)[ ]{_STREET_WORDS},?[ ](?:(?i:n\.?[ºo°]?)[ ]?)?\d{{1,5}}(?!\d)(?:,?[ ](?:\d{{1,2}}\.?º(?:[ ](?i:esq|dto|dir|frente)\.?)?|(?i:apto?\.?)[ ]\d{{1,4}}))?"
                   rf"(?:{_THEN}(?:{_TOWN_WORDS}{_THEN}(?:[A-Z]{{2}}{_THEN})?)?(?:\d{{4}}-\d{{3}}|\d{{5}}-\d{{3}})(?:[ ]{_TOWN_WORDS})?)?"),
    ("address:pt", rf"\d{{4}}-\d{{3}}[ ]{_TOWN_WORDS}"),
    ("address:fr", rf"(?:\d{{1,4}}(?:[ ]?(?:bis|ter))?,?[ ])(?i:rue|avenue|av\.|boulevard|bd\.?|place|chemin|allée|impasse|quai|route|cours|square|faubourg)[ ]{_STREET_WORDS}(?:{_THEN}(?:[BLF]-)?\d{{4,5}}[ ]{_TOWN_WORDS}(?:[ ](?i:cedex)(?:[ ]\d{{1,2}})?)?)?"),
    ("address:it", rf"(?i:via|viale|piazza|piazzale|corso|largo|vicolo|strada|contrada)[ ]{_STREET_WORDS},?[ ](?:n\.?[ ]?)?\d{{1,4}}(?:/?[A-Za-z](?!\w))?(?:{_THEN}\d{{5}}[ ]{_TOWN_WORDS}(?:[ ]\(?[A-Z]{{2}}\)?)?)?"),
    ("address:de", rf"(?:[A-ZÄÖÜ][\wäöüß-]*(?:straße|strasse|str\.|weg|platz|allee|gasse|damm|ufer|straat|laan|plein|gracht)|(?:{_WORD}[ -]){{1,3}}(?:Straße|Strasse|Str\.|Weg|Platz|Allee))[ ]\d{{1,4}}[ ]?[a-z]?(?!\w)"
                   rf"(?:{_THEN}(?:(?:D|A|CH|NL)-)?\d{{4,5}}(?:[ ][A-Z]{{2}})?[ ]{_TOWN_WORDS})?"),
    ("address:en", rf"{_ENGLISH_STREET}(?:{_THEN}{_ENGLISH_TOWN})?"),
    ("address:en", _ENGLISH_TOWN),
    ("address:en", r"P\.?O\.?[ ]Box[ ]\d{1,6}"),
)
_ORGANIZATION_WORD = rf"(?:Sociedad|SOCIEDAD|{_WORD}|[A-Z]?\d{{1,4}})"
NAMES = (
    *((code, pattern, None) for code, pattern in WORLD_ADDRESSES),
    ("address:es", _ADDRESS, None),
    ("address:es", _TOWN, None),
    ("organization:es", rf"{_ORGANIZATION_WORD}(?:[ ](?:(?:de|del|la|y|e|&)[ ])*{_ORGANIZATION_WORD}){{0,5}},?[ ](?:Sociedad[ ](?:Limitada|Anónima|Cooperativa)|S\.?[ ]?L\.?(?:[ ]?U\.?|[ ]?P\.?)?|S\.?[ ]?A\.?(?:[ ]?U\.?)?|S\.?[ ]?C\.?|C\.?[ ]?B\.?|S\.?[ ]?Coop\.?)", None),
    ("organization:la", _organization(r"S\.?[ ]?A\.?[ ]de[ ]C\.?[ ]?V\.?|S\.?[ ]de[ ]R\.?[ ]?L\.?(?:[ ]de[ ]C\.?[ ]?V\.?)?|S\.?A\.?S\.?|S\.?R\.?L\.?|E\.?I\.?R\.?L\.?|SpA"), None),
    ("organization:pt", _organization(r"(?:Unipessoal,?[ ])?(?:Lda|Ltda|LDA|LTDA)\.?"), None),
    ("organization:fr", _organization(r"SARL|S\.A\.R\.L\.|SASU?|EURL|SCI|SNC|SCOP"), None),
    ("organization:fr", rf"(?:SARL|SASU?|EURL|SCI|SNC)[ ]{_WORD}(?:[ ](?:(?:de|du|et|la|des)[ ])*{_WORD}){{0,4}}", None),
    ("organization:it", _organization(r"[Ss]\.?[Rr]\.?[Ll]\.?(?:[Ss]\.?)?|[Ss]\.?[Pp]\.?[Aa]\.?|[Ss]\.?a\.?s\.?|[Ss]\.?n\.?c\.?"), None),
    ("organization:de", _organization(r"(?:g?GmbH|UG|AG)(?:[ ]&[ ]Co\.?[ ]KG(?:aA)?)?|KG|OHG|GbR|e\.[ ]?V\.|B\.?V\.?|N\.?V\.?|Oy|AB|A/S|ApS|Sp\.[ ]z[ ]o\.o\."), None),
    ("organization:en", _organization(r"(?:Pty\.?[ ])?Ltd\.?|Limited|L\.?L\.?C\.?|L\.?L\.?P\.?|Inc\.?|Corp\.?|Corporation|PLC|plc"), None),
    ("person:es", rf"(?i:apellidos)(?:[ ]y[ ]nombre|,[ ]nombre)[ ]?:[ ]*(?P<value>{_WORD}(?:{_SPACE}{_WORD}){{0,2}},{_SPACE}{_WORD}(?:{_SPACE}{_WORD})?)", None),
    ("person:es", _LABELLED, None),
    ("person:es", _SURNAMES_FIRST, None),
    ("person:es", _TITLED, None),
    ("person:es", _ROLE, None),
    ("person:es", _CERTIFICATE, None),
    ("person:es", _KNOWN, None),
    ("person:es", _BY_SURNAME, None),
    *((code, pattern, None) for code, parts in _PEOPLE.items() for pattern in _person(*parts)),
    *TEXT,
)


def _compiled(rows):
    return tuple((code, re.compile(rf"(?<!\w)(?:{pattern})(?!\w)"), valid) for code, pattern, valid in rows)


NUMBERS, NAMES = _compiled(NUMBERS), _compiled(NAMES)


def _span(hit):
    return hit.span("value") if "value" in hit.re.groupindex else hit.span()


def _kind(code):
    return code.partition(":")[0]


_FOLDED = {}


def folded(text):
    """Drop case and accents without moving any character, so positions still match the text."""
    for char in set(text) - _FOLDED.keys():
        plain = unicodedata.normalize("NFD", char)[0].lower()
        _FOLDED[char] = plain if len(plain) == 1 else char
    return "".join(map(_FOLDED.__getitem__, text))


_GIVEN_NAMES = {folded(name) for name in [*FIRST_NAMES, *(name for parts in _PEOPLE.values() for name in parts[2].split())]}
_WORDS = {"person", "organization", "address"}
_JOINING = set("de del la las los y i e da do dos das di du des van von der el al".split())
_LEGAL_FORM = re.compile(r",?\s+(?:S\.?\s?[A-Za-z]{1,3}\b|S\.|C\.?\s?B\.?|Sociedad\b|SOCIEDAD\b|Ltd|Ltda|Lda|Limited|LLC|LLP|Inc|Corp|PLC|GmbH|AG|KG|SARL|EURL|SCI|B\.V|N\.V).*$", re.DOTALL)


def short_names(name):
    """Other ways to write a full name: "Eustaquio Prado Gil" is also "Prado Gil", "E. Prado", or "Prado Gil, Eustaquio"."""
    before, comma, after = name.partition(",")
    words = (after.split() + before.split()) if comma else name.split()
    known = [folded(word) in _GIVEN_NAMES for word in words]
    for position in range(len(words) - 2, 0, -1):
        # "María del Carmen" is one first name.
        known[position] |= folded(words[position]) in _JOINING and known[position + 1]
    if not comma and known[-1] and not known[0]:
        # Certificates write "PRADO GIL EUSTAQUIO".
        start = len(words) - next((count for count, given in enumerate(reversed(known)) if not given), len(words))
        words = words[start:] + words[:start]
        known = known[start:] + known[:start]
    size = max(1, next((position for position, given in enumerate(known) if not given), len(words) - 1))
    given, surnames = words[:size], words[size:]
    first_end = next((position for position, word in enumerate(surnames, 1) if folded(word) not in _JOINING), 0)
    if not first_end or len(given[0].strip(".")) < 2:
        return set()
    first, every = " ".join(surnames[:first_end]), " ".join(surnames)
    forms = {f"{start} {end}" for start in (given[0], " ".join(given), given[0][0] + ".") for end in (first, every)}
    forms |= {f"{every}{joint} {' '.join(given)}" for joint in ("", ",")}
    if len(surnames) > first_end:
        forms.add(every)
    return forms - {name}


def known_values(text, kinds=None):
    """Return (kind, value, code) for what is written in full here and may be shortened on another page."""
    codes, result = codes_of(kinds), set()
    for item in find_private_data(text, kinds=codes):
        value = " ".join(text[item.start:item.end].split())
        # A number found as "finca 23.589" is the same one where the page only says "23.589/BIS". Shorter ones are too common.
        forms = {value} if sum(map(str.isalnum, value)) > 4 else set()
        if item.kind == "person" and len(value.split()) > 1:
            forms |= {value} | short_names(value)
        elif item.kind == "organization":
            forms.add(_LEGAL_FORM.sub("", value))
        elif item.code == "id:dni" and len(digits(value)) == 8:
            number = digits(value)
            forms |= {number, f"{number[:2]}.{number[2:5]}.{number[5:]}"}
        result |= {(item.kind, form, item.code) for form in forms if item.kind not in _WORDS or len(form.split()) > 1}
    return result


def find_private_data(text, extra=(), kinds=None):
    """Return the findings in reading order. `kinds` holds kinds ("id") or variants ("id:dni") of the catalog.

    `extra` holds (kind, literal value) to locate as well, whatever their kind. They can carry their variant as a third item.
    """
    codes = codes_of(kinds)
    taken, longer = [], []
    for code, pattern, valid in NUMBERS:
        for hit in pattern.finditer(text):
            start, end = _span(hit)
            if valid is not None and not valid(text[start:end]):
                continue
            if code not in codes:
                longer.append((_kind(code), start, end))
            elif all(end <= item.start or start >= item.end for item in taken):
                taken.append(Finding(_kind(code), start, end, code))
    # Nine digits inside an account number are not a phone, even when nobody asked for account numbers.
    taken = [item for item in taken if not any(
        kind != item.kind and start <= item.start and item.end <= end and end - start > item.end - item.start for kind, start, end in longer)]

    def add(kind, pattern, code="", where=text, capital=False):
        for start, end in map(_span, pattern.finditer(where)):
            if capital and text[start].islower():
                continue
            # An address can contain a phone already found. Only skip what is completely covered.
            if any(item.start <= start and end <= item.end for item in taken):
                continue
            for item in [item for item in taken if item.kind == kind and item.start < end and start < item.end]:
                taken.remove(item)
                code = code if start <= item.start and item.end <= end else item.code or code
                start, end = min(start, item.start), max(end, item.end)
            taken.append(Finding(kind, start, end, code))

    # The street in "Calle Antonio de Nebrija" and the owner in "Construcciones Pérez, S.L." are not people on the page.
    covers = [span for code, pattern, _ in NAMES if code not in codes and _kind(code) in ("address", "organization")
              for span in map(_span, pattern.finditer(text))] if any(_kind(code) == "person" for code in codes) else []
    for code, pattern, _ in NAMES:
        if code in codes:
            add(_kind(code), pattern, code)
    taken = [item for item in taken if item.kind != "person" or not any(start <= item.start and item.end <= end for start, end in covers)]
    plain = folded(text) if extra else ""
    present = set(re.findall(r"\w+", plain))
    # Longest first, so "Ana López Gil" is not split by a shorter "Ana López".
    for kind, value, *code in sorted(extra, key=lambda item: -len(item[1])):
        words = folded(value).split()
        if words and present.issuperset(re.findall(r"\w+", " ".join(words))):
            # "23.589" is not the start of "23.589,50".
            limits = (r"(?<!\w)(?<!\d[.,])", r"(?!\w|[.,]\d)") if code else (r"(?<!\w)", r"(?!\w)")
            pattern = re.compile(limits[0] + r"\s+".join(map(re.escape, words)) + limits[1])
            # "Casado Bueno" is a person, "casado bueno" is not.
            add(kind, pattern, *code, where=plain, capital=bool(code) and kind in _WORDS)
    return sorted(taken, key=lambda item: item.start)
