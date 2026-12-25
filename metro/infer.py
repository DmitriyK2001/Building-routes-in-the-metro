from data_load import format_duration
from metro.routing import route
#import PySimpleGUI as sg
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
        #else:
            #window['-MULTILINE-'].print(line)
    try:
        trip = route(first_stop, second_stop)
    except ValueError as error:
        output_print(str(error))
        return

    def show_trip(result):
        stations = result['stations']
        output_print(f'Маршрут от ст. {stations[0]} до ст. {stations[-1]}')
        start = 0
        for transfer in result['transfers'] + [None]:
            end = stations.index(transfer['source'], start) if transfer else len(stations) - 1
            if end > start:
                direction = f' в направлении станции {stations[start + 1]}' if end > start + 1 else ''
                output_print(f'Следуйте со станции {stations[start]}{direction} до станции {stations[end]}')
            if transfer:
                destination = transfer['destination']
                if destination == stations[end]:
                    output_print('На станции Киевская смените поезд.')
                    start = end
                else:
                    output_print(f'Сделайте пересадку со станции {stations[end]} на станцию {destination}')
                    start = end + 1
        output_print(f"Время в пути составит {format_duration(result['minutes'])}")

    show_trip(trip)
    if 'alternative' in trip:
        output_print('Более быстрый маршрут с пересадками')
        show_trip(trip['alternative'])
    output_print('Доступны линии 1, 2, 3, 4, 4А, 5, 6, 7, 8, 8А, 9, 10, 11, 12, 14, 15, 16 и 17. Время в пути приблизительное. Для расчёта использованы общедоступные сведения о станциях, линиях и пересадках, в том числе данные © OpenStreetMap contributors (ODbL).')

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
