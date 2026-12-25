"""Estimate metro-to-metro walking transfers from station geometry.

The model uses published station elevations, geographic platform coordinates,
known transfer layouts and published passage dimensions. The original weights
are used only to evaluate the resulting estimates. All times are symmetric,
as required by the current route graph, and exclude waiting for a train.
"""

import csv
import json
import math
from statistics import mean

import estimate_mcc_transfers as mcc


# https://transport.mos.ru/mostrans/all_news/105318
CROSS_PLATFORM = {
    'Каширская (11):Каширская (2)',
    'Китай-город (6):Китай-город (7)',
    'Кунцевская (3):Кунцевская (4)',
    'Нижегородская (11):Нижегородская (15)',
    'Парк Победы (3):Парк Победы (8А)',
    'Петровско-Разумовская (10):Петровско-Разумовская (9)',
    'Третьяковская (6):Третьяковская (8)',
}

# Transfer via a common vestibule or above-ground gallery. Heights relative
# to the street are approximate, based on the published layout descriptions.
CONCOURSE_ELEVATION = {
    'Парк культуры (1):Парк культуры (5)': 0,  # https://ru.wikipedia.org/wiki/Парк_культуры_(станция_метро,_Сокольническая_линия)
    'Полежаевская:Хорошевская': -5,  # https://ru.wikipedia.org/wiki/Полежаевская
    'Новомосковская:Новомосковская (16)': -3,  # https://mirmetro.net/articles/stroitelstvo-stancii-novomoskovskaya-troickoy-linii-15-avgusta-2024-goda
    'Косино (15):Лермонтовский проспект': -3,  # common vestibule, escalator inventory below
    'Печатники (10):Печатники (11)': -3,  # https://mperspektiva.ru/topics/stantsiyu-metro-pechatniki-zakroyut-dlya-integratsii-s-bkl-/
    'Мичуринский проспект (11):Мичуринский проспект (8А)': 5,  # https://news.metro.ru/m4091221.html
    'Текстильщики (11):Текстильщики (7)': 5,  # https://www.sobyanin.ru/districts/pechatniki
    'Бульвар Дмитрия Донского:Улица Старокачаловская (12)': -6.76,  # https://nashemetro.ru/lines/12/
}

# Reported vertical lifts on transfer escalators in metres. Paired escalators
# serving the same movement count once. Separate consecutive lifts are summed.
ESCALATOR_SOURCE = 'https://ru.wikipedia.org/wiki/Список_эскалаторов_Московского_метрополитена'
TRANSFER_LIFTS = {
    'Авиамоторная (11):Авиамоторная (8)': 35.6,
    'Баррикадная:Краснопресненская (5)': 6.6,
    'Белорусская (2):Белорусская (5)': 10.2,
    'Арбатская (3):Боровицкая': 17,
    'Деловой центр (17):Деловой центр (4А)': 8,
    'Деловой центр (17):Деловой центр (8А)': 8,
    'Деловой центр (4А):Деловой центр (8А)': 8,
    'Динамо:Петровский парк': 25,
    'Добрынинская (5):Серпуховская': 11.8,
    'Зябликово (10):Красногвардейская': 7.8,
    'Киевская (3):Киевская (5)': 6.6,
    'Киевская (4):Киевская (5)': 40.2,
    'Комсомольская (1):Комсомольская (5)': 37.9 + 6.4,
    'Кузнецкий Мост:Лубянка': 7 + 6.8,
    'Марксистская (8):Таганская (5)': 13,
    'Марксистская (8):Таганская (7)': 22,
    'Марьина роща (10):Марьина роща (11)': 14.6,
    'Менделеевская:Новослободская (5)': 8.2,
    'Новаторская:Новаторская (16)': (9.2 + 5.5) / 2,
    'Новокузнецкая:Третьяковская (6)': 12,
    'Новокузнецкая:Третьяковская (8)': 12,
    'Октябрьская (5):Октябрьская (6)': 12,
    'Охотный ряд:Театральная': 8.3,
    'Парк культуры (1):Парк культуры (5)': 39.8 + 6.2,
    'Площадь Ильича (8):Римская (10)': 11.8,
    'Площадь Революции (3):Театральная': 7.4,
    'Проспект Мира (5):Проспект Мира (6)': 12,
    'Пушкинская:Тверская': 6,
    'Пушкинская:Чеховская': 8,
    'Рижская (11):Рижская (6)': 16.8,
    'Савеловская (11):Савеловская (9)': 11.2,
    'Сретенский бульвар (10):Чистые пруды': 23.8,
    'Таганская (5):Таганская (7)': 9.6,
    'Тверская:Чеховская': (12 + 11.8) / 2,
    'Текстильщики (11):Текстильщики (7)': 26.5,
    'Трубная (10):Цветной бульвар': 12.6,
    'Тургеневская (6):Чистые пруды': 9.4,
    'Курская (3):Чкаловская (10)': 18.6,
    'Электрозаводская (11):Электрозаводская (3)': 12.3,
}

# Published corridor / bridge lengths. For the two mixed inclined passages,
# subtract the documented escalator length from the reported full length to
# estimate the level portion, then account for vertical travel separately.
PASSAGE_LENGTHS = {
    'Авиамоторная (11):Авиамоторная (8)': (110, 'https://www.m24.ru/videos/27082024/720306'),
    'Динамо:Петровский парк': (200 - 55, 'https://www.m24.ru/amp/videos/29122020/272092; https://mr.moscow/petrovskij-park/'),
    'Марьина роща (10):Марьина роща (11)': (136 - 30, 'https://www.interfax-russia.ru/moscow/news/tonnel-dlya-peresadki-mezhdu-dvumya-stanciyami-metro-marina-roshcha-gotov-na-90; https://www.metrostroy.ru/press-center/smi/10359-na-peresadke-stantsii-bkl-marina-roshcha-nachalas-otdelka/'),
    'Текстильщики (11):Текстильщики (7)': (140, 'https://www.sobyanin.ru/districts/pechatniki'),
    'Электрозаводская (11):Электрозаводская (3)': (200, 'https://www.gazetametro.ru/articles/vladimir-efimov-peresadka-mezhdu-stantsijami-elektrozavodskaja-bkl-i-arbatsko-pokrovskoj-linii-dostroena-31-12-2024'),
}

# Independent modeling assumptions. 60m allows for walking along the two
# platforms on a typical transfer. At a cross-platform station, the opposite
# hall may be needed for some combinations of arrival and departure direction.
PLATFORM_ACCESS_M = 60
NAVIGATION_SECONDS = 30
EXTRA_VERTICAL_M = 6
CROSS_PLATFORM_WIDTH_M = 12
OPPOSITE_HALL_WALK_M = 160  # approximately one typical metro platform length
OPPOSITE_HALL_VERTICAL_M = 10


def estimate(key, lines, elevations):
    a, b = key.split(':')
    horizontal = 1000 * mcc.geo.distance(mcc.station_coordinates(a, lines[a]),
                                         mcc.station_coordinates(b, lines[b]))
    if key in CROSS_PLATFORM:
        across = CROSS_PLATFORM_WIDTH_M / mcc.WALKING_SPEED + NAVIGATION_SECONDS
        opposite = OPPOSITE_HALL_WALK_M / mcc.WALKING_SPEED + OPPOSITE_HALL_VERTICAL_M / mcc.VERTICAL_SPEED + NAVIGATION_SECONDS
        seconds = round(mean((across, opposite)))
        return horizontal, (CROSS_PLATFORM_WIDTH_M + OPPOSITE_HALL_WALK_M) / 2, OPPOSITE_HALL_VERTICAL_M / 2, seconds, 'cross-platform average', 'https://transport.mos.ru/mostrans/all_news/105318'

    if key in CONCOURSE_ELEVATION:
        concourse = CONCOURSE_ELEVATION[key]
        vertical = abs(elevations[a] - concourse) + abs(elevations[b] - concourse)
        method = 'shared concourse or gallery'
    else:
        vertical = abs(elevations[a] - elevations[b]) + EXTRA_VERTICAL_M
        method = 'geographic geometry'

    source = ''
    if key in TRANSFER_LIFTS:
        # A measured lift is a minimum. The remaining stairs/level changes
        # are still approximated using the published station elevations.
        vertical = max(vertical, TRANSFER_LIFTS[key])
        method += ' with escalator dimensions'
        source = ESCALATOR_SOURCE

    # A sloping escalator contributes to the horizontal distance too. Deduct
    # its projection when estimating the remaining level walking distance.
    flat_distance = max(0, mcc.DETOUR_FACTOR * horizontal - vertical / math.tan(math.pi / 6))
    if key in PASSAGE_LENGTHS:
        flat_distance, passage_source = PASSAGE_LENGTHS[key]
        source = '; '.join(filter(None, (source, passage_source)))
        method = 'published passage dimensions'
        walking = flat_distance + PLATFORM_ACCESS_M
    else:
        # Centre-to-centre distance already includes walking along platforms.
        # Use an access floor for short distances and allow for local turns.
        walking = max(PLATFORM_ACCESS_M, flat_distance) + 30
    seconds = round(walking / mcc.WALKING_SPEED + vertical / mcc.VERTICAL_SPEED + NAVIGATION_SECONDS)
    return horizontal, walking, vertical, seconds, method, source


def main():
    root, work = mcc.geo.ROOT, mcc.geo.WORK
    with (root / 'lines.csv').open(encoding='utf-8') as file:
        lines = {r['station']: r['line'] for r in csv.DictReader(file)}
    with (root / 'scripts' / 'metro_transfer_depths.csv').open(encoding='utf-8') as file:
        elevations = {r['station']: float(r['elevation_m']) for r in csv.DictReader(file)}
    neighbors = json.loads((root / 'neibs.json').read_text(encoding='utf-8'))
    pairs = {tuple(sorted((a, b))) for a, neighbors_a in neighbors.items() for b in neighbors_a
             if lines[a] != lines[b] and '14' not in (lines[a], lines[b])
             and {a, b} != {'Киевская (4)', 'Деловой центр (4А)'}}
    if set(elevations) != {station for pair in pairs for station in pair}:
        raise ValueError('Station depth coverage does not match the metro transfer graph')
    reference = mcc.geo.reference_weights()
    output = work / 'weights.line5-estimated.json'
    candidate = mcc.geo.experimental_weights()

    report = []
    for a, b in sorted(pairs):
        key = ':'.join((a, b))
        horizontal, walking, vertical, seconds, method, source = estimate(key, lines, elevations)
        baseline = round(reference[key] * 60)
        candidate[key] = seconds / 60
        report.append(dict(segment=key, geographic_distance_m=round(horizontal, 1),
                           walking_distance_m=round(walking, 1), vertical_distance_m=round(vertical, 1),
                           method=method, passage_source=source, reference_seconds=baseline,
                           estimate_seconds=seconds, error_seconds=seconds - baseline,
                           absolute_error_percent=round(abs(seconds - baseline) / baseline * 100, 2)))

    with (work / 'underground-transfers-comparison.csv').open('w', encoding='utf-8', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=report[0].keys())
        writer.writeheader()
        writer.writerows(report)
    output.write_text(json.dumps(candidate, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

    print('Transfer count:', len(report))
    print('Mean absolute error (seconds):', mean(abs(r['error_seconds']) for r in report))
    print('Mean absolute percentage error:', mean(r['absolute_error_percent'] for r in report))
    print('Maximum absolute error:', max(report, key=lambda r: abs(r['error_seconds'])))
    print('Maximum percentage error:', max(report, key=lambda r: r['absolute_error_percent']))


if __name__ == '__main__':
    main()
