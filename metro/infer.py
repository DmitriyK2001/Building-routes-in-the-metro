from data_load import load_lines, load_weights_neibs
from metro.algorithms.dejkstra import dejkstra, path
import PySimpleGUI as sg

def infer():
    lines, neib = load_lines()
    weight = load_weights_neibs(neib)
    first_stop = 'Зюзино'
    second_stop = 'Алтуфьево'
    if first_stop not in lines or second_stop not in lines:
        print('Неверно введено название одной из станций')
        return
    dist, prev = dejkstra(first_stop, neib, weight)
    now_path, sum = path(prev, second_stop, weight)
    print(f'Маршрут от ст. {first_stop} до ст. {second_stop}')
    path_with_lines = dict()
    actual_lines = []
    for i in now_path:
        if lines[i] not in actual_lines:
            actual_lines.append(lines[i])
    for line in actual_lines:
        path_with_lines[line] = []
    for station in now_path:
        path_with_lines[lines[station]].append(station)
    for line in path_with_lines:
        if len(path_with_lines[line]) > 3:
            path_with_lines[line] = path_with_lines[line][0:2] + [path_with_lines[line][-1]]
    new_path = []
    opt_stations = []
    for i in path_with_lines:
        opt_stations += path_with_lines[i]
    for i in now_path:
        if i in opt_stations:
            new_path.append(i)
    change_line = dict()
    if len(now_path) > 1:
        for i in range(len(now_path) - 1):
            if lines[now_path[i]] != lines[now_path[i + 1]]:
                change_line[lines[now_path[i]]] = [now_path[i], now_path[i + 1]]
    for line in actual_lines:
        if len(path_with_lines[line]) > 1:
            if len(path_with_lines[line]) == 2:
                print(f'Следуйте со станции {path_with_lines[line][0]} до станции {path_with_lines[line][1]}')
            else:
                print(f'Следуйте со станции {path_with_lines[line][0]} в направлении станции {path_with_lines[line][1]} до станции {path_with_lines[line][2]}')
        if line in change_line:
            print(f'Сделайте пересадку со станции {change_line[line][0]} на станцию {change_line[line][1]}')
    print(f'Время в пути составит {sum} мин')

def show_window():
    layout =  [[sg.Button('Маршрут',enable_events=True, key='-FUNCTION-', font='Helvetica 16')],
            [sg.Text('Результат:', size=(25, 1), key='-text-', font='Helvetica 16')]]
    window = sg.Window(layout, size=(350, 100))

    while True:
        event, values = window.read()
        if event in (sg.WIN_CLOSED, 'Exit'):
            break
        if event == '-FUNCTION-':
            infer()
    window.close()