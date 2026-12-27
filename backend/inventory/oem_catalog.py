import json
import os
import re
import urllib.error
import urllib.request

from django.db.models import Q

from .models import Brand, OemFitment, Product

# Catálogo base curado de referencias OEM de alta rotación en Venezuela
BUILTIN_OEM_CATALOG = [
    {
        'codes': ['7090', 'BKR5EGP', 'NGK7090', 'NGK-7090'],
        'part_name': 'Bujía NGK G-Power Platino (7090 / BKR5EGP)',
        'subtitle': 'Kia · Hyundai · Chevrolet Optra · Mitsubishi Lancer/Signo · Jeep/Dodge (según motor)',
        'alt_oem_codes': 'BKR5EGP, 7090, 2262, BKR5E-11, K16PR-U11, RC10YC4',
        'brands': ['Hyundai', 'Kia', 'General Motors', 'Mitsubishi', 'Jeep', 'Dodge', 'Chrysler'],
        'vehicles': (
            'Hyundai Accent 1.5L / 1.6L (1998-2011), '
            'Hyundai Elantra 1.6L / 1.8L / 2.0L (1996-2012), '
            'Hyundai Getz 1.3L / 1.6L (2003-2012), '
            'Hyundai Matrix 1.6L / 1.8L (2002-2009), '
            'Hyundai Tucson 2.0L (2005-2010), '
            'Hyundai Santa Fe 2.4L / 2.7L (2001-2009), '
            'Hyundai Sonata 2.0L / 2.4L (1999-2006), '
            'Kia Rio 1.5L / 1.6L (2001-2011), '
            'Kia Rio Stylus 1.5L (2004-2012), '
            'Kia Cerato 1.6L / 2.0L (2004-2009), '
            'Kia Spectra 1.6L / 1.8L (2000-2009), '
            'Kia Carens 1.8L / 2.0L (2001-2008), '
            'Kia Sportage 2.0L (2005-2010), '
            'Kia Picanto 1.1L (2005-2011), '
            'Chevrolet Optra Design / Limited 1.8L (2004-2012), '
            'Chevrolet Aveo 1.6L (según calibración 2005-2014), '
            'Chevrolet Esteem / Swift 1.6L (1996-2004), '
            'Chevrolet Vitara / Grand Vitara 1.6L / 2.0L / 2.5L (1999-2008), '
            'Mitsubishi Lancer 1.6L / 2.0L (2002-2014), '
            'Mitsubishi Signo 1.3L / 1.5L (2002-2010), '
            'Mitsubishi Touring 2.0L (2004-2013), '
            'Mitsubishi Montero Sport 3.0L (1999-2006), '
            'Chrysler Neon 2.0L (1995-2005), '
            'Dodge Neon 2.0L (1995-2005), '
            'Dodge Caliber 1.8L / 2.0L / 2.4L (cruce rosca 14mm según año), '
            'Jeep Cherokee / Liberty (verificar alcance ZFR5F/ZFR6F según motor 3.7L)'
        ),
    },
    {
        'codes': ['ZFR5F-11', 'ZFR5F11', '2262', 'ZFR6F-11G', '6987'],
        'part_name': 'Bujía NGK Serie ZFR Largo Alcance',
        'subtitle': 'Jeep Cherokee KK / Liberty KJ · Dodge Ram / Dakota · Chrysler',
        'alt_oem_codes': 'ZFR5F-11, ZFR6F-11G, 2262, 6987, RC12MCC4, SP00ZFR5F',
        'brands': ['Jeep', 'Dodge', 'Chrysler'],
        'vehicles': (
            'Jeep Cherokee KK 3.7L V6 (2008-2013), '
            'Jeep Liberty KJ 3.7L V6 (2002-2007), '
            'Jeep Grand Cherokee WJ / WK 3.7L / 4.7L (1999-2010), '
            'Jeep Commander 3.7L / 4.7L (2006-2010), '
            'Dodge Dakota 3.7L / 4.7L (2004-2011), '
            'Dodge Durango 3.7L / 4.7L (2004-2009), '
            'Dodge Ram 1500 3.7L / 4.7L (2002-2012), '
            'Dodge Nitro 3.7L (2007-2011), '
            'Chrysler Aspen 4.7L (2007-2009)'
        ),
    },
    {
        'codes': ['26300-35505', '2630035505', '26300-35504', '26300-35503', '26300-35501'],
        'part_name': 'Filtro de Aceite Hyundai / Kia Original',
        'subtitle': 'Hyundai Accent · Elantra · Tucson · Santa Fe · Kia Rio · Sportage · Cerato',
        'alt_oem_codes': '26300-35504, 26300-35503, 26300-35501, PH9688, W811/80',
        'brands': ['Hyundai', 'Kia', 'Mitsubishi'],
        'vehicles': (
            'Hyundai Accent 1.4L / 1.5L / 1.6L (1995-2022), '
            'Hyundai Elantra 1.6L / 1.8L / 2.0L (1996-2020), '
            'Hyundai Getz 1.3L / 1.6L (2003-2012), '
            'Hyundai i10 / Grand i10 1.1L / 1.2L (2008-2022), '
            'Hyundai Tucson 2.0L / 2.4L (2005-2021), '
            'Hyundai Santa Fe 2.4L / 2.7L (2001-2018), '
            'Hyundai Sonata 2.0L / 2.4L (1999-2019), '
            'Hyundai Veloster 1.6L (2012-2017), '
            'Hyundai Creta 1.6L (2016-2022), '
            'Kia Rio 1.4L / 1.5L / 1.6L (2001-2022), '
            'Kia Cerato / Forte 1.6L / 2.0L (2004-2021), '
            'Kia Picanto 1.0L / 1.1L / 1.2L (2005-2022), '
            'Kia Sportage 2.0L / 2.4L (2005-2021), '
            'Kia Soul 1.6L / 2.0L (2010-2021), '
            'Kia Optima 2.0L / 2.4L (2001-2019), '
            'Kia Carens / Rondo 2.0L (2004-2015), '
            'Mitsubishi Lancer 1.6L / 2.0L (2002-2015), '
            'Mitsubishi Outlander 2.4L (2004-2016)'
        ),
    },
    {
        'codes': ['26320-3C30A', '263203C30A', '26320-3C250', '26320-3C100'],
        'part_name': 'Filtro de Aceite Cartucho V6 Hyundai / Kia',
        'subtitle': 'Hyundai Santa Fe 3.3/3.5 · Veracruz · Kia Sorento · Carnival',
        'alt_oem_codes': '26320-3C250, 26320-3C100, CH9999, OX417D',
        'brands': ['Hyundai', 'Kia'],
        'vehicles': (
            'Hyundai Santa Fe 3.3L / 3.5L V6 (2007-2018), '
            'Hyundai Veracruz 3.8L V6 (2007-2012), '
            'Hyundai Azera 3.3L / 3.8L V6 (2006-2017), '
            'Hyundai Sonata 3.3L V6 (2006-2010), '
            'Hyundai Genesis 3.8L V6 (2009-2014), '
            'Kia Sorento 3.3L / 3.5L / 3.8L V6 (2007-2018), '
            'Kia Sedona / Carnival 3.5L / 3.8L V6 (2006-2014), '
            'Kia Mohave / Borrego 3.8L V6 (2009-2012), '
            'Kia Cadenza 3.3L / 3.5L V6 (2011-2016)'
        ),
    },
    {
        'codes': ['18846-11070', '1884611070', 'SILZKR7B11', '9723'],
        'part_name': 'Bujía Iridium Hyundai / Kia 18846-11070',
        'subtitle': 'Hyundai Elantra 1.8/2.0 · Tucson ix35 · Kia Sportage R · Cerato Forte',
        'alt_oem_codes': 'SILZKR7B11, 18846-10060, 18846-11060, 9723, LZKR6AIX',
        'brands': ['Hyundai', 'Kia'],
        'vehicles': (
            'Hyundai Elantra MD / AD 1.8L / 2.0L (2011-2020), '
            'Hyundai Tucson ix35 2.0L / 2.4L (2010-2018), '
            'Hyundai Accent RB 1.6L (2012-2019), '
            'Hyundai Veloster 1.6L (2012-2018), '
            'Hyundai Santa Fe 2.4L / 3.3L (2010-2018), '
            'Hyundai Sonata YF / LF 2.4L (2011-2019), '
            'Kia Rio UB 1.4L / 1.6L (2012-2018), '
            'Kia Cerato Forte / K3 1.6L / 2.0L (2010-2019), '
            'Kia Sportage R 2.0L / 2.4L (2011-2018), '
            'Kia Soul 1.6L / 2.0L (2012-2019), '
            'Kia Sorento 2.4L / 3.3L (2011-2018)'
        ),
    },
    {
        'codes': ['58101-1WA35', '581011WA35', '58101-1WA30', 'D1543'],
        'part_name': 'Pastillas de Freno Delanteras Kia Rio / Hyundai Accent',
        'subtitle': 'Kia Rio UB 2012-2018 · Hyundai Accent RB 2012-2019',
        'alt_oem_codes': '58101-1WA30, 58101-1RA00, 58101-1WA00, D1543',
        'brands': ['Kia', 'Hyundai'],
        'vehicles': (
            'Kia Rio UB 1.4L / 1.6L (2012-2018), '
            'Kia Rio Sedan / Hatchback (2012-2017), '
            'Hyundai Accent RB 1.4L / 1.6L (2011-2018), '
            'Hyundai Solaris 1.6L (2011-2017), '
            'Hyundai i20 (2012-2016)'
        ),
    },
    {
        'codes': ['27301-2B010', '273012B010', '27301-2B000'],
        'part_name': 'Bobina de Encendido Hyundai / Kia 1.4 / 1.6',
        'subtitle': 'Kia Rio UB · Cerato · Soul · Hyundai Accent RB · Elantra · i30',
        'alt_oem_codes': '27301-2B000, UF636, C1803, GN10633',
        'brands': ['Kia', 'Hyundai'],
        'vehicles': (
            'Kia Rio UB 1.4L / 1.6L (2012-2018), '
            'Kia Cerato / Forte 1.6L (2010-2018), '
            'Kia Soul 1.6L (2010-2017), '
            'Kia Ceed / Carens 1.6L (2010-2016), '
            'Hyundai Accent RB 1.4L / 1.6L (2011-2018), '
            'Hyundai Elantra 1.6L (2011-2016), '
            'Hyundai Veloster 1.6L (2012-2017), '
            'Hyundai i20 / i30 1.4L / 1.6L (2009-2016)'
        ),
    },
    {
        'codes': ['5184304AE', '5184304AD', '5184304AF', '05184304AF'],
        'part_name': 'Bomba de Agua Motor Pentastar 3.6L V6 Mopar',
        'subtitle': 'Jeep Grand Cherokee WK2 · Wrangler JK · Dodge Journey · Durango · Chrysler',
        'alt_oem_codes': '5184304AD, 5184304AF, 68079412AB, AW6169, WP-2258',
        'brands': ['Jeep', 'Dodge', 'Chrysler'],
        'vehicles': (
            'Jeep Grand Cherokee WK2 3.6L V6 (2011-2015), '
            'Jeep Wrangler JK 3.6L V6 (2012-2018), '
            'Dodge Journey 3.6L V6 (2011-2019), '
            'Dodge Durango 3.6L V6 (2011-2015), '
            'Dodge Charger 3.6L V6 (2011-2020), '
            'Dodge Challenger 3.6L V6 (2011-2020), '
            'Dodge Grand Caravan 3.6L V6 (2011-2020), '
            'Dodge Avenger 3.6L V6 (2011-2014), '
            'Chrysler 300 3.6L V6 (2011-2020), '
            'Chrysler 200 3.6L V6 (2011-2017), '
            'Chrysler Town & Country 3.6L V6 (2011-2016)'
        ),
    },
    {
        'codes': ['PH2870A', '51348', '04105409', 'MO-090', 'FL-400S', 'PH3614'],
        'part_name': 'Filtro de Aceite Rosca 3/4-16 Multimarcas',
        'subtitle': 'Jeep · Dodge · Chrysler · Ford · Chevrolet (según motor)',
        'alt_oem_codes': '51348, 04105409AB, MO-090, PH3614, LF701, W712/22',
        'brands': ['Jeep', 'Dodge', 'Chrysler', 'Ford', 'General Motors'],
        'vehicles': (
            'Jeep Liberty KJ 3.7L (2002-2007), '
            'Jeep Cherokee KK 3.7L (2008-2012), '
            'Jeep Grand Cherokee WJ / WK 3.7L / 4.7L (1999-2008), '
            'Jeep Wrangler TJ / JK (según año/motor 2.4L/4.0L), '
            'Dodge Ram 1500 3.7L / 4.7L (2002-2008), '
            'Dodge Dakota / Durango 3.7L / 4.7L (2000-2008), '
            'Dodge Neon 2.0L (1995-2005), '
            'Dodge Caliber 1.8L / 2.0L / 2.4L (2007-2012), '
            'Chrysler Sebring / PT Cruiser 2.4L (2001-2010), '
            'Ford Fiesta / EcoSport / Focus Zetec / Duratec (cruce 3/4-16), '
            'Chevrolet Tracker / Vitara 2.0L (cruce 3/4-16)'
        ),
    },
]


def _normalize_oem(code: str) -> str:
    return re.sub(r'[^A-Z0-9]', '', (code or '').upper())


def _match_brands(brand_names: list[str]) -> list[Brand]:
    all_brands = list(Brand.objects.order_by('display_order', 'name'))
    matched = []
    seen = set()
    lowered_targets = [b.strip().lower() for b in brand_names if b.strip()]
    for b in all_brands:
        b_low = b.name.strip().lower()
        for target in lowered_targets:
            if target == b_low or target in b_low or b_low in target:
                if b.pk not in seen:
                    matched.append(b)
                    seen.add(b.pk)
            elif target in {'chevrolet', 'chevy', 'gm'} and 'general motors' in b_low:
                if b.pk not in seen:
                    matched.append(b)
                    seen.add(b.pk)
    return matched


def _lookup_gemini_fitment(oem_code: str, part_name: str = '') -> dict | None:
    api_key = (
        os.environ.get('NORTHLINE_GEMINI_API_KEY')
        or os.environ.get('GEMINI_API_KEY')
        or ''
    ).strip()
    if not api_key:
        return None

    available_brands = list(Brand.objects.values_list('name', flat=True))
    prompt = (
        f'Para el repuesto automotriz con código OEM/referencia "{oem_code}" '
        f'(nombre: "{part_name or "Repuesto automotriz"}"), '
        f'devuelve EXCLUSIVAMENTE un objeto JSON válido con las claves exactas: '
        f'"brands" (lista de nombres seleccionados únicamente entre {available_brands}), '
        f'"subtitle" (resumen corto máx 180 caracteres de modelos principales), '
        f'"alt_oem_codes" (códigos equivalentes/cruces separados por coma), '
        f'"vehicles" (cadena separada por comas con todos los vehículos, motores y años compatibles reales, ej: "Toyota Corolla 1.8L (2009-2014), ..."). '
        f'Si no estás seguro de compatibilidad real para ese código, devuelve {{"brands": [], "vehicles": ""}}.'
    )

    url = (
        'https://generativelanguage.googleapis.com/v1beta/models/'
        f'gemini-2.5-flash:generateContent?key={api_key}'
    )
    body = json.dumps(
        {
            'contents': [{'parts': [{'text': prompt}]}],
            'generationConfig': {'responseMimeType': 'application/json', 'temperature': 0.1},
        }
    ).encode('utf-8')
    req = urllib.request.Request(
        url, data=body, headers={'Content-Type': 'application/json'}, method='POST'
    )
    try:
        with urllib.request.urlopen(req, timeout=12) as resp:
            raw = json.loads(resp.read().decode('utf-8'))
        text = raw['candidates'][0]['content']['parts'][0]['text']
        parsed = json.loads(text)
        vehicles = str(parsed.get('vehicles') or '').strip()
        if not vehicles:
            return None
        return {
            'brands': parsed.get('brands') or [],
            'subtitle': str(parsed.get('subtitle') or '')[:210],
            'alt_oem_codes': str(parsed.get('alt_oem_codes') or '')[:290],
            'vehicles': vehicles,
        }
    except Exception:
        return None


def remember_product_fitment(product: Product) -> None:
    """Guarda/actualiza la compatibilidad ingresada de un repuesto en OemFitment para futuras cargas."""
    oem = (product.oem_code or '').strip().upper()
    vehicles = (product.compatible_vehicles or '').strip()
    if not oem or not vehicles:
        return
    norm = _normalize_oem(oem)
    if not norm:
        return
    brand_names = ', '.join(product.brand_names)
    OemFitment.objects.update_or_create(
        normalized_oem=norm,
        defaults={
            'oem_code': oem,
            'part_name': product.name[:180],
            'subtitle': product.subtitle[:220],
            'alt_oem_codes': product.alt_oem_codes[:300],
            'brands_csv': brand_names[:255],
            'compatible_vehicles': vehicles,
            'source': 'PRODUCT',
        },
    )


def lookup_oem_compatibility(oem_code: str, part_name: str = '') -> dict:
    """
    Busca compatibilidad vehicular y marcas asociadas para un código OEM o equivalente:
    1. Catálogo local en BD (OemFitment)
    2. Repuestos ya cargados en el sistema con ese OEM / OEM alternativo
    3. Catálogo automotriz curado (BUILTIN_OEM_CATALOG)
    4. Gemini API oficial (opcional, solo si está configurada GEMINI_API_KEY)
    """
    clean_oem = (oem_code or '').strip().upper()
    norm = _normalize_oem(clean_oem)
    if not norm:
        return {
            'found': False,
            'source': 'none',
            'oem_code': clean_oem,
            'subtitle': '',
            'compatible_vehicles': '',
            'alt_oem_codes': '',
            'matched_brand_ids': [],
            'matched_brand_names': [],
            'message': 'Ingresa primero un código OEM o referencia para buscar compatibilidad.',
        }

    # 1. Tabla OemFitment
    cached = OemFitment.objects.filter(
        Q(normalized_oem=norm) | Q(alt_oem_codes__icontains=clean_oem)
    ).first()
    if cached and cached.compatible_vehicles:
        brands = _match_brands(cached.brands_csv.split(','))
        return {
            'found': True,
            'source': 'cache',
            'oem_code': clean_oem,
            'subtitle': cached.subtitle,
            'compatible_vehicles': cached.compatible_vehicles,
            'alt_oem_codes': cached.alt_oem_codes,
            'matched_brand_ids': [b.id for b in brands],
            'matched_brand_names': [b.name for b in brands],
            'message': f'Compatibilidad encontrada en base local para {clean_oem}.',
        }

    # 2. Productos existentes en inventario con el mismo OEM
    existing = (
        Product.objects.select_related('brand')
        .prefetch_related('compatible_brands')
        .filter(Q(oem_code__iexact=clean_oem) | Q(alt_oem_codes__icontains=clean_oem))
        .exclude(compatible_vehicles='')
        .first()
    )
    if existing:
        brands = existing.all_brands
        return {
            'found': True,
            'source': 'product',
            'oem_code': clean_oem,
            'subtitle': existing.subtitle,
            'compatible_vehicles': existing.compatible_vehicles,
            'alt_oem_codes': existing.alt_oem_codes,
            'matched_brand_ids': [b.id for b in brands],
            'matched_brand_names': [b.name for b in brands],
            'message': f'Compatibilidad heredada de repuesto existente ({existing.reference}).',
        }

    # 3. Catálogo curado BUILTIN_OEM_CATALOG
    for item in BUILTIN_OEM_CATALOG:
        norm_codes = {_normalize_oem(c) for c in item['codes']}
        if norm in norm_codes or any(c.upper() == clean_oem for c in item['codes']):
            brands = _match_brands(item['brands'])
            OemFitment.objects.update_or_create(
                normalized_oem=norm,
                defaults={
                    'oem_code': clean_oem,
                    'part_name': item['part_name'],
                    'subtitle': item['subtitle'],
                    'alt_oem_codes': item['alt_oem_codes'],
                    'brands_csv': ', '.join(b.name for b in brands),
                    'compatible_vehicles': item['vehicles'],
                    'source': 'CATALOG',
                },
            )
            return {
                'found': True,
                'source': 'catalog',
                'oem_code': clean_oem,
                'subtitle': item['subtitle'],
                'compatible_vehicles': item['vehicles'],
                'alt_oem_codes': item['alt_oem_codes'],
                'matched_brand_ids': [b.id for b in brands],
                'matched_brand_names': [b.name for b in brands],
                'message': f'Compatibilidad automática cargada para {clean_oem} ({len(brands)} marcas).',
            }

    # 4. Respaldo opcional con Gemini API (si GEMINI_API_KEY está configurada en .env)
    ai_res = _lookup_gemini_fitment(clean_oem, part_name=part_name)
    if ai_res:
        brands = _match_brands(ai_res['brands'])
        OemFitment.objects.update_or_create(
            normalized_oem=norm,
            defaults={
                'oem_code': clean_oem,
                'part_name': part_name[:180],
                'subtitle': ai_res['subtitle'],
                'alt_oem_codes': ai_res['alt_oem_codes'],
                'brands_csv': ', '.join(b.name for b in brands),
                'compatible_vehicles': ai_res['vehicles'],
                'source': 'GEMINI',
            },
        )
        return {
            'found': True,
            'source': 'gemini',
            'oem_code': clean_oem,
            'subtitle': ai_res['subtitle'],
            'compatible_vehicles': ai_res['vehicles'],
            'alt_oem_codes': ai_res['alt_oem_codes'],
            'matched_brand_ids': [b.id for b in brands],
            'matched_brand_names': [b.name for b in brands],
            'message': f'Compatibilidad consultada y guardada automáticamente para {clean_oem}.',
        }

    return {
        'found': False,
        'source': 'none',
        'oem_code': clean_oem,
        'subtitle': '',
        'compatible_vehicles': '',
        'alt_oem_codes': '',
        'matched_brand_ids': [],
        'matched_brand_names': [],
        'message': (
            f'El código "{clean_oem}" aún no está en la base automática local. '
            'Puedes pegar los carros compatibles en el campo de texto inferior (la plataforma los guardará automáticamente para futuras cargas).'
        ),
    }
