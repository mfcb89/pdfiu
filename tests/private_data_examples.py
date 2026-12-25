"""Invented examples for the offline search. «» encloses exactly what has to be found; \\n is a line break.

A line without marks must not find anything of its kind. The lines of NOTHING must not find anything at all.
"""

EXAMPLES = {
    "person": r"""
D. «Eustaquio Prado Ruiz», mayor de edad
Don «Eustaquio Prado», vecino de Elche
Doña «Casilda Ferrándiz Oca» comparece
Dª «Ana María Agudo López» (DNI
Dña. «Casimira Ondarreta» firma
D.ª «Leocadia Peñaranda» firma
Sr. «Barrientos» contestó tarde
Sra. «Montalbán Quirós» contestó tarde
Sres. «Barrientos» y otros
El Sr. D. «Teófilo Barrientos Luque» acepta
la señora «Eufrasia Montalbán» acepta
el señor «Barrientos Luque» acepta
la Srta. «Hermógenes Quirós» acepta
Fdo.: «Wenceslao Ferrándiz»
Fdo. «Wenceslao Ferrándiz Oca»
Firmado: «Teófilo Barrientos Luque»
Firmado por «Teófilo Barrientos Luque» el
Firmado digitalmente por «BARRIENTOS LUQUE TEOFILO» - 00000000T
Nombre: «Teófilo Barrientos Luque»
Nombre y apellidos: «Eufrasia Montalbán Quirós»
Apellidos y nombre: «Montalbán Quirós, Eufrasia»
Nombre completo: «Eufrasia Montalbán»
Titular: «Eufrasia Montalbán Quirós»
Paciente: «Hermógenes Quirós Luque»
Arrendador: «Hermógenes Quirós Luque»
Arrendatario: «Teófilo Barrientos Luque»
Trabajador: «Teófilo Barrientos Luque»
Representante legal: «Casimira Ondarreta»
Destinatario: «Leocadia Peñaranda Gil»
Remitente: «Leocadia Peñaranda Gil»
Atte. «Leocadia Peñaranda Gil»
A la atención de «Leocadia Peñaranda Gil»
A/A «Leocadia Peñaranda Gil»
Dr. «Hermógenes Quirós» atiende
Dra. «Leocadia Peñaranda» atiende
el arquitecto «Wenceslao Ferrándiz Oca» certifica
la abogada «Casimira Ondarreta Gil» presenta
el letrado D. «Wenceslao Ferrándiz» presenta
la procuradora «Casimira Ondarreta Gil» presenta
ante el notario «Francisco Montalbán Oca» comparece
Ayer vino «María Pérez García» a la oficina
Ayer vino «María del Carmen Pérez García» a la oficina
Ayer vino «Mª Carmen Pérez García» a la oficina
Ayer vino «Mª del Pilar Gómez» a la oficina
Ayer vino «M.ª José Gómez Oca» a la oficina
Ayer vino «José Luis de la Torre Gil» a la oficina
Ayer vino «Juan de Dios Ramírez» a la oficina
Ayer vino «Pedro García-Lorca Ruiz» a la oficina
Ayer vino «Jordi Puig i Ferrer» a la oficina
Ayer vino «Carmen Ortega y Gasset» a la oficina
Ayer vino «Laura O'Connor» a la oficina
Ayer vino «Francisco J. Romero Gil» a la oficina
Ayer vino «J. Romero Gil» a la oficina
Ayer vino «J. L. Romero Gil» a la oficina
Ayer vino «MARÍA PÉREZ GARCÍA» a la oficina
Ayer vino «MARIA DEL CARMEN PEREZ GARCIA» a la oficina
Ayer vino «Andrei Popescu» a la oficina
Ayer vino «Mohamed El Amrani» a la oficina
Ayer vino «Fátima Zahra Benali» a la oficina
Ayer vino «Olena Kovalenko» a la oficina
Ayer vino «Giulia Rossi» a la oficina
Ayer vino «Ikram Haddad» a la oficina
«PEREZ GARCIA MARIA» - 00000000T
«PÉREZ GARCÍA, MARÍA» 00000000T
«Pérez García, María» 00000000T
«García Oca, José Luis» 00000000T
«Ana Belén Gil» y «Luis Oca Prado» firman
«Marta Gil»\n«Pablo Oca»
entre «Marta Gil Oca», «Pablo Oca Ruiz» y «Rosa Prado Gil»
hermanos «Pablo Oca» y «Rosa Prado»
Santa Pola es una villa marinera
San Juan de Alicante y San Vicente
Plaza de la Constitución
La Comunidad de Propietarios convoca
El Registro de la Propiedad de Elche
Código Civil y Ley Hipotecaria
Tribunal Superior de Justicia
Ley de Enjuiciamiento Civil
Santiago de Compostela y Valencia
El Pilar de la Horadada
Consejo General del Poder Judicial
Banco de España
Ministerio de Hacienda
Seguridad Social
Colegio Oficial de Arquitectos
el señor alcalde firmó
Nombre: ____________
""",
    "address": r"""
vive en «Calle Mayor, 5»
vive en «calle Mayor 5»
vive en «C/ Mayor, 5, 2º B»
vive en «C/ Mayor nº 5»
vive en «C/Mayor 5, 3.º izquierda»
vive en «c/ del Olmo, n.º 14, piso 2, puerta 3»
vive en «C. Olmo, 14»
vive en «Avda. de la Constitución, 120, bajo A»
vive en «Av. Libertad 3»
vive en «Avda Libertad, 3»
vive en «Avenida del País Valenciano, 33»
vive en «Plaza de España, 1»
vive en «Pza. Mayor, 4»
vive en «Pl. de la Glorieta, 7»
vive en «Paseo de la Castellana, 100, planta 4»
vive en «Pº de la Castellana, 100»
vive en «Carrer de Balears, 12»
vive en «Travesía del Olmo 14, 2º B»
vive en «Ronda Norte, 8»
vive en «Camino Viejo de Santa Pola, 25»
vive en «Ctra. de Murcia, km 4»
vive en «Carretera de Dolores, km. 2,5»
vive en «Polígono Industrial Las Atalayas, parcela 12»
vive en «Pol. Ind. Las Atalayas, nave 4»
vive en «Urbanización Los Pinos, 23»
vive en «Partida de Perleta, 45»
vive en «Pda. Perleta, 45»
vive en «Partida Perleta, polígono 3, parcela 45»
vive en «Calle 25 de Abril, 7»
vive en «Calle 1º de Mayo, 7»
vive en «Calle Doctor Fleming, 9, esc. 2, 4º D»
vive en «Calle Mayor, 5, 03201 Elche (Alicante)»
vive en «Calle Mayor, 5\n03201 Elche»
vive en «Calle Mayor s/n»
vive en «Calle Mayor, s/n»
vive en «CALLE MAYOR 5 2 B»
vive en «CL MAYOR 5»
vive en «AV LIBERTAD 3»
vive en «Rúa do Vilar, 12»
vive en «Gran Vía, 28»
vive en «Rambla de Catalunya, 40»
vive en «Pasaje del Reloj, 2»
Apartado de correos «03201 Elche»
en «03201 - Elche (Alicante)»
en «28006 MADRID»
«C.P. 46001 Valencia»
la calle estaba cortada en 2024
una plaza de garaje de 12 metros
en la avenida principal hay 3 bancos
el camino de 5 km
artículo 12345 del reglamento
""",
    "id": r"""
DNI «12345678Z»
DNI «12.345.678-Z»
DNI «12345678-Z»
DNI «12345678 Z»
DNI «12.345.678 Z»
DNI nº «12 345 678 Z»
D.N.I. «1234567L»
NIF: «12345678z»
DNI: «12345678»
DNI número «12.345.678»
D.N.I. nº «12.345.678»
con documento nacional de identidad «12345678»
NIE «X1234567L»
NIE «X-1234567-L»
NIE «Y 1234567 X»
NIE «Z1234567R»
N.I.F. «K1234567L»
total 12345678 unidades
expediente 12345678/2024
""",
    "company": r"""
CIF «B12345674»
CIF «B-12345674»
C.I.F. «B 12345674»
CIF: «B12.345.674»
CIF: «B-12.345.674»
NIF «A58818501»
CIF «G12345678»
CIF «P0300000H»
CIF «U1234567J»
CIF: «b12345674»
plano B1234567
""",
    "organization": r"""
«Durand et Fils SAS»
la «SCI Les Tilleuls»
«Müller Maschinenbau GmbH & Co. KG»
«Philips Verzekeringen N.V.»
«Rossi Infissi S.r.l.»
«Acme Holdings LLC»
«Baker & Sons Ltd.»
«Grupo Ejemplo S.A.S.»
«Silva e Filhos Lda»
«Construcciones Pérez, S.L.» vende
«Construcciones Pérez S.L.» vende
«Construcciones Pérez SL» vende
«CONSTRUCCIONES PÉREZ, S.L.» vende
«Obras y Reformas del Sur, S.L.U.» vende
«Talleres Ondarreta, S.A.» vende
«Talleres Ondarreta SA» vende
«Ondarreta e Hijos, C.B.» vende
«Abogados del Sur, S.L.P.» vende
«Frutas del Campo, S. Coop.» vende
«Frutas del Campo, S.C.» vende
«Inversiones 2000, S.L.» vende
«Grupo A3 Reformas, S.L.» vende
«Pérez & Gil, S.L.» vende
«Ondarreta Sociedad Limitada» vende
«Ondarreta, Sociedad Anónima» vende
«Sociedad Estatal de Ondas y Cables, S.A.» vende
la sociedad limitada se constituye
""",
    "phone": r"""
Tel. «612345678»
Tel. «612 345 678»
Tel. «612 34 56 78»
Tel. «612-345-678»
Tel. «612.345.678»
Tel. «612 345678»
Tel. «71 234 56 78»
Tel. «965 123 456»
Tel. «96 512 34 56»
Tel. «96 5123456»
Tel. «(96) 512 34 56»
Tel. «(965) 12 34 56»
Tel. «965-12-34-56»
Tel. «965/123456»
Tel. «+34 612 345 678»
Tel. «+34612345678»
Tel. «(+34) 612 345 678»
Tel. «0034 612 345 678»
Tel. «+34 96 512 34 56»
Tel. «+44 20 7946 0958»
Tel. «+33 1 23 45 67 89»
Tel. «+49 30 1234567»
Tel. «900 123 456»
Tel. «902 12 34 56»
«612345678»/«965123456»
móvil:«612345678»
Tel. «6 1 2 3 4 5 6 7 8»
Factura 612345678901
importe 612.345,67 €
superficie 612 m2
""",
    "email": r"""
«ana@correo.es»
«ana.lopez+pdf@correo.example.es»
Email:«ANA_LOPEZ@CORREO.ES»
<«ana-lopez@mi-correo.com»>
«ana@correo.es»; «luis@correo.es»
Escribe a «ana@correo.es».
en ana @ casa
""",
    "iban": r"""
«ES9121000418450200051332»
«ES91 2100 0418 4502 0005 1332»
«ES91-2100-0418-4502-0005-1332»
IBAN: «ES91 2100 0418 45 0200051332»
IBAN «es91 2100 0418 4502 0005 1332»
«ES91 2100 0418\n4502 0005 1332»
«DE89 3704 0044 0532 0130 00»
«FR14 2004 1010 0505 0001 3M02 606»
«PT50 0002 0123 1234 5678 9015 4»
«ES91 2100 **** **** **** 1332»
CCC «2100 0418 45 0200051332»
cuenta «2100-0418-45-0200051332»
""",
    "card": r"""
«4111 1111 1111 1111»
«4111111111111111»
«4111-1111-1111-1111»
«5500 0000 0000 0004»
«3400 000000 00009»
4111 1111 1111 1112
""",
    "social": r"""
NAF «28/12345678/40»
NAF «28 12345678 40»
NAF «281234567840»
NAF «28-12345678-40»
nº afiliación «28 1234567840»
281234567841
""",
    "cadastral": r"""
«1234567VH5797S0001WX»
«1234567 VH5797S 0016 XY»
«1234567VH5797S 0001WX»
«1234567 VH5797S»
«03065A012003450000AB»
«03065A01200345»
Ref. «1234567VH5797S0001WX».
""",
    "plate": r"""
«1234 BCD»
«1234BCD»
«1234-BCD»
matrícula «A-1234-BC»
matrícula «A 1234 BC»
matrícula «MU-1234-AB»
matrícula «E-1234-BCD»
matrícula «C 1234 BCD»
1234 ABC
""",
    "birth": r"""
nacido el «4 de mayo de 1981»
nacida en Elche el «4 de mayo de 1981»
nacido el día «04/05/1981»
Fecha de nacimiento: «04/05/1981»
Fecha de nacimiento «04-05-1981»
F. nacimiento: «4.5.1981»
Fecha nac.: «04/05/81»
F. Nac. «1981-05-04»
Nacimiento: «04/05/1981»
fecha de firma: 04/05/1981
nacimiento de la obligación
""",
    "passport": r"""
pasaporte «AAB123456»
Pasaporte nº «PA1234567»
pasaporte número «AB 123456»
Passport No. «533380006»
Passport number: «K12345678»
Passeport n° «12AB34567»
Reisepass Nr. «C01X00T47»
Passaporto n. «YA1234567»
«IDESPBAA000589012345678Z<<<<<<\n8001014F2501017ESP<<<<<<<<<<<7\nPRADO<GIL<<ANA<<<<<<<<<<<<<<<<»
pasaporte en vigor
""",
    "license": r"""
Permiso de conducir: «12345678-Z»
carné de conducir n.º «12345678Z»
Driving licence No: «PRADO805035EA9IJ»
Permis de conduire n° «12AB34567»
Patente di guida «U1A234567B»
permiso de conducir en vigor
""",
    "id:la": r"""
C.C. «1.020.304.050» de Bogotá
Cédula: «0912345678»
RUT «12.345.678-5»
RUN: «12345678-5»
CUIT «20-12345678-6»
«20-12345678-6»
CURP «PEGA850503MASRLN06»
RFC: «PEGA850503AB1»
DNI «12.345.678» (Argentina)
12.345.678-1
""",
    "id:pt": r"""
«123.456.789-09»
CPF: «12345678909»
Cartão de Cidadão «12345678 9 ZZ4»
Contribuinte n.º «123456789»
123.456.789-00
""",
    "id:fr": r"""
Carte nationale d'identité n° «880692310285»
Titre de séjour : «9912345678»
Numéro fiscal : «12 34 567 890 123»
«85.07.30-033.28»
85.07.30-033.29
""",
    "id:it": r"""
Codice fiscale: «RSSGLI85T50H501Q»
Carta d'identità n. «CA12345AB»
""",
    "id:de": r"""
Personalausweisnummer: «L01X00T47»
Steuer-ID «12 345 678 901»
Steuernummer «12/345/67890»
""",
    "id:eu": r"""
BSN: «123456782»
PESEL «44051401359»
CNP «1800503123456»
Personnummer: «19800503-1234»
CPR-nr. «030580-1234»
OIB: «12345678903»
""",
    "id:xx": r"""
CNIE «AB123456»
«11010519491231002X»
Aadhaar: «1234 5678 9012»
PAN: «ABCDE1234F»
""",
    "social:": r"""
«285057800608441»
NISS «12345678901»
RVNR: «12 030580 P 123»
AHV «756.1234.5678.97»
National Insurance: «AB123456C»
PPS «1234567AB»
SSN: «123-45-6789»
""",
    "health": r"""
NHC: «0012345»
Historia clínica «HC-2026/00123»
MRN: «00456789»
NHS number: «943 476 5919»
CIP «ABCD 0 800503 00 1»
Diagnóstico: «fractura de radio». Reposo.
Alergias: «penicilina»
Medicación habitual: «metformina 850 mg»
Grupo sanguíneo: «0 Rh+»
Blood type «AB-»
una discapacidad reconocida
grado de dependencia: «II»
grado de discapacidad del «65 %»
""",
    "personal": r"""
de nacionalidad «española», mayor de edad
Nationality: «British»
Nazionalità «italiana»
Lugar de nacimiento: «Las Palmas»
born in «Leeds»
Estado civil: «soltero»
Marital status: «single»
Sexo: «M»
Sex: «F»
hija de «Luis y Carmen»
Religión: «católica»
Afiliación política: «Partido Ejemplo»
el sexo de las plantas
""",
    "online": r"""
IP: «10.0.0.12»
«2001:0db8:85a3:0000:0000:8a2e:0370:7334»
«fe80::1ff:fe23:4567:890a»
«3C-5A-B4-12-9F-01»
Instagram: «ana.prado»
Sígueme en «@anaprado80»
«https://www.linkedin.com/in/ana-prado»
apartado 4.2.1.3
a las 10:30:15
""",
    "company": r"""
VAT «GB 123 4567 89»
IVA «PT123456789»
«NL123456789B01»
CNPJ «12.345.678/0001-95»
12.345.678/0001-96
RUC «20123456789»
NIT: «900.123.456-7»
SIREN «732 829 320»
RCS Paris «732 829 320»
Partita IVA: «12345678903»
HRB «12345 B»
EIN: «12-3456789»
Company No. «SC123456»
«30-71234567-1»
""",
    "iban:": r"""
Sort code: «12-34-56»
Cuenta bancaria n.º «1234567890»
CLABE: «012345678901234567»
Routing number: «021000021»
SWIFT «CAIXESBB»
«GR16 0110 1250 0000 0001 2300 695»
«bc1qar0srrr7xfkvy5l643lydnw9re59gtzzwf5mdq»
la cuenta de 2025
""",
    "card:security": r"""
CVV «123»
Caducidad: «12/27»
Valid thru «08/2029»
""",
    "cadastral:registry": r"""
IDUFIR: «12345678901234»
CRU «03012000123456»
finca n.º «12.345»
finca registral «12345/BIS»
«Tomo 1234, libro 567, folio 89», inscripción 3.ª
la finca 3 del polígono
""",
    "plate:other": r"""
«AB-123-CD»
Kennzeichen: «B-AB 1234»
Matrícula portuguesa. Matrícula: «12-AB-34»
Targa «AB123CD»
License plate: «7ABC123»
""",
    "plate:vin": r"""
VIN: «WVWZZZ1JZXW000001»
N.º de bastidor: «VF1BB05CF12345678»
""",
    "reference": r"""
Expte. «123/2026»
Expediente n.º «EXP-2026-00123»
Procedimiento ordinario «123/2026»
Autos «456/2025»
NIG: «03065-42-1-2026-0001234»
N/Ref: «PR-2026-015»
Póliza de seguro: «0012345678»
colegiada n.º «4.321»
Colegiado «12345»
CUPS «ES 0021 0000 0000 0001 AB»
protocolo n.º «2345»
protocolo de actuación
expediente de contratación
""",
    "secret": r"""
Password: «hunter2!x»
clave: «Mar-2026»
PIN: «4821»
«sk-abcdefghijklmnop1234»
«AKIAIOSFODNN7EXAMPLE»
Código seguro de verificación: «1a2b3c4d5e6f7g8h»
CSV (código): «ABCD-1234-EFGH»
la clave del arco
CSV: datos.csv
""",
    "person:en": r"""
Mrs «Harriet Ashworth-Cole» signed
Signed by «Nigel Thornbury»
Name: «Wendy Okafor»
Dear «Siobhan Gallagher»
Tenant: «Percival Q. Hadley»
the High Court of Justice
""",
    "person:fr": r"""
Monsieur «Thibault de la Roche» déclare
Nom : «Lefèvre»
M. «Gaspard Lefèvre» et
Signé par «Amandine Lefèvre»
la République Française
""",
    "person:it": r"""
Dott. «Ettore Bianchi» dichiara
Cognome e nome: «Bianchi Ettore»
la signora Giovanna
""",
    "person:de": r"""
Frau «Annegret von der Heide» erklärt
Name: «Schulze»
Mieter: «Detlef Schulze»
die Bundesrepublik Deutschland
""",
    "person:pt": r"""
Sr. «Vasco da Gama Leitão»
Nome completo: «Anabela dos Santos Pinto»
Inquilino: «Vasco Leitão»
a República Portuguesa
""",
    "person:ca": r"""
Senyor «Oriol Puigdomènech»
Signat per «Meritxell Vilaró»
Izen-abizenak: «Aritz Etxeberria»
Nome e apelidos: «Uxía Carballo»
""",
    "address:la": r"""
«Calle 100 # 8A-55, Bogotá»
«Cra. 7 No. 32-16»
«Col. Centro, C.P. 06000»
""",
    "address:pt": r"""
«Av. da Liberdade, 110, 1250-146 Lisboa»
«Rua Augusta, 1500, São Paulo, SP, 01304-001»
""",
    "address:fr": r"""
«5 bis avenue des Champs-Élysées, 75008 Paris»
«10 place du Général de Gaulle»
la rue principale
""",
    "address:it": r"""
«Piazza della Repubblica, 3, 20124 Milano (MI)»
«Corso Vittorio Emanuele 15»
via email 24
""",
    "address:de": r"""
«Berliner Straße 12a, 60311 Frankfurt»
«Marktplatz 1»
«Kerkstraat 14, 1017 GC Amsterdam»
""",
    "address:en": r"""
«10 Downing Street, London SW1A 2AA»
«1600 Elm St, Apt 4B, Springfield, IL 62704»
«350 King Street West, Toronto, ON M5V 3X5»
«PO Box 1234»
the Street of London
""",
    "address:coordinates": r"""
«38°16'11"N 0°42'45"W»
«X: 701234.12 Y: 4238567.89»
""",
}

NOTHING = r"""
La clave de bóveda y la planta baja
Sección 3.2.1.4 del pliego
Cuenta con 120 plazas y 3 plantas
Muro M-120-AB de 24 cm
Escala 1:100 en A3
Detalle DT-12
Fig. 4.2 Alzado sur
Norma NBE-CPI/96
Transmitancia U = 0,35 W/m2K
Carga de 5,00 kN/m2
Diámetro 120 mm, longitud 3.450 mm
Plazo de garantía de 12 meses
Cota +3,45 respecto a rasante
IVA del 21 %
Capítulo 12 Carpintería exterior
RAL 7016 mate
Horario de 9:00 a 14:00
Total 1.234.567,89 €
25/12/2026
Ref. 4111 1111 1111 1112
Artículo 1234
página 612
2026-12-25 10:30
Ley Orgánica 1/2025, de 2 de enero.
Real Decreto 314/2006, de 17 de marzo
Código Técnico de la Edificación
El plazo es de 30 días hábiles desde la notificación
Superficie construida: 1.234,56 m2
Presupuesto de ejecución material
Memoria Descriptiva y Constructiva
Documento Nacional de Identidad
La renta es de 850 euros al mes
Hormigón HA-25/B/20/IIa
Plano A-101 a escala 1:50
UNE-EN 1992-1-1
ISO 9001:2015
Audiencia Provincial de Alicante
En Elche, a 3 de marzo de 2026
Versión 1.10.12
Página 3 de 16
"""
