from data_load import format_duration, load_lines, resolve_station
from metro.routing import route
from metro.localization import ROUTE_ERRORS, line_number
from metro.map_ui import localized_network
#import PySimpleGUI as sg
import streamlit as st

def draw_route(window, lines, station, path):
    graph = window['-GRAPH-']
    graph.erase()
    graph.draw_circle((0,0), radius=10, fill_color='gray')
    graph.draw_line((0,0), (1,1), color='gray')
    graph.draw_text('Севастопольская',(0,0),color='gray')
    graph.draw_text('Чертановская',(1,1),color='gray')

NOTICE = {
    'ru': 'Доступны линии 1, 2, 3, 4, 4А, 5, 6, 7, 8, 8А, 9, 10, 11, 12, 14, 15, 16 и 17. Время в пути приблизительное. Для расчёта использованы общедоступные сведения о станциях, линиях и пересадках, в том числе данные © OpenStreetMap contributors (ODbL).',
    'en': 'Supported lines: 1, 2, 3, 4, 4A, 5, 6, 7, 8, 8A, 9, 10, 11, 12, 14, 15, 16 and 17. Travel times are approximate. Estimates use publicly available information about stations, lines and transfers, including data from © OpenStreetMap contributors (ODbL).',
}


def resolve_web_station(value):
    """Accept Russian station IDs and English names, optionally with a line number."""
    value = value.strip()
    lines, _ = load_lines()
    resolved = resolve_station(value, lines)
    if resolved in lines:
        return resolved
    value = value.casefold().replace('(4а)', '(4a)').replace('(8а)', '(8a)')
    matches = []
    for station in localized_network()['stations']:
        name = station['label_en'].casefold()
        number = line_number(station['line'])
        aliases = [name, f'{name} ({number.lower()})']
        if number == '4' and station['label'] in ('Киевская', 'Смоленская', 'Арбатская', 'Александровский сад'):
            aliases.append(f'{name} (4a)')
        if value in aliases:
            matches.append(station['id'])
    return matches[0] if len(matches) == 1 else value


def infer(first_stop: str, second_stop: str, window=None, language='ru'):
    def output_print(line):
        if window is None:
            print(line)
        elif window == 'web':
            st.write(line)

    english = language == 'en'
    if window == 'web':
        first_stop = resolve_web_station(first_stop)
        second_stop = resolve_web_station(second_stop)
    try:
        trip = route(first_stop, second_stop)
    except ValueError as error:
        message = str(error)
        output_print(ROUTE_ERRORS.get(message, 'Unable to build the route.') if english else message)
        return

    labels = {station['id']: station for station in localized_network()['stations']} if english else {}

    def name(station_id):
        if not english:
            return station_id
        station = labels[station_id]
        return f"{station['label_en']} ({line_number(station['line'])})"

    def show_trip(result):
        stations = result['stations']
        output_print(f'Route from {name(stations[0])} to {name(stations[-1])}' if english else
                     f'Маршрут от ст. {stations[0]} до ст. {stations[-1]}')
        start = 0
        for transfer in result['transfers'] + [None]:
            end = stations.index(transfer['source'], start) if transfer else len(stations) - 1
            if end > start:
                if english:
                    direction = f' towards {name(stations[start + 1])}' if end > start + 1 else ''
                    output_print(f'Take the train from {name(stations[start])}{direction} to {name(stations[end])}')
                else:
                    direction = f' в направлении станции {stations[start + 1]}' if end > start + 1 else ''
                    output_print(f'Следуйте со станции {stations[start]}{direction} до станции {stations[end]}')
            if transfer:
                destination = transfer['destination']
                if destination == stations[end]:
                    output_print('Change trains at Kievskaya.' if english else 'На станции Киевская смените поезд.')
                    start = end
                else:
                    output_print(f'Transfer from {name(stations[end])} to {name(destination)}' if english else
                                 f'Сделайте пересадку со станции {stations[end]} на станцию {destination}')
                    start = end + 1
        duration = format_duration(result['minutes'], language)
        output_print(f'Estimated travel time: {duration}' if english else f'Время в пути составит {duration}')

    show_trip(trip)
    if 'alternative' in trip:
        output_print('Faster route with transfers' if english else 'Более быстрый маршрут с пересадками')
        show_trip(trip['alternative'])
    output_print(NOTICE['en' if english else 'ru'])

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
    language = st.radio('Language / Язык', ['en', 'ru'],
                        format_func=lambda code: 'English' if code == 'en' else 'Русский',
                        horizontal=True, key='metro_language')
    english = language == 'en'
    st.title('Metro route planner' if english else 'Маршрут в метро')
    st.caption('Enter a station name in English or Russian. Add a line number in parentheses for stations with the same name (e.g. Kievskaya (5)).' if english else
               'Введите название станции на русском или английском. Для одноимённых станций укажите номер линии в скобках (например, Киевская (5)).')
    # Stable widget labels preserve inputs across language changes in Streamlit.
    st.markdown('Departure station' if english else 'Начальная станция')
    first_stop = st.text_input('Departure station / Начальная станция',
                               key='metro_start', label_visibility='collapsed')
    st.markdown('Destination station' if english else 'Конечная станция')
    second_stop = st.text_input('Destination station / Конечная станция',
                                key='metro_end', label_visibility='collapsed')
    if st.button('Build route' if english else 'Запустить', key='metro_build'):
        st.session_state['metro_trip'] = (first_stop, second_stop)
    if st.session_state.get('metro_trip') == (first_stop, second_stop):
        infer(first_stop, second_stop, 'web', language)
