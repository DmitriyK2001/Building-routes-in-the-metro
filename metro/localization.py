"""English presentation names for the Russian routing database and schematic."""
import re


LINE_NAMES = {
    'Сокольническая': 'Sokolnicheskaya',
    'Замоскворецкая': 'Zamoskvoretskaya',
    'Арбатско-Покровская': 'Arbatsko-Pokrovskaya',
    'Филёвская': 'Filyovskaya',
    'Филёвская · ответвление': 'Filyovskaya · branch',
    'Кольцевая': 'Circle Line',
    'Калужско-Рижская': 'Kaluzhsko-Rizhskaya',
    'Таганско-Краснопресненская': 'Tagansko-Krasnopresnenskaya',
    'Калининская': 'Kalininskaya',
    'Солнцевская': 'Solntsevskaya',
    'Серпуховско-Тимирязевская': 'Serpukhovsko-Timiryazevskaya',
    'Люблинско-Дмитровская': 'Lyublinsko-Dmitrovskaya',
    'Большая кольцевая': 'Big Circle Line',
    'Бутовская': 'Butovskaya',
    'Московское центральное кольцо': 'Moscow Central Circle',
    'Некрасовская': 'Nekrasovskaya',
    'Троицкая': 'Troitskaya',
    'Рублёво-Архангельская': 'Rublyovo-Arkhangelskaya',
}

# Familiar English names and abbreviations used on transit signage.
STATION_NAMES = {
    'ВДНХ': 'VDNKh',
    'ЦСКА': 'CSKA',
    'ЗИЛ': 'ZIL',
    'Москва-Сити': 'Moscow City',
    'Аэропорт Внуково': 'Vnukovo Airport',
    'Аэропорт': 'Aeroport',
    'Киевская': 'Kievskaya',
    'Площадь Революции': 'Ploshchad Revolyutsii',
    'Китай-город': 'Kitay-Gorod',
    'Саларьево': 'Salaryevo',
    'Воробьёвы горы': 'Vorobyovy Gory',
    'Физтех': 'Fiztekh',
    'Полежаевская': 'Polezhayevskaya',
    'Охотный ряд': 'Okhotny Ryad',
    'Кузнецкий Мост': 'Kuznetsky Most',
    'Библиотека имени Ленина': 'Biblioteka imeni Lenina',
    'Бульвар Рокоссовского': 'Bulvar Rokossovskogo',
    'Улица 1905 года': 'Ulitsa 1905 Goda',
    'Площадь Ильича': 'Ploshchad Ilyicha',
    'Марьина роща': 'Maryina Roshcha',
    'Марьино': 'Maryino',
    'Беляево': 'Belyayevo',
    'Битцевский парк': 'Bitsevsky Park',
    'Пятницкое шоссе': 'Pyatnitskoye Shosse',
    'Боровское шоссе': 'Borovskoye Shosse',
    'Октябрьское Поле': 'Oktyabrskoye Pole',
    'Крылатское': 'Krylatskoye',
    'Отрадное': 'Otradnoye',
    'Народное Ополчение': 'Narodnoye Opolcheniye',
    'Верхние Лихоборы': 'Verkhniye Likhobory',
    'Верхние Котлы': 'Verkhniye Kotly',
    'Новые Черёмушки': 'Novye Cheryomushki',
}

CYRILLIC = dict(zip(
    'абвгдежзийклмнопрстуфхцчшщъыьэюяё',
    ['a', 'b', 'v', 'g', 'd', 'e', 'zh', 'z', 'i', 'y', 'k', 'l', 'm', 'n',
     'o', 'p', 'r', 's', 't', 'u', 'f', 'kh', 'ts', 'ch', 'sh', 'shch', '',
     'y', '', 'e', 'yu', 'ya', 'yo'],
))


def station_name(name):
    """Transliterate station names, retaining recognizable local names."""
    if name in STATION_NAMES:
        return STATION_NAMES[name]
    words = []
    for word in re.split(r'([ -])', name):
        letters = []
        for index, char in enumerate(word.lower()):
            if char == 'е' and index and word[index - 1].lower() in 'ьъ':
                letters.append('ye')
            else:
                letters.append(CYRILLIC.get(char, char))
        english = ''.join(letters)
        if word.lower().endswith(('ий', 'ый')):
            english = english[:-2] + 'y'
        words.append(english.capitalize() if word and word[0].isalpha() else english)
    return ''.join(words)


def line_number(number):
    return str(number).replace('А', 'A')


def english_rows(label, russian_rows):
    """Keep label line breaks compatible with the existing station anchors."""
    name = station_name(label)
    if len(russian_rows) == 1:
        return [name]
    split_names = {
        'Театральная': ['Teatral-', 'naya'],
        'Новокузнецкая': ['Novokuz-', 'netskaya'],
        'Славянский бульвар': ['Slavyan-', 'sky', 'Bulvar'],
        'Пионерская': ['Pioner-', 'skaya'],
        'Багратионовская': ['Bagration-', 'ovskaya'],
        'Полежаевская': ['Polezhayev-', 'skaya'],
        'Волгоградский проспект': ['Volgo-', 'gradsky', 'Prospekt'],
        'Ломоносовский проспект': ['Lomono-', 'sovsky', 'Prospekt'],
        'Кожуховская': ['Kozhukhov-', 'skaya'],
        'Звенигородская': ['Zvenigorod-', 'skaya'],
        'Университет Дружбы Народов': ['Universitet', 'Druzhby Narodov'],
        'Бульвар Генерала Карбышева': ['Bulvar Generala', 'Karbysheva'],
        'Филёвский парк': ['Filyov-', 'sky Park'],
        'Александровский сад': ['Aleksandrovsky', 'Sad'],
    }
    return split_names.get(label, name.split())

ROUTE_ERRORS = {
    'Выберите станции из доступных линий.': 'Choose stations from the supported lines.',
    'Между этими станциями нет маршрута в текущих данных.': 'No route exists between these stations.',
}


MAP_TEXT = {
    **LINE_NAMES,
    'Москва': 'Moscow',
    'Линии метро': 'Metro lines',
    'СХЕМА ВЗАИМНОГО РАСПОЛОЖЕНИЯ': 'NETWORK SCHEMATIC',
    'Без МЦД · увеличенный центр': 'Excludes MCD · enlarged city center',
    'МЦК': 'MCC',
    'БКЛ': 'BCL',
    'ЛИНИИ И ОБОЗНАЧЕНИЯ': 'LINES AND SYMBOLS',
    'Пересадка': 'Transfer',
    'Пешая пересадка на МЦК': 'Walking transfer to MCC',
    'Все станции и пересадки предоставленного образца · Метро и МЦК · Без МЦД.':
        'All stations and transfers in the reference · Metro and MCC · Excludes MCD.',
    'Авторская геометрия · SVG': 'Original geometry · SVG',
    'Москва — схема линий метро без МЦД': 'Moscow metro schematic (excluding MCD)',
    'Обозначения пересадок': 'Transfer symbols',
}


def english_map(svg):
    """Translate the original SVG, retaining its paths and station anchors."""
    from xml.etree import ElementTree as ET

    namespace = 'http://www.w3.org/2000/svg'
    ET.register_namespace('', namespace)
    ns = {'svg': namespace}
    root = ET.fromstring(svg)
    root.set('lang', 'en')
    root.find('svg:desc', ns).text = (
        'Original Moscow Metro and MCC schematic with 309 stations, 98 transfer links '
        'and 18 lines and branches. Walking transfers are shown as dashed lines.'
    )
    for group in root.findall('.//svg:g[@data-station-id]', ns):
        title = group.find('svg:title', ns)
        name = title.text
        title.text = station_name(name)
        label = group.find('svg:text', ns)
        if label is None:
            continue
        spans = label.findall('svg:tspan', ns)
        rows = english_rows(name, [span.text for span in spans])
        for span in spans:
            label.remove(span)
        for index, row in enumerate(rows):
            ET.SubElement(label, f'{{{namespace}}}tspan', {
                'x': label.get('x'), 'dy': '17' if index else '0',
            }).text = row
    for node in root.iter():
        if node.text in MAP_TEXT:
            node.text = MAP_TEXT[node.text]
        elif node.text in ('4А', '8А'):
            node.text = line_number(node.text)
        value = node.get('aria-label')
        if value in MAP_TEXT:
            node.set('aria-label', MAP_TEXT[value])
        elif value and value.startswith('Все станции линии '):
            node.set('aria-label', 'All stations on line ' + line_number(value.rsplit(' ', 1)[-1]))
        if node.get('data-source'):
            title = node.find('svg:title', ns)
            prefix, names = title.text.split(': ', 1)
            prefix = prefix.replace('Пешая пересадка', 'Walking transfer').replace('Пересадка', 'Transfer')
            title.text = line_number(prefix) + ': ' + ' — '.join(station_name(name) for name in names.split(' — '))
            node.set('aria-label', title.text)
    return ET.tostring(root, encoding='utf-8')
