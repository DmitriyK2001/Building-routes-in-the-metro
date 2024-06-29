import pandas as pd
import json

def load_lines():
    lines_csv = pd.read_csv('lines.csv')
    del lines_csv['Unnamed: 0']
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
    with open('weights.json') as file_weights:
        weights = json.load(file_weights)
    with open('neibs.json') as file_neibs:
        neib_add = json.load(file_neibs)
    for i in neib_add:
        neib[i] = neib[i] + neib_add[i]
    return weights
