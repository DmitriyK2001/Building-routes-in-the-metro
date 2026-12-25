"""Estimate platform-to-platform walking times for the MCC interchanges.

Station coordinates are reused from estimate_line5_times. Station elevations
are relative to ground level, from the same Wikipedia station list, with the
two newer line 16 stations sourced individually below. The formula uses
geographic distance and assumed walking, vertical movement and access times.
The original weights and historic official times are only used for evaluation.
"""

import csv
import json
from statistics import mean

import estimate_line5_times as geo


# https://ru.wikipedia.org/wiki/Список_станций_Московского_метрополитена
ELEVATIONS = {
    'Автозаводская': -11,
    'Автозаводская (14)': 0,
    'Балтийская (14)': 0,
    'Войковская': -7,
    'Ботанический сад (14)': 0,
    'Ботанический сад (6)': -7,
    'Бульвар Рокоссовского': -8,
    'Бульвар Рокоссовского (14)': 0,
    'Верхние Котлы (14)': 0,
    'Нагатинская': -13.5,
    'Владыкино': -10.5,
    'Владыкино (14)': 0,
    'Стрешнево (14)': 0,
    'Деловой центр (8А)': -25,
    'Москва-Сити (14)': 7,
    'Дубровка (10)': -62,
    'Дубровка (14)': 0,
    'ЗИЛ (14)': 0,
    'ЗИЛ (16)': -20,  # https://metro2.org/msk/stations/zil-16
    'Зорге (14)': 0,
    'Октябрьское Поле': -9,
    'Измайлово (14)': 5,
    'Партизанская (3)': -9,
    'Крымская (14)': -3,
    'Крымская (16)': -22,  # https://ru.wikipedia.org/wiki/Крымская_(станция_метро)
    'Кутузовская (14)': -5,
    'Кутузовская (4)': 0,
    'Ленинский проспект (6)': -16,
    'Площадь Гагарина (14)': -5,
    'Локомотив (14)': 0,
    'Черкизовская': -9,
    'Лужники (14)': 5,
    'Спортивная': -42,
    'Москва-Сити (4А)': -25,
    'Нижегородская (11)': -21.8,
    'Нижегородская (14)': 5,
    'Нижегородская (15)': -21.8,
    'Окружная (10)': -65,
    'Окружная (14)': 0,
    'Панфиловская (14)': 0,
    'Полежаевская': -10,
    'Хорошёво (14)': 5,
    'Хорошевская': -21,
    'Шелепиха (14)': 5,
    'Шелепиха (17)': -20,
    'Шоссе Энтузиастов (14)': 5,
    'Шоссе Энтузиастов (8)': -53,
}

# Approximate outdoor transfer times published in October 2017.
# https://transport.mos.ru/mostrans/all_news/30600
HISTORIC_MINUTES = {
    'Автозаводская:Автозаводская (14)': 10,
    'Балтийская (14):Войковская': 12,
    'Ботанический сад (14):Ботанический сад (6)': 8,
    'Бульвар Рокоссовского:Бульвар Рокоссовского (14)': 8,
    'Верхние Котлы (14):Нагатинская': 10,
    'Дубровка (10):Дубровка (14)': 12,
    'Измайлово (14):Партизанская (3)': 9,
    'Лужники (14):Спортивная': 13,
    'Октябрьское Поле:Панфиловская (14)': 13,
    'Полежаевская:Хорошёво (14)': 12,
    'Шоссе Энтузиастов (14):Шоссе Энтузиастов (8)': 8,
}

WALKING_SPEED = 1.2  # m/s, https://doi.org/10.1186/s40064-016-1686-7
# 0.75 m/s along a 30-degree escalator gives 0.375 m/s vertically.
# https://rabota.transport.mos.ru/blog/kto-otvechaet-za-dvizhenie-eskalatorov-v-metro-2-klyuchevye-professii-i-5-interesnyh-faktov
VERTICAL_SPEED = 0.375
DETOUR_FACTOR = 1.25  # approximate detour from platform centre to platform centre
ACCESS_SECONDS = 90  # assumed allowance for platform access and gates


def normalized(name):
    return name.casefold().replace('ё', 'е')


def station_coordinates(station, line):
    stations = geo.STATIONS if line == '5' else getattr(geo, 'LINE' + line.replace('А', 'A'))
    name = normalized(station.removesuffix(f' ({line})'))
    return next(row for row in stations if normalized(row[0]) == name)


def estimate(a, b, lines):
    horizontal = geo.distance(station_coordinates(a, lines[a]), station_coordinates(b, lines[b])) * 1000
    # Most transfers go via street or concourse level. A direct underground
    # connection exists at Ploshchad Gagarina (https://transport.mos.ru/mostrans/all_news/26218).
    if {a, b} == {'Ленинский проспект (6)', 'Площадь Гагарина (14)'}:
        vertical = abs(ELEVATIONS[a] - ELEVATIONS[b])
    else:
        vertical = abs(ELEVATIONS[a]) + abs(ELEVATIONS[b])
    seconds = round(horizontal * DETOUR_FACTOR / WALKING_SPEED + vertical / VERTICAL_SPEED + ACCESS_SECONDS)
    return horizontal, vertical, seconds


def main():
    with (geo.ROOT / 'lines.csv').open(encoding='utf-8') as file:
        lines = {row['station']: row['line'] for row in csv.DictReader(file)}
    neighbors = json.loads((geo.ROOT / 'neibs.json').read_text(encoding='utf-8'))
    pairs = {tuple(sorted((a, b))) for a, stations in neighbors.items() for b in stations
             if lines[a] != lines[b] and '14' in (lines[a], lines[b])}
    reference = geo.reference_weights()
    output = geo.WORK / 'weights.line5-estimated.json'
    candidate = geo.experimental_weights()

    report = []
    for a, b in sorted(pairs):
        key = ':'.join((a, b))
        horizontal, vertical, seconds = estimate(a, b, lines)
        baseline = round(reference[key] * 60)
        historic = HISTORIC_MINUTES.get(key)
        candidate[key] = seconds / 60
        report.append(dict(segment=key, geographic_distance_m=round(horizontal, 1),
                           vertical_distance_m=vertical, reference_seconds=baseline,
                           estimate_seconds=seconds, error_seconds=seconds - baseline,
                           absolute_error_percent=round(abs(seconds - baseline) / baseline * 100, 2),
                           historic_official_seconds=historic * 60 if historic is not None else ''))

    with (geo.WORK / 'mcc-transfers-comparison.csv').open('w', encoding='utf-8', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=report[0].keys())
        writer.writeheader()
        writer.writerows(report)
    output.write_text(json.dumps(candidate, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

    for row in report:
        print(row)
    print('Transfer count:', len(report))
    print('Mean absolute error (seconds):', mean(abs(row['error_seconds']) for row in report))
    print('Mean absolute percentage error:', mean(row['absolute_error_percent'] for row in report))
    print('Maximum absolute error:', max(report, key=lambda row: abs(row['error_seconds'])))
    print('Maximum percentage error:', max(report, key=lambda row: row['absolute_error_percent']))
    historic_rows = [row for row in report if row['historic_official_seconds'] != '']
    print('Historic official comparison count:', len(historic_rows))
    print('Historic mean absolute error (seconds):', mean(abs(row['estimate_seconds'] - row['historic_official_seconds']) for row in historic_rows))


if __name__ == '__main__':
    main()
