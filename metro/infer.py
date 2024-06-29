from data_load import load_lines, load_weights_neibs
from metro.algorithms.dejkstra import dejkstra, path
import PySimpleGUI as sg
import streamlit as st

def draw_route(window, lines, station, path):
    graph = window['-GRAPH-']
    graph.erase()
    graph.draw_circle((0,0), radius=10, fill_color='gray')
    graph.draw_line((0,0), (1,1), color='gray')
    graph.draw_text('Севастопольская',(0,0),color='gray')
    graph.draw_text('Чертановская',(1,1),color='gray')

def infer(first_stop: str, second_stop: str, window=None):
    def output_print(line):
        if window is None:
            print(line)
        elif window == 'web':
            st.write(line)
        else:
            window['-MULTILINE-'].print(line)
    lines, neib = load_lines()
    weight = load_weights_neibs(neib)
    if first_stop not in lines or second_stop not in lines:
        output_print('Неверно введено название одной из станций, попробуйте снова')
        return
    dist, prev = dejkstra(first_stop, neib, weight)
    now_path, sum = path(prev, second_stop, weight)
    output_print(f'Маршрут от ст. {first_stop} до ст. {second_stop}')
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
                output_print(f'Следуйте со станции {path_with_lines[line][0]} до станции {path_with_lines[line][1]}')
            else:
                output_print(f'Следуйте со станции {path_with_lines[line][0]} в направлении станции {path_with_lines[line][1]} до станции {path_with_lines[line][2]}')
        if line in change_line:
            output_print(f'Сделайте пересадку со станции {change_line[line][0]} на станцию {change_line[line][1]}')
    output_print(f'Время в пути составит {sum} мин')
    output_print('В альфа-версии программы доступны только Сокольническая, Замоскворецкая, Таганско-Краснопресненская, Серпуховско-Тимирязевская и Большая Кольцевая линии')

def infer_gui():
    layout = [
    [sg.Text("Введите начальную станцию:"), sg.Input(key='-FIRST_STOP-')],
    [sg.Text("Введите конечную станцию:"), sg.Input(key='-SECOND_STOP-')],
    [sg.Text("Информация о маршруте:", size=(50, 1))],
    [sg.Multiline(size=(70, 20), key='-MULTILINE-', autoscroll=True)],
    #[sg.Graph(canvas_size=(300, 300), graph_bottom_left=(0, 0), graph_top_right=(300, 300), key='-GRAPH-')],
    [sg.Button('Запустить'), sg.Button('Выход')]
    ]
    window = sg.Window('Маршрут', layout)
    while True:
        event, values = window.read()
        if event == 'Выход' or event == sg.WIN_CLOSED:
            break
        if event == 'Запустить':
            window['-MULTILINE-'].update(value='')
            first_stop = values['-FIRST_STOP-']
            second_stop = values['-SECOND_STOP-']
            infer(first_stop, second_stop, 'gui')
            #draw_route(window, 1, 1, 0)
    window.close()

def infer_web():
    st.title('Маршрут в метро')
    first_stop = st.text_input('Введите начальную станцию')
    second_stop = st.text_input('Введите конечную станцию')
    if st.button('Запустить'):
        infer(first_stop, second_stop, 'web')