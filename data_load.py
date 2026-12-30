import pandas as pd
import json
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent

def load_lines():
    lines_csv = pd.read_csv(DATA_DIR / 'lines.csv')
    lines_csv['line'] = lines_csv['line'].map(lambda value: int(value) if str(value).isdigit() else value)
    lines = dict()
    for _, row in lines_csv.iterrows():
        lines[row['station']] = row['line']
    set_lines = set(lines_csv['line'].tolist())
    neib = dict()
    for line in set_lines:
        line_list = lines_csv['station'][lines_csv['line'] == line].tolist()
        neib[line_list[0]] = [line_list[1]]
        neib[line_list[-1]] = [line_list[-2]]
        for i in range(1, len(line_list) - 1):
            neib[line_list[i]] = [line_list[i + 1], line_list[i - 1]]
    return lines, neib

def load_weights_neibs(neib):
    with open(DATA_DIR / 'weights.json', encoding='utf-8') as file_weights:
        weights = json.load(file_weights)
    with open(DATA_DIR / 'neibs.json', encoding='utf-8') as file_neibs:
        neib_add = json.load(file_neibs)
    for i in neib_add:
        neib[i] = neib[i] + neib_add[i]
    return weights


def resolve_station(name, lines):
    """Allow a bare station name when no other platform shares it."""
    if name in lines:
        return name
    def normalize(value):
        return value.casefold().replace('ё', 'е').replace('(8a)', '(8а)').replace('(4a)', '(4а)')

    if normalize(name) == 'коммунарка (1)':
        return 'Новомосковская'
    if normalize(name).endswith(' (4а)'):
        shared = name.rsplit(' (', 1)[0] + ' (4)'
        if normalize(shared) in ('киевская (4)', 'смоленская (4)', 'арбатская (4)',
                                 'александровский сад (4)'):
            name = shared
    matches = [key for key, number in lines.items()
               if normalize(name) in (normalize(key.split(' (')[0]),
                                      normalize(f"{key.split(' (')[0]} ({number})"))]
    return matches[0] if len(matches) == 1 else name


def format_duration(minutes, language='ru'):
    whole, seconds = divmod(round(minutes * 60), 60)
    if language == 'en':
        return f'{whole} min' + (f' {seconds} sec' if seconds else '')
    return f'{whole} мин' + (f' {seconds} с' if seconds else '')
