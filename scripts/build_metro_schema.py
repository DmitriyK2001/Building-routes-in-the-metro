"""Build an original, editable line-position study from the supplied PDF reference.

This is a complete visual schematic for the supplied reference. Coordinates are newly
composed; no PDF paths, raster imagery, logos or type outlines are embedded.
Run from any directory with Python 3 (standard library only).
"""
from html import escape
from pathlib import Path
import csv
import json
import math
import copy

try:
    from scripts.metro_geometry import refine_geometry, sampled_quadratic_path, REVISION, SOUTHERN_ADDED_HEIGHT
except ModuleNotFoundError:
    from metro_geometry import refine_geometry, sampled_quadratic_path, REVISION, SOUTHERN_ADDED_HEIGHT

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'metro' / 'map_assets'

# Independent diagram coordinates. Ordering is for the legend, not paint order.
LINES = [
    dict(id='1', name='Сокольническая', color='#df3549',
         points=[[1260,390],[1000,650],[980,750],[940,850],[865,920],[640,1050],[570,1250],[570,1540],[650,1660]],
         ends=['Бульвар Рокоссовского','Потапово'], labels=[[1280,378,'start'],[670,1600,'start']]),
    dict(id='2', name='Замоскворецкая', color='#319653',
         points=[[620,180],[620,470],[710,650],[850,770],[960,870],[1010,975],[1020,1060],[1100,1335],[1140,1430],[1380,1610],[1480,1610]],
         ends=['Ховрино','Алма-Атинская'], labels=[[640,168,'start'],[1440,1487,'start']]),
    dict(id='3', name='Арбатско-Покровская', color='#2872bf',
         points=[[260,270],[260,800],[380,1010],[560,1010],[740,920],[960,900],[1190,760],[1500,450],[1500,270]],
         ends=['Пятницкое шоссе','Щёлковская'], labels=[[240,252,'end'],[1520,258,'start']]),
    dict(id='4', name='Филёвская', color='#47b9e3',
         points=[[350,980],[350,900],[380,870],[430,870],[500,930],[680,930],[800,900],[850,900]],
         ends=['Кунцевская','Александровский сад'], labels=[[310,985,'end'],[850,824,'middle']]),
    dict(id='4А', name='Филёвская · ответвление', color='#47b9e3',
         points=[[500,860],[500,820],[550,820],[610,900],[680,930]],
         ends=['Москва-Сити',None], labels=[[480,852,'end'],None],
         shared_route=dict(line='4',from_station='Киевская (4)',to_station='Александровский сад (4)')),
    dict(id='5', name='Кольцевая', color='#965c44',
         path='M 900 600 A 240 240 0 1 1 900 1080 A 240 240 0 1 1 900 600 Z',
         ring=True, center=[900,840], radius=240),
    dict(id='6', name='Калужско-Рижская', color='#ed791e',
         points=[[1050,180],[1050,450],[980,590],[970,650],[970,710],[1060,865],[990,960],[835,1080],[770,1290],[770,1650]],
         ends=['Медведково','Новоясеневская'], labels=[[1070,168,'start'],[750,1467,'end']]),
    dict(id='7', name='Таганско-Краснопресненская', color='#8b42a3',
         points=[[420,270],[420,550],[560,700],[640,790],[860,790],[985,810],[1120,980],[1260,1030],[1460,1185],[1550,1230],[1620,1330]],
         ends=['Планерная','Котельники'], labels=[[440,258,'start'],[1600,1358,'end']]),
    dict(id='8', name='Калининская', color='#e5b900',
         points=[[1610,570],[1510,710],[1380,880],[1150,960],[1010,960]],
         ends=['Новокосино','Третьяковская'], labels=[[1630,558,'start'],[1030,945,'start']]),
    dict(id='8А', name='Солнцевская', color='#e5b900',
         points=[[280,1630],[280,1400],[490,1290],[560,1010],[570,910],[570,820]],
         ends=['Аэропорт Внуково','Деловой центр'], labels=[[260,1498,'end'],None]),
    dict(id='9', name='Серпуховско-Тимирязевская', color='#8c969f',
         points=[[870,160],[870,480],[820,650],[880,800],[900,1050],[900,1670]],
         ends=['Алтуфьево','Бульвар Дмитрия Донского'], labels=[[890,148,'start'],[920,1677,'start']]),
    dict(id='10', name='Люблинско-Дмитровская', color='#8db62b',
         points=[[750,130],[750,240],[870,312],[1010,350],[1010,380],[950,425],[950,560],[855,680],[920,680],[1090,800],[1120,800],[1230,920],[1240,1045],[1320,1110],[1340,1200],[1400,1490],[1400,1600]],
         ends=['Физтех','Зябликово'], labels=[[730,118,'end'],[1470,1417,'start']]),
    dict(id='11', name='Большая кольцевая', color='#68c4b5',
         path='M 740 405 L 1040 405 Q 1090 405 1130 445 L 1320 600 Q 1360 640 1380 700 L 1470 940 Q 1490 1000 1455 1060 L 1360 1210 Q 1330 1260 1280 1300 L 1140 1405 Q 1105 1430 1060 1430 L 700 1430 Q 650 1430 615 1395 L 395 1175 Q 360 1140 350 1090 L 310 810 Q 300 750 325 690 L 390 530 Q 410 485 470 465 L 700 410 Q 720 405 740 405 Z', ring=True),
    dict(id='12', name='Бутовская', color='#adb3e8',
         points=[[770,1675],[810,1655],[880,1655],[880,1670],[850,1750],[850,1850],[770,1910],[710,1910]],
         ends=['Битцевский парк','Бунинская аллея'], labels=[[750,1688,'end'],[650,1706,'end']]),
    dict(id='14', name='Московское центральное кольцо', color='#e95b6a',
         path='M 900 240 A 690 560 0 1 1 899.99 240 Z', ring=True),
    dict(id='15', name='Некрасовская', color='#e567b3',
         points=[[1490,940],[1570,970],[1570,1110],[1590,1250],[1680,1310],[1680,1460]],
         ends=['Нижегородская','Некрасовка'], labels=[[1510,875,'start'],[1660,1400,'end']]),
    dict(id='16', name='Троицкая', color='#268d79',
         points=[[1000,1330],[830,1310],[790,1360],[750,1410],[650,1400],[650,1630]],
         ends=['ЗИЛ','Новомосковская'], labels=[[980,1157,'start'],[670,1517,'start']]),
    dict(id='17', name='Рублёво-Архангельская', color='#394653',
         points=[[260,570],[330,630],[420,820],[540,840]],
         terminal_position=[330,530],
         ends=['Бульвар Генерала Карбышева','Деловой центр'], labels=[[240,558,'end'],[470,866,'end']]),
]


def stations_at_heights(line_id, source, placements):
    """Attach stations and independently positioned text to a north/south path."""
    line = next(row for row in LINES if row['id'] == line_id)
    assert len(source) == len(placements), f'Review line {line_id} station placements after source changes'
    stations = []
    aliases = {
        'Савеловская': 'Савёловская', 'Коммунарка': 'Новомосковская',
        'Воробьевы горы': 'Воробьёвы горы',
        'Тропарево': 'Тропарёво', 'Красные ворота': 'Красные Ворота',
    }
    for source_id,(y,tx,ty,anchor) in zip(source,placements):
        for (x1,y1),(x2,y2) in zip(line['points'],line['points'][1:]):
            if y1 <= y <= y2:
                x = round(x1 + (x2-x1)*(y-y1)/(y2-y1), 2)
                break
        else:
            raise ValueError(f'Station {source_id} is outside line {line_id}')
        label = source_id.removesuffix(f' ({line_id})')
        label = aliases.get(label, label)
        stations.append(dict(id=source_id, label=label, line=line_id, x=x, y=y,
                             text_x=tx, text_y=ty, anchor=anchor))
    return stations


def line_one_stations():
    with (ROOT / 'lines.csv').open(encoding='utf-8', newline='') as stream:
        source = [row['station'] for row in csv.DictReader(stream) if row['line'] == '1']
    # Keep the original SVG and label-layout key stable after the routing rename.
    source = ['Коммунарка' if name == 'Новомосковская' else name for name in source]
    placements = [
        (390,1280,378,'start'), (420,1250,426,'start'),
        (450,1220,456,'start'), (480,1220,502,'start'),
        (585,1085,591,'start'), (630,1060,636,'start'),
        (680,1014,686,'start'), (730,1004,720,'start'),
        (790,984,796,'start'), (850,920,850,'end'),
        (920,835,878,'end'), (960,775,968,'end'),
        (1000,690,1020,'end'), (1080,609,1086,'end'),
        (1150,625,1156,'start'), (1220,600,1226,'start'),
        (1280,590,1290,'start'), (1330,550,1336,'end'),
        (1380,550,1386,'end'), (1420,550,1426,'end'),
        (1460,550,1466,'end'), (1500,550,1506,'end'),
        (1540,550,1546,'end'), (1570,570,1576,'end'),
        (1600,590,1606,'end'), (1630,610,1636,'end'),
        (1660,630,1666,'end'),
    ]
    assert len(source) == 27, 'Expected 27 stations on line 1'
    stations = stations_at_heights('1', source, placements)
    stations[10]['leader'] = [[865,920],[850,906],[838,906]]
    return stations


def line_three_stations():
    """All 22 stations in reference order, on our independently drawn route."""
    # Source route anchors and independent label positions. Same-name hubs
    # share a single label with their existing receiving station.
    placements = [
        ('Пятницкое шоссе',260,270,240,276,'end',True),
        ('Митино',260,340,240,346,'end',True),
        ('Волоколамская',260,410,240,416,'end',True),
        ('Мякинино',260,460,240,466,'end',True),
        ('Строгино',260,620,240,626,'end',True),
        ('Крылатское',260,740,240,746,'end',True),
        ('Молодёжная',290,852.5,270,858,'end',True),
        ('Кунцевская',350,960,310,985,'end',False),
        ('Славянский бульвар',440,1010,440,1040,'middle',True),
        ('Парк Победы',540,1010,545,1045,'start',True),
        ('Киевская',705,937.5,656,955,'end',False),
        ('Смоленская',775,916.818,750,985,'middle',True),
        ('Арбатская',860,909.091,852,944,'end',True),
        ('Площадь Революции',960,900,975,907,'start',True),
        ('Курская',1150,784.348,1150,782,'start',False),
        ('Бауманская',1240,710,1255,716,'start',True),
        ('Электрозаводская',1320,630,1365,620,'start',False),
        ('Семёновская',1390,560,1410,566,'start',True),
        ('Партизанская',1450,500,1470,520,'start',True),
        ('Измайловская',1500,440,1520,446,'start',True),
        ('Первомайская',1500,355,1520,361,'start',True),
        ('Щёлковская',1500,270,1520,276,'start',True),
    ]
    result = []
    for name,sx,sy,tx,ty,anchor,show in placements:
        x,y = closest_source_point('3',[sx,sy])
        result.append(dict(id=f'{name} (3)',label=name,line='3',x=x,y=y,
                           text_x=tx,text_y=ty,anchor=anchor,show_label=show))
    next(station for station in result if station['label']=='Смоленская')['leader'] = [[775,916.818],[775,970],[750,975]]
    assert len(result)==22
    return result


def line_ten_stations():
    """Reference station order, with existing interchange anchors retained."""
    placements = [
        ('Физтех',750,130,770,136,'start',True),
        ('Лианозово',750,160,770,166,'start',True),
        ('Яхромская',750,190,770,196,'start',True),
        ('Селигерская',750,220,770,226,'start',True),
        ('Верхние Лихоборы',775,255,795,355,'end',True),
        ('Окружная',850,300,795,310,'end',True),
        ('Петровско-Разумовская',880,314.714,890,306,'start',False),
        ('Фонвизинская',973.158,340,1050,345,'start',True),
        ('Бутырская',1010,365,1070,445,'start',True),
        ('Марьина роща',950,425,970,393,'start',False),
        ('Достоевская',950,535,970,541,'start',True),
        ('Трубная',855,680,875,675,'start',True),
        ('Сретенский бульвар',1000,736.47,1020,743,'start',True),
        ('Чкаловская',1120,800,1135,821,'start',True),
        ('Римская',1230,920,1250,926,'start',True),
        ('Крестьянская застава',1240,1045,1200,1070,'end',True),
        ('Дубровка',1320,1110,1295,1120,'end',True),
        ('Кожуховская',1330,1155,1300,1155,'end',True),
        ('Печатники',1340,1200,1345,1183,'end',False),
        ('Волжская',1366.897,1330,1385,1336,'start',True),
        ('Люблино',1378.276,1385,1400,1400,'start',True),
        ('Братиславская',1383.448,1410,1405,1425,'start',True),
        ('Марьино',1392.759,1455,1415,1461,'start',True),
        ('Борисово',1400,1500,1420,1506,'start',True),
        ('Шипиловская',1400,1550,1420,1556,'start',True),
        ('Зябликово',1400,1600,1420,1583,'start',True),
    ]
    result = []
    for name,sx,sy,tx,ty,anchor,show in placements:
        x,y = closest_source_point('10',[sx,sy])
        result.append(dict(id=f'{name} (10)',label=name,line='10',x=x,y=y,
                           text_x=tx,text_y=ty,anchor=anchor,show_label=show))
    leaders = {'Верхние Лихоборы': [[775,255],[740,280],[740,330],[795,331]],
               'Фонвизинская': [[973.158,340],[1030,340],[1045,340]],
               'Бутырская': [[1010,365],[1045,365],[1045,430],[1065,430]]}
    for station in result:
        if station['label'] in leaders:
            station['leader'] = leaders[station['label']]
    assert len(result)==26
    return result


def line_twelve_stations():
    """Seven Butovskaya stations; extend the southern arm for readable labels."""
    placements = [
        ('Битцевский парк',770,1675,750,1682,'end'),
        ('Лесопарковая',820,1655,820,1628,'middle'),
        ('Улица Старокачаловская',880,1670,860,1705,'end'),
        ('Улица Скобелевская',850,1750,870,1756,'start'),
        ('Бульвар Адмирала Ушакова',850,1820,870,1826,'start'),
        ('Улица Горчакова',800,1887.5,820,1893,'start'),
        ('Бунинская аллея',710,1910,690,1916,'end'),
    ]
    result = []
    for name,sx,sy,tx,ty,anchor in placements:
        x,y = closest_source_point('12',[sx,sy])
        result.append(dict(id=f'{name} (12)',label=name,line='12',x=x,y=y,
                           text_x=tx,text_y=ty,anchor=anchor))
    result[2]['leader'] = [[880,1670],[875,1688],[860,1693]]
    assert len(result)==7
    return result


def line_eight_stations():
    """The eastern Kalininskaya segment, independent of line 8А."""
    placements = [
        ('Третьяковская',1010,960,1030,938,'start',False),
        ('Марксистская',1100,960,1125,905,'start',True),
        ('Площадь Ильича',1240,930,1260,961,'start',True),
        ('Авиамоторная',1450,788,1395,760,'end',False),
        ('Шоссе Энтузиастов',1540,668,1565,690,'start',True),
        ('Перово',1560,640,1600,646,'start',True),
        ('Новогиреево',1585,605,1625,611,'start',True),
        ('Новокосино',1610,570,1630,576,'start',True),
    ]
    result = []
    for name,sx,sy,tx,ty,anchor,show in placements:
        x,y = closest_source_point('8',[sx,sy])
        result.append(dict(id=f'{name} (8)',label=name,line='8',x=x,y=y,
                           text_x=tx,text_y=ty,anchor=anchor,show_label=show))
    result[1]['leader'] = [[1100,960],[1115,920],[1125,915]]
    assert len(result)==8
    return result


def line_eight_a_stations():
    """All 14 Solntsevskaya stations, kept separate from eastern line 8."""
    placements = [
        ('Деловой центр',570,820,585,813,'start',True),
        ('Парк Победы',540,1010,545,1045,'start',False),
        ('Минская',546.25,1065,526,1071,'end',True),
        ('Ломоносовский проспект',530,1130,510,1110,'end',True),
        ('Раменки',510,1210,490,1190,'end',True),
        ('Мичуринский проспект',490,1290,520,1255,'start',False),
        ('Озёрная',420,1326.667,400,1333,'end',True),
        ('Говорово',330,1373.81,310,1380,'end',True),
        ('Солнцево',280,1410,260,1416,'end',True),
        ('Боровское шоссе',280,1450,260,1456,'end',True),
        ('Новопеределкино',280,1490,260,1496,'end',True),
        ('Рассказовка',280,1530,260,1536,'end',True),
        ('Пыхтино',280,1580,260,1586,'end',True),
        ('Аэропорт Внуково',280,1630,260,1636,'end',True),
    ]
    result = []
    for name,sx,sy,tx,ty,anchor,show in placements:
        x,y = closest_source_point('8А',[sx,sy])
        result.append(dict(id=f'{name} (8А)',label=name,line='8А',x=x,y=y,
                           text_x=tx,text_y=ty,anchor=anchor,show_label=show))
    assert len(result)==14
    return result


def line_four_stations():
    """Eleven main-route stations; branch shares Киевская and the central trunk."""
    placements = [
        ('Кунцевская',350,980,310,985,'end',True),
        ('Пионерская',350,940,330,946,'end',True),
        ('Филёвский парк',350,900,330,906,'end',True),
        ('Багратионовская',380,870,380,835,'middle',True),
        ('Фили',430,870,430,900,'middle',True),
        ('Кутузовская',530,930,520,880,'start',True),
        ('Студенческая',610,930,620,910,'start',True),
        ('Киевская',680,930,656,955,'end',False),
        ('Смоленская',745,913.75,735,890,'end',True),
        ('Арбатская',815,900,815,857,'middle',True),
        ('Александровский сад',850,900,850,824,'middle',True),
    ]
    result = []
    for name,sx,sy,tx,ty,anchor,show in placements:
        x,y = closest_source_point('4',[sx,sy])
        result.append(dict(id=f'{name} (4)',label=name,line='4',x=x,y=y,
                           text_x=tx,text_y=ty,anchor=anchor,show_label=show))
    result[3]['leader'] = [[380,870],[380,845]]
    result[5]['leader'] = [[530,930],[520,900],[520,890]]
    result[9]['leader'] = [[815,900],[815,870]]
    assert len(result)==11
    return result


def line_four_a_stations():
    # From the outer terminal toward the shared Киевская–центр trunk.
    return [dict(id='Москва-Сити (4А)',label='Москва-Сити',line='4А',
                 x=500,y=860,text_x=480,text_y=852,anchor='end'),
            dict(id='Деловой центр (4А)',label='Деловой центр',line='4А',
                 x=550,y=820,text_x=585,text_y=813,anchor='start',show_label=False)]


def line_fifteen_stations():
    """Eight Nekrasovskaya stations in reference order."""
    placements = [
        ('Нижегородская',1490,940,1530,920,'start',False),
        ('Стахановская',1570,1010,1590,1016,'start',True),
        ('Окская',1570,1060,1590,1066,'start',True),
        ('Юго-Восточная',1575.714,1150,1596,1156,'start',True),
        ('Косино',1590,1250,1610,1256,'start',True),
        ('Улица Дмитриевского',1680,1310,1655,1340,'start',True),
        ('Лухмановская',1680,1390,1665,1393,'end',True),
        ('Некрасовка',1680,1460,1665,1466,'end',True),
    ]
    result = []
    for name,sx,sy,tx,ty,anchor,show in placements:
        x,y = closest_source_point('15',[sx,sy])
        result.append(dict(id=f'{name} (15)',label=name,line='15',x=x,y=y,
                           text_x=tx,text_y=ty,anchor=anchor,show_label=show))
    assert len(result)==8
    return result


def line_fourteen_stations():
    """All 31 MCC stations clockwise; existing interchange anchors are retained."""
    placements = [
        ('Окружная',263,795,310,'end',False),
        ('Владыкино',268.5,915,225,'start',False),
        ('Ботанический сад',284,1070,267,'start',False),
        ('Ростокино',294,1180.648,318.415,'end',True),
        ('Белокаменная',304,1305.843,345.739,'start',True),
        ('Бульвар Рокоссовского',316.5,1375,365,'start',False),
        ('Локомотив',319,1380.75,462.607,'start',True),
        ('Измайлово',326.5,1510,485,'start',True),
        ('Соколиная Гора',337,1535.148,606.104,'end',True),
        ('Шоссе Энтузиастов',347,1565,690,'start',False),
        ('Андроновка',2,1545.802,835.907,'end',True),
        ('Нижегородская',17,1530,920,'start',False),
        ('Новохохловская',26.0,1382.88,1061.852,'start',True),
        ('Угрешская',28.5,1346.767,1061.755,'end',True),
        ('Дубровка',35,1295,1120,'end',False),
        ('Автозаводская',math.degrees(math.acos(220/690)),1140,1305,'start',True),
        ('ЗИЛ',82.0,985.12,1384.55,'start',True),
        ('Верхние Котлы',89.0,912.042,1309.915,'end',True),
        ('Крымская',96,838.784,1366.932,'start',True),
        ('Площадь Гагарина',102,730,1345,'end',True),
        ('Лужники',130,537.864,1198.985,'start',True),
        ('Кутузовская',164,550,900,'start',False),
        ('Москва-Сити',174,480,852,'end',False),
        ('Шелепиха',188,386.065,738.427,'end',True),
        ('Хорошёво',208,365,565,'end',True),
        ('Зорге',216,380.512,460.84,'end',True),
        ('Панфиловская',224.0,271.779,400.991,'start',True),
        ('Стрешнево',237.0,625.246,320.344,'start',True),
        ('Балтийская',None,580,245,'end',True),
        ('Коптево',256.5,738.923,285.473,'start',True),
        ('Лихоборы',258,789.268,282.237,'start',True),
    ]
    result = []
    for name,angle,tx,ty,anchor,show in placements:
        seed = [600,800-560*math.sqrt(1-(300/690)**2)] if angle is None else mcc_point(angle)
        x,y = closest_source_point('14',seed)
        if name=='Балтийская':
            x,y = 600,round(seed[1],2)
        elif name=='Автозаводская':
            x,y = seed
        result.append(dict(id=f'{name} (14)',label=name,line='14',x=x,y=y,
                           angle_degrees=angle,text_x=tx,text_y=ty,anchor=anchor,show_label=show))
    for station in result:
        if station['label'] not in {'Бульвар Рокоссовского', 'Шоссе Энтузиастов', 'Измайлово', 'Балтийская', 'Москва-Сити', 'Окружная', 'Хорошёво', 'Нижегородская', 'Площадь Гагарина', 'Владыкино', 'Ботанический сад', 'Автозаводская', 'Кутузовская', 'Дубровка'}:
            station['leader'] = [[station['x'],station['y']],
                                 [station['text_x'],station['text_y']-13]]
    assert len(result)==31
    return result


def line_sixteen_stations():
    """The eleven Troitskaya stations shown in the supplied reference."""
    placements = [
        ('ЗИЛ',1000,1330,1020,1378,'start',False),
        ('Крымская',850,1312.353,830,1340,'end',False),
        ('Академическая',790,1360,790,1366,'start',False),
        ('Вавиловская',750,1410,735,1430,'end',True),
        ('Новаторская',650,1400,670,1426,'start',False),
        ('Университет Дружбы Народов',650,1475,670,1485,'start',True),
        ('Генерала Тюленева',650,1515,670,1535,'start',True),
        ('Тютчевская',650,1550,670,1580,'start',True),
        ('Корниловская',650,1580,670,1610,'start',True),
        ('Коммунарка',650,1605,670,1640,'start',True),
        ('Новомосковская',650,1630,670,1636,'start',False),
    ]
    result = []
    for name,sx,sy,tx,ty,anchor,show in placements:
        x,y = closest_source_point('16',[sx,sy])
        result.append(dict(id=f'{name} (16)',label=name,line='16',x=x,y=y,
                           text_x=tx,text_y=ty,anchor=anchor,show_label=show))
    for station in result:
        if station.get('show_label'):
            station['leader'] = [[station['x'],station['y']],
                                 [station['text_x'],station['text_y']-13]]
    assert len(result)==11
    return result


def line_seventeen_stations():
    """The five Rublyovo-Arkhangelskaya stations in the supplied reference."""
    placements = [
        ('Бульвар Генерала Карбышева',260,570,240,558,'end',True),
        ('Народное Ополчение',330,630,375,638,'start',False),
        ('Звенигородская',345,660,365,680,'start',True),
        ('Шелепиха',370,714.444,360,730,'end',False),
        ('Деловой центр',540,840,585,813,'start',False),
    ]
    result = []
    for name,sx,sy,tx,ty,anchor,show in placements:
        x,y = closest_source_point('17',[sx,sy])
        result.append(dict(id=f'{name} (17)',label=name,line='17',x=x,y=y,
                           text_x=tx,text_y=ty,anchor=anchor,show_label=show))
    # Correct the old overview placeholder without moving its interchange.
    result[3]['previous_map_id'] = 'Москва-Сити (17)'
    assert len(result)==5
    return result


def line_nine_stations():
    """Place the ordered source stations on the new line geometry.

    Source IDs are retained for future routing integration. Display labels use
    conventional spelling without the routing database's line suffix.
    """
    with (ROOT / 'lines.csv').open(encoding='utf-8', newline='') as stream:
        source = [row['station'] for row in csv.DictReader(stream) if row['line'] == '9']
    # Deliberate station spacing: northern and southern ring crossings are
    # anchors; labels can be moved independently without moving a station.
    placements = [
        (160,890,166,'start'), (187,890,193,'start'),
        (214,890,220,'start'), (241,890,247,'start'),
        (300,890,306,'start'), (345,890,351,'start'),
        (375,890,381,'start'), (405,830,435,'end'),
        (610,810,602,'end'), (700,816,690,'end'),
        (800,900,778,'start'), (900,906,884,'start'),
        (990,875,996,'end'), (1080,948,1086,'start'),
        (1200,920,1206,'start'), (1360,920,1366,'start'),
        (1390,920,1396,'start'), (1415,880,1390,'end'),
        (1430,940,1443,'start'), (1470,920,1476,'start'),
        (1510,920,1516,'start'), (1550,920,1556,'start'),
        (1590,920,1596,'start'), (1630,920,1636,'start'),
        (1670,920,1676,'start'),
    ]
    assert len(source) == len(placements) == 25, 'Review line 9 station placements after source changes'
    return stations_at_heights('9', source, placements)


def line_five_stations():
    """Clockwise station sequence on the independently drawn circle.

    Line 5 is not in the routing CSV. Names and sequence follow the supplied
    reference; angles describe our new layout, not source PDF coordinates.
    """
    line = next(row for row in LINES if row['id'] == '5')
    # name, angle clockwise from east, text x/y, alignment.
    placements = [
        ('Белорусская',225,690,635,'end'),
        ('Новослободская',258,870,582,'start'),
        ('Проспект Мира',285,980,614,'start'),
        ('Комсомольская',305,1060,636,'start'),
        ('Курская',345,1170,765,'start'),
        ('Таганская',35,1118,1024,'start'),
        ('Павелецкая',65,1040,1070,'start'),
        ('Добрынинская',85,940,1110,'start'),
        ('Октябрьская',110,798,1104,'end'),
        ('Парк культуры',143,690,1020,'end'),
        ('Киевская',153,656,955,'end'),
        ('Краснопресненская',190,640,777,'end'),
    ]
    cx,cy = line['center']
    stations = []
    for name,angle,tx,ty,anchor in placements:
        radians = math.radians(angle)
        stations.append(dict(id=f'{name} (5)', label=name, line='5',
                             x=round(cx+line['radius']*math.cos(radians),2),
                             y=round(cy+line['radius']*math.sin(radians),2),
                             angle_degrees=angle, text_x=tx, text_y=ty, anchor=anchor,
                             show_label=name not in {'Комсомольская','Парк культуры'}))
    return stations


def line_seven_stations():
    """Northwest to southeast; CSV ordering runs in the opposite direction."""
    with (ROOT / 'lines.csv').open(encoding='utf-8', newline='') as stream:
        source = [row['station'] for row in csv.DictReader(stream) if row['line'] == '7'][::-1]
    # Segment index and fraction along that segment allow horizontal sections
    # and bind each station to the purple path as its geometry is refined.
    placements = [
        (0,0,440,276,'start'), (0,1/7,440,316,'start'),
        (0,2/7,440,356,'start'), (0,3/7,440,396,'start'),
        (0,4/7,440,436,'start'), (0,5/7,440,476,'start'),
        (0,6/7,440,516,'start'), (1,1/3,486,606,'start'),
        (2,0,540,706,'end'), (3,0,620,750,'end'),
        (4,0,840,758,'end'), (5,0,1005,820,'start'),
        (5,75/170,1085,880,'start'), (6,0,1118,1024,'start'),
        (7,0,1280,1036,'start'), (7,0.3,1340,1082,'start'),
        (7,0.6,1440,1140,'start'), (7,0.9,1460,1176,'start'),
        (8,1/3,1470,1235,'end'), (8,7/9,1550,1226,'start'),
        (9,1/7,1550,1285,'end'), (9,4/7,1610,1293,'start'),
        (9,1,1600,1350,'end'),
    ]
    assert len(source) == len(placements) == 23, 'Review line 7 placements after source changes'
    line = next(row for row in LINES if row['id'] == '7')
    stations = []
    for source_id,(segment,fraction,tx,ty,anchor) in zip(source,placements):
        a,b = line['points'][segment:segment+2]
        name = source_id.removesuffix(' (7)')
        stations.append(dict(id=source_id, label=name, line='7',
                             x=round(a[0]+fraction*(b[0]-a[0]),2),
                             y=round(a[1]+fraction*(b[1]-a[1]),2),
                             segment=segment, fraction=fraction,
                             text_x=tx, text_y=ty, anchor=anchor,
                             show_label=name != 'Таганская'))
    stations[9]['leader'] = [[640,790],[630,758],[624,756]]
    return stations


def line_two_stations():
    with (ROOT / 'lines.csv').open(encoding='utf-8', newline='') as stream:
        source = [row['station'] for row in csv.DictReader(stream) if row['line'] == '2']
    placements = [
        (180,640,186,'start'), (208,640,214,'start'),
        (236,640,242,'start'), (264,640,270,'start'),
        (295,640,301,'start'), (340,640,346,'start'),
        (385,640,391,'start'), (430,600,410,'end'),
        (650,690,635,'end'), (710,760,716,'end'),
        (770,830,738,'end'), (870,975,868,'start'),
        (975,1035,998,'start'), (1060,1040,1070,'start'),
        (1335,1080,1341,'end'), (1375,1140,1381,'start'),
        (1400,1155,1410,'start'), (1430,1165,1443,'start'),
        (1470,1215,1476,'start'), (1505,1260,1511,'start'),
        (1540,1308,1546,'start'), (1575,1310,1585,'end'),
        (1610,1360,1645,'end'), (1610,1500,1616,'start'),
    ]
    assert len(source) == len(placements) == 24, 'Review line 2 placements after source changes'
    stations = stations_at_heights('2', source, placements)
    # Both southern terminals are on the horizontal branch; height alone is
    # insufficient to locate the final one.
    stations[-1]['x'] = 1480
    for station in stations:
        if station['label'] in {'Белорусская', 'Павелецкая'}:
            station['show_label'] = False
    stations[10]['leader'] = [[850,770],[846,750],[836,744]]
    return stations


def line_six_stations():
    """All 24 stations in reference order; line 6 is absent from the CSV."""
    names = [
        'Медведково','Бабушкинская','Свиблово','Ботанический сад','ВДНХ',
        'Алексеевская','Рижская','Проспект Мира','Сухаревская','Тургеневская',
        'Китай-город','Третьяковская','Октябрьская','Шаболовская',
        'Ленинский проспект','Академическая','Профсоюзная','Новые Черёмушки',
        'Калужская','Беляево','Коньково','Тёплый Стан','Ясенево','Новоясеневская',
    ]
    placements = [
        (180,1070,186,'start'), (207,1070,213,'start'),
        (234,1070,240,'start'), (265,1030,280,'end'),
        (315,1070,321,'start'), (365,1070,363,'start'),
        (425,1085,390,'start'), (590,980,614,'start'),
        (650,950,660,'end'), (710,940,690,'end'),
        (865,1085,880,'start'), (960,1030,938,'start'),
        (1080,798,1104,'end'), (1200,775,1195,'end'),
        (1330,790,1308,'start'), (1360,680,1375,'start'),
        (1390,750,1396,'end'), (1420,790,1430,'start'),
        (1450,750,1456,'end'), (1490,790,1530,'start'),
        (1530,790,1555,'start'), (1570,790,1580,'start'),
        (1610,790,1605,'start'), (1650,790,1680,'start'),
    ]
    assert len(names)==len(placements)==24
    stations = stations_at_heights('6',[f'{name} (6)' for name in names],placements)
    shared = {'Рижская','Проспект Мира','Китай-город','Октябрьская'}
    for station in stations:
        station['show_label'] = station['label'] not in shared
    stations[15]['leader'] = [[stations[15]['x'],stations[15]['y']],
                               [stations[15]['text_x'],stations[15]['text_y']-13]]
    stations[13]['leader'] = [[770,1360],[758,1358]]
    return stations


def mcc_point(degrees):
    """Independent MCC curve, brought alongside the two BKL interchange hubs."""
    angle = math.radians(degrees)
    x,y = 900+690*math.cos(angle),800+560*math.sin(angle)
    west_delta = (degrees-180+180)%360-180
    east_delta = (degrees-30+180)%360-180
    if abs(west_delta)<60:
        x += 170*math.cos(west_delta*math.pi/120)**2
    if abs(east_delta)<45:
        x -= 140*math.cos(east_delta*math.pi/90)**2
    city_delta = (degrees-168+180)%360-180
    if abs(city_delta)<24:
        x += 100*math.cos(city_delta*math.pi/48)**2
    luzhniki_delta = (degrees-130+180)%360-180
    if abs(luzhniki_delta)<15:
        x += 70*math.cos(luzhniki_delta*math.pi/30)**2
    return [x,y]


def closest_source_point(line_id,seed):
    line = next(line for line in LINES if line['id']==line_id)
    if line_id=='11':
        points = sampled_quadratic_path(line['path'])
    elif line_id=='14':
        points = [mcc_point(angle/2) for angle in range(721)]
    else:
        points = line['points']
    candidates = []
    for a,b in zip(points,points[1:]):
        delta = [b[d]-a[d] for d in (0,1)]
        length = sum(value*value for value in delta)
        t = max(0,min(1,sum((seed[d]-a[d])*delta[d] for d in (0,1))/length)) if length else 0
        point = [a[d]+t*delta[d] for d in (0,1)]
        candidates.append((sum((point[d]-seed[d])**2 for d in (0,1)),point))
    return min(candidates,key=lambda value:value[0])[1]


def line_eleven_stations():
    """The 29-station closed ring in CSV order; the former branch is line 17."""
    # Name: approximate route anchor, independent label anchor, alignment.
    placements = {
        'Электрозаводская': (1333,620,1365,620,'start'),
        'Сокольники': (1190,500,1220,502,'start'),
        'Рижская': (1065,410,1085,390,'start'),
        'Марьина роща': (950,405,970,393,'start'),
        'Савёловская': (850,405,890,411,'start'),
        'Петровский парк': (640,465-(640-470)*55/230,660,445,'start'),
        'ЦСКА': (530,451,560,436,'start'),
        'Хорошёвская': (400,510,380,500,'end'),
        'Народное Ополчение': (355,615,375,638,'start'),
        'Мнёвники': (310,752.5,290,765,'end'),
        'Терехово': (320,880,300,892,'end'),
        'Кунцевская': (334,980,310,985,'end'),
        'Давыдково': (366.25,1136.25,346,1142,'end'),
        'Аминьевская': (430,1210,410,1216,'end'),
        'Мичуринский проспект': (500,1280,520,1255,'start'),
        'Проспект Вернадского': (560,1340,550,1336,'end'),
        'Новаторская': (650,1420,585,1460,'start'),
        'Воронцовская': (780,1430,800,1475,'start'),
        'Зюзино': (845,1430,845,1510,'middle'),
        'Каховская': (920,1430,980,1415,'start'),
        'Варшавская': (1040,1430,1010,1385,'start'),
        'Каширская': (1140,1405,1165,1443,'start'),
        'Кленовый бульвар': (1250,1322.5,1290,1370,'start'),
        'Нагатинский Затон': (1325,1257.5,1300,1270,'end'),
        'Печатники': (1360,1210,1345,1183,'end'),
        'Текстильщики': (1410,1131,1440,1140,'start'),
        'Нижегородская': (1470,940,1530,920,'start'),
        'Авиамоторная': (1410,780,1395,760,'end'),
        'Лефортово': (1372,680,1350,680,'end'),
    }
    aliases = {'Савеловская':'Савёловская','Хорошевская':'Хорошёвская',
               'Народное ополчение':'Народное Ополчение','Мневники':'Мнёвники'}
    shared = {'Сокольники','Савёловская','Кунцевская','Проспект Вернадского',
              'Каширская','Текстильщики'}
    with (ROOT / 'lines.csv').open(encoding='utf-8',newline='') as stream:
        source = [row['station'] for row in csv.DictReader(stream) if row['line']=='11']
    assert len(source)==len(placements)==29
    stations = []
    for routing_id in source:
        name = routing_id.removesuffix(' (11)')
        name = aliases.get(name,name)
        sx,sy,tx,ty,anchor = placements[name]
        x,y = closest_source_point('11',[sx,sy])
        stations.append(dict(id=f'{name} (11)', routing_id=routing_id, label=name,line='11',
                             x=x,y=y,text_x=tx,text_y=ty,anchor=anchor,
                             show_label=name not in shared))
    for station in stations:
        if station['label']=='Каховская':
            station['leader'] = [[station['x'],station['y']],[965,1420],[974,1420]]
        elif station['label']=='Новаторская':
            station['leader'] = [[station['x'],station['y']],[580,1448],[580,1452]]
    return stations


def expand_point(point):
    """Continuous monotone axis expansion: preserve line order and crossings.

    The entire original circle falls inside a uniform affine region. Its radius
    becomes 440 instead of 240, while distant north/west arms stay in place.
    """
    def axis(value,lower,upper):
        if value <= lower:
            return value
        if value >= upper:
            return value+400
        return lower+(value-lower)*11/6
    return [round(axis(point[0],660,1140),3),round(axis(point[1],600,1080),3)]


def expand_polyline(points):
    # Split at warp boundaries so straight source segments and their station
    # markers undergo exactly the same piecewise affine transformation.
    result = []
    for a,b in zip(points,points[1:]):
        fractions = {0.,1.}
        for dimension,boundaries in [(0,(660,1140)),(1,(600,1080))]:
            delta = b[dimension]-a[dimension]
            if delta:
                fractions.update((boundary-a[dimension])/delta for boundary in boundaries
                                 if 0 < (boundary-a[dimension])/delta < 1)
        for fraction in sorted(fractions):
            point = expand_point([a[0]+fraction*(b[0]-a[0]),a[1]+fraction*(b[1]-a[1])])
            if not result or point != result[-1]:
                result.append(point)
    return result


def expanded_network(station_sets):
    lines = copy.deepcopy(LINES)
    for line in lines:
        line_id = line['id']
        if line_id == '5':
            line['center'] = expand_point(line['center'])
            line['radius'] = 440
            line['path'] = 'M 1100 600 A 440 440 0 1 1 1100 1480 A 440 440 0 1 1 1100 600 Z'
        elif line_id in {'11','14'}:
            if line_id == '11':
                source = sampled_quadratic_path(line['path'])
            else:
                source = [mcc_point(angle/2) for angle in range(721)]
            line['points'] = expand_polyline(source)
            line['path'] = 'M '+' L '.join(f'{x} {y}' for x,y in line['points'])+' Z'
        else:
            line['points'] = expand_polyline(line['points'])
        if 'labels' in line:
            line['labels'] = [expand_point(label[:2])+[label[2]] if label else None for label in line['labels']]
        if line_id in station_sets:
            line['stations'] = copy.deepcopy(station_sets[line_id])
            line['station_coverage'] = 'complete'
            for station in line['stations']:
                if 'segment' in station:
                    station['source_segment'] = station.pop('segment')
                    station['source_fraction'] = station.pop('fraction')
                station['x'],station['y'] = expand_point([station['x'],station['y']])
                station['text_x'],station['text_y'] = expand_point([station['text_x'],station['text_y']])
                if 'leader' in station:
                    station['leader'] = expand_polyline(station['leader'])
            if line_id == '5':
                # Avoid accumulating the pre-expansion coordinate rounding.
                for station in line['stations']:
                    angle = math.radians(station['angle_degrees'])
                    station['x'] = round(1100+440*math.cos(angle),3)
                    station['y'] = round(1040+440*math.sin(angle),3)
    return lines, {line['id']:line['stations'] for line in lines if 'stations' in line}


def build(use_label_layout=True):
    station_sets = {'1': line_one_stations(), '2': line_two_stations(), '3': line_three_stations(), '4': line_four_stations(), '4А': line_four_a_stations(), '5': line_five_stations(), '6': line_six_stations(),
                    '7': line_seven_stations(), '8': line_eight_stations(), '8А': line_eight_a_stations(), '9': line_nine_stations(), '10': line_ten_stations(), '11': line_eleven_stations(), '12': line_twelve_stations(), '14': line_fourteen_stations(), '15': line_fifteen_stations(), '16': line_sixteen_stations(), '17': line_seventeen_stations()}
    lines,station_sets = expanded_network(station_sets)
    lines = refine_geometry(lines, OUT / 'moscow-metro-schema-label-layout.json' if use_label_layout else None)
    station_sets = {line['id']:line['stations'] for line in lines}
    transfers = [dict(id='transfer-1-9', source=dict(line='1',station='Библиотека имени Ленина'),
                      destination=dict(line='9',station='Боровицкая')),
                 dict(id='transfer-1-5-komsomolskaya', source=dict(line='1',station='Комсомольская (1)'),
                      destination=dict(line='5',station='Комсомольская (5)')),
                 dict(id='transfer-1-5-park-kultury', source=dict(line='1',station='Парк культуры (1)'),
                      destination=dict(line='5',station='Парк культуры (5)')),
                 dict(id='transfer-5-9-novoslobodskaya', source=dict(line='5',station='Новослободская (5)'),
                      destination=dict(line='9',station='Менделеевская')),
                 dict(id='transfer-5-9-dobryninskaya', source=dict(line='5',station='Добрынинская (5)'),
                      destination=dict(line='9',station='Серпуховская')),
                 dict(id='transfer-1-7-lubyanka', source=dict(line='1',station='Лубянка'),
                      destination=dict(line='7',station='Кузнецкий Мост')),
                 dict(id='transfer-5-7-krasnopresnenskaya', source=dict(line='5',station='Краснопресненская (5)'),
                      destination=dict(line='7',station='Баррикадная')),
                 dict(id='transfer-5-7-taganskaya', source=dict(line='5',station='Таганская (5)'),
                      destination=dict(line='7',station='Таганская (7)')),
                 dict(id='transfer-7-9-pushkinskaya', source=dict(line='7',station='Пушкинская'),
                      destination=dict(line='9',station='Чеховская'))]
    for other_line,source_id,destination_id,key,kind in [
        ('1','Театральная','Охотный ряд','teatralnaya','metro'),
        ('3','Театральная','Площадь Революции (3)','revolyutsii','metro'),
        ('5','Белорусская (2)','Белорусская (5)','belorusskaya','metro'),
        ('5','Павелецкая (2)','Павелецкая (5)','paveletskaya','metro'),
        ('6','Новокузнецкая','Третьяковская (6)','tretyakovskaya-6','metro'),
        ('7','Тверская','Пушкинская','tverskaya-pushkinskaya','metro'),
        ('8','Новокузнецкая','Третьяковская (8)','tretyakovskaya-8','metro'),
        ('9','Тверская','Чеховская','tverskaya-chekhovskaya','metro'),
        ('10','Красногвардейская','Зябликово (10)','zyablikovo','metro'),
        ('11','Динамо','Петровский парк (11)','petrovsky-park','metro'),
        ('11','Каширская (2)','Каширская (11)','kashirskaya','metro'),
        ('14','Войковская','Балтийская (14)','baltiyskaya','walk'),
        ('14','Автозаводская','Автозаводская (14)','avtozavodskaya','walk'),
    ]:
        transfers.append(dict(id=f'transfer-2-{other_line}-{key}',
                              source=dict(line='2',station=source_id),
                              destination=dict(line=other_line,station=destination_id),kind=kind))
    for name,other_line,destination_id,key,kind in [
        ('Сокольники','1','Сокольники (1)','sokolniki','metro'),
        ('Проспект Вернадского','1','Проспект Вернадского (1)','vernadskogo','metro'),
        ('Электрозаводская','3','Электрозаводская (3)','elektrozavodskaya','metro'),
        ('Кунцевская','3','Кунцевская (3)','kuntsevskaya-3','metro'),
        ('Кунцевская','4','Кунцевская (4)','kuntsevskaya-4','metro'),
        ('Рижская','6','Рижская (6)','rizhskaya','metro'),
        ('Воронцовская','6','Калужская (6)','kaluzhskaya','metro'),
        ('Хорошёвская','7','Полежаевская','polezhaevskaya','metro'),
        ('Текстильщики','7','Текстильщики (7)','tekstilshchiki','metro'),
        ('Авиамоторная','8','Авиамоторная (8)','aviamotornaya','metro'),
        ('Мичуринский проспект','8А','Мичуринский проспект (8А)','michurinsky','metro'),
        ('Савёловская','9','Савеловская (9)','savyolovskaya','metro'),
        ('Каховская','9','Севастопольская','sevastopolskaya','metro'),
        ('Марьина роща','10','Марьина роща (10)','maryina-roshcha','metro'),
        ('Печатники','10','Печатники (10)','pechatniki','metro'),
        ('Хорошёвская','14','Хорошёво (14)','khoroshyovo','walk'),
        ('Нижегородская','14','Нижегородская (14)','nizhegorodskaya-mcc','walk'),
        ('Нижегородская','15','Нижегородская (15)','nizhegorodskaya-15','metro'),
        ('Новаторская','16','Новаторская (16)','novatorskaya','metro'),
        ('Народное Ополчение','17','Народное Ополчение (17)','narodnoe-opolchenie','metro'),
    ]:
        transfers.append(dict(id=f'transfer-11-{other_line}-{key}',
                              source=dict(line='11',station=f'{name} (11)'),
                              destination=dict(line=other_line,station=destination_id),kind=kind))
    for name,other_line,destination_id,key,kind in [
        ('Ботанический сад','14','Ботанический сад (14)','botanichesky-sad','walk'),
        ('Проспект Мира','5','Проспект Мира (5)','prospekt-mira','metro'),
        ('Тургеневская','1','Чистые пруды','chistye-prudy','metro'),
        ('Тургеневская','10','Сретенский бульвар (10)','sretensky-bulvar','metro'),
        ('Китай-город','7','Китай-город (7)','kitay-gorod','metro'),
        ('Третьяковская','8','Третьяковская (8)','tretyakovskaya','metro'),
        ('Октябрьская','5','Октябрьская (5)','oktyabrskaya','metro'),
        ('Ленинский проспект','14','Площадь Гагарина (14)','ploshchad-gagarina','walk'),
        ('Академическая','16','Академическая (16)','akademicheskaya','metro'),
        ('Новоясеневская','12','Битцевский парк (12)','bitsevsky-park','metro'),
    ]:
        transfers.append(dict(id=f'transfer-6-{other_line}-{key}',
                              source=dict(line='6',station=f'{name} (6)'),
                              destination=dict(line=other_line,station=destination_id),kind=kind))
    for name,other_line,destination_id,key,kind in [
        ('Кунцевская','4','Кунцевская (4)','kuntsevskaya','metro'),
        ('Парк Победы','8А','Парк Победы (8А)','park-pobedy','metro'),
        ('Киевская','4','Киевская (4)','kievskaya-4','metro'),
        ('Киевская','5','Киевская (5)','kievskaya-5','metro'),
        ('Арбатская','1','Библиотека имени Ленина','biblioteka-lenina','metro'),
        ('Арбатская','4','Александровский сад (4)','alexandrovsky-sad','metro'),
        ('Арбатская','9','Боровицкая','borovitskaya','metro'),
        ('Курская','5','Курская (5)','kurskaya','metro'),
        ('Курская','10','Чкаловская (10)','chkalovskaya','metro'),
        ('Партизанская','14','Измайлово (14)','izmaylovo','walk'),
    ]:
        transfers.append(dict(id=f'transfer-3-{other_line}-{key}',
                              source=dict(line='3',station=f'{name} (3)'),
                              destination=dict(line=other_line,station=destination_id),kind=kind))
    for name,other_line,destination_id,key,kind in [
        ('Окружная','14','Окружная (14)','okruzhnaya','walk'),
        ('Петровско-Разумовская','9','Петровско-Разумовская (9)','petrovsko-razumovskaya','metro'),
        ('Трубная','9','Цветной бульвар','trubnaya','metro'),
        ('Сретенский бульвар','1','Чистые пруды','chistye-prudy','metro'),
        ('Чкаловская','5','Курская (5)','kurskaya','metro'),
        ('Римская','8','Площадь Ильича (8)','rimskaya','metro'),
        ('Крестьянская застава','7','Пролетарская','proletarskaya','metro'),
        ('Дубровка','14','Дубровка (14)','dubrovka','walk'),
    ]:
        transfers.append(dict(id=f'transfer-10-{other_line}-{key}',
                              source=dict(line='10',station=f'{name} (10)'),
                              destination=dict(line=other_line,station=destination_id),kind=kind))
    transfers.append(dict(id='transfer-12-9-starokachalovskaya',
                          source=dict(line='12',station='Улица Старокачаловская (12)'),
                          destination=dict(line='9',station='Бульвар Дмитрия Донского'),kind='metro'))
    for other_line,destination_id,key,kind in [
        ('5','Таганская (5)','taganskaya-5','metro'),
        ('7','Таганская (7)','taganskaya-7','metro'),
        ('14','Шоссе Энтузиастов (14)','shosse-entuziastov','walk'),
    ]:
        name = 'Шоссе Энтузиастов' if other_line=='14' else 'Марксистская'
        transfers.append(dict(id=f'transfer-8-{other_line}-{key}',
                              source=dict(line='8',station=f'{name} (8)'),
                              destination=dict(line=other_line,station=destination_id),kind=kind))
    for other_line in ['4А','17']:
        transfers.append(dict(id=f'transfer-8a-{other_line}-delovoy-tsentr',
                              source=dict(line='8А',station='Деловой центр (8А)'),
                              destination=dict(line=other_line,station=f'Деловой центр ({other_line})'),kind='metro'))
    for name,other_line,destination_id,key,kind in [
        ('Киевская','5','Киевская (5)','kievskaya','metro'),
        ('Александровский сад','1','Библиотека имени Ленина','biblioteka-lenina','metro'),
        ('Александровский сад','9','Боровицкая','borovitskaya','metro'),
        ('Кутузовская','14','Кутузовская (14)','kutuzovskaya','walk'),
    ]:
        transfers.append(dict(id=f'transfer-4-{other_line}-{key}',
                              source=dict(line='4',station=f'{name} (4)'),
                              destination=dict(line=other_line,station=destination_id),kind=kind))
    for name,other_line,key,kind in [
        ('Деловой центр','17','delovoy-tsentr','metro'),
        ('Москва-Сити','14','moskva-city','walk'),
    ]:
        transfers.append(dict(id=f'transfer-4a-{other_line}-{key}',
                              source=dict(line='4А',station=f'{name} (4А)'),
                              destination=dict(line=other_line,station=f'{name} ({other_line})'),kind=kind))
    for name,other_line,destination_id,key,kind in [
        ('Нижегородская','14','Нижегородская (14)','nizhegorodskaya','walk'),
        ('Косино','7','Лермонтовский проспект','kosino','metro'),
    ]:
        transfers.append(dict(id=f'transfer-15-{other_line}-{key}',
                              source=dict(line='15',station=f'{name} (15)'),
                              destination=dict(line=other_line,station=destination_id),kind=kind))
    for name,other_line,destination_id,key in [
        ('Владыкино','9','Владыкино','vladykino'),
        ('Бульвар Рокоссовского','1','Бульвар Рокоссовского','rokossovskogo'),
        ('Локомотив','1','Черкизовская','lokomotiv'),
        ('Угрешская','7','Волгоградский проспект','ugreshskaya'),
        ('ЗИЛ','16','ЗИЛ (16)','zil'),
        ('Верхние Котлы','9','Нагатинская','verkhnie-kotly'),
        ('Крымская','16','Крымская (16)','krymskaya'),
        ('Лужники','1','Спортивная','luzhniki'),
        ('Шелепиха','17','Шелепиха (17)','shelepikha'),
        ('Хорошёво','7','Полежаевская','khoroshyovo'),
        ('Зорге','7','Октябрьское Поле','zorge'),
        ('Панфиловская','7','Октябрьское Поле','panfilovskaya'),
        ('Лихоборы','10','Верхние Лихоборы (10)','likhobory'),
    ]:
        transfers.append(dict(id=f'transfer-14-{other_line}-{key}',
                              source=dict(line='14',station=f'{name} (14)'),
                              destination=dict(line=other_line,station=destination_id),
                              kind='metro' if name=='Крымская' else 'walk'))
    transfers.append(dict(id='transfer-16-1-novomoskovskaya',
                          source=dict(line='16',station='Новомосковская (16)'),
                          destination=dict(line='1',station='Коммунарка'),kind='metro'))
    parts = ['''<svg xmlns="http://www.w3.org/2000/svg" width="2200" height="2910" viewBox="0 0 2200 2910" role="img" aria-labelledby="title desc">
<title id="title">Москва — схема линий метро без МЦД</title>
<desc id="desc">Завершённая авторская схема метро и МЦК по предоставленному образцу: 309 станций, 98 пересадочных связей, 18 групп линий и ветвей. Все станции линий 1–12, 4А, 8А и 14–17. МЦД исключены. Увеличенный центр, прямые участки линий и плавные кольцевые контуры. Пешие пересадки обозначены пунктиром. У Бульвара Рокоссовского и Локомотива используются короткие обведённые соединения.</desc>
<style>
text { font-family: Arial, 'DejaVu Sans', sans-serif; fill: #22344a; }
.station { font-size: 19px; font-weight: 600; paint-order: stroke fill; stroke: #fff; stroke-width: 7px; stroke-linejoin: round; }
.station-detail { font-size: 15px; font-weight: 700; stroke-width: 4px; }
.route { fill: none; stroke-width: 10; stroke-linecap: round; stroke-linejoin: round; }
.badge-number { fill: white; font-size: 15px; font-weight: 700; text-anchor: middle; dominant-baseline: central; }
.note { fill: #677789; font-size: 16px; }
</style>
<rect width="2200" height="2910" fill="#fff"/>
<text x="64" y="68" font-size="40" font-weight="700" letter-spacing="-1">Москва</text>
<text x="255" y="67" font-size="23" fill="#677789">Линии метро</text>
<text x="2136" y="57" text-anchor="end" class="note">СХЕМА ВЗАИМНОГО РАСПОЛОЖЕНИЯ</text>
<text x="2136" y="83" text-anchor="end" class="note">Без МЦД · увеличенный центр</text>
<path d="M64 96 H2136" stroke="#e5eaf0"/>
''']

    def badge(x, y, number, color, size=32):
        width = size + (9 if len(number) > 1 else 0)
        return (f'<g class="line-badge"><rect x="{x-width/2}" y="{y-size/2}" width="{width}" height="{size}" rx="{size/2}" fill="{color}"/>'
                f'<text class="badge-number" x="{x}" y="{y}">{number}</text></g>')

    # Rings sit behind radial lines. MCC gets two rails, distinct from metro.
    for line in sorted(lines, key=lambda row: not row.get('ring', False)):
        d = line.get('path') or 'M ' + ' L '.join(f'{x} {y}' for x,y in line['points'])
        parts.append(f'<g id="line-{line["id"]}" data-line="{line["id"]}" aria-label="{escape(line["name"])}"><title>{escape(line["name"])}</title>')
        parts.append(f'<path class="route" d="{d}" stroke="white" style="stroke-width:17"/>')
        parts.append(f'<path class="route" d="{d}" stroke="{line["color"]}"/>')
        if line['id'] == '14':
            parts.append(f'<path class="route" d="{d}" stroke="white" style="stroke-width:4"/>')
        parts.append('</g>')

    for line in lines:
        if line.get('ring'):
            continue
        parts.append(f'<g id="labels-{line["id"]}">')
        for index, name in enumerate(line['ends']):
            if not name or line.get('station_coverage') == 'complete' or any(station['label']==name for station in line.get('stations',[])):
                continue
            x, y = line['points'][0 if index == 0 else -1]
            parts.append(f'<circle cx="{x}" cy="{y}" r="7" fill="white" stroke="{line["color"]}" stroke-width="4"/>')
            if line['labels'][index] is None:
                continue
            tx, ty, anchor = line['labels'][index]
            # Split long terminal names deliberately, keeping lines short.
            chunks = {
                'Бульвар Рокоссовского':['Бульвар','Рокоссовского'],
                'Бульвар Генерала Карбышева':['Бульвар Генерала','Карбышева'],
                'Бульвар Дмитрия Донского':['Бульвар Дмитрия','Донского'],
                'Александровский сад':['Александровский сад'],
                'Деловой центр':['Деловой','центр'],
            }.get(name, [name])
            parts.append(f'<text class="station" x="{tx}" y="{ty}" text-anchor="{anchor}">')
            for i, chunk in enumerate(chunks):
                parts.append(f'<tspan x="{tx}" dy="{0 if i == 0 else 21}">{escape(chunk)}</tspan>')
            parts.append('</text>')
        # A line number near each outer terminal; inner branch ends stay quiet.
        x, y = line['points'][0]
        bx, by = (x-45, y+45) if line['id'] == '12' else (x, y-36)
        if line['id'] == '8А':
            bx,by = x+45,y-5
        elif line['id'] == '4А':
            bx,by = x+10,y+43
        elif line['id'] == '16':
            bx,by = x+10,y-38
        elif line['id'] == '17':
            bx,by = x-30,y-10
        if line.get('badge_position'):
            bx,by = line['badge_position']
        parts.append(badge(bx, by, line['id'], line['color'], 28))
        parts.append('</g>')

    # A few landmarks help orientation without claiming a complete station map.
    landmarks = [
    ]
    for x,y,name,tx,ty,anchor in landmarks:
        x,y = expand_point([x,y])
        tx,ty = expand_point([tx,ty])
        parts.append(f'<circle cx="{x}" cy="{y}" r="5" fill="white" stroke="#22344a" stroke-width="2"/><text class="station" x="{tx}" y="{ty}" text-anchor="{anchor}">{name}</text>')

    parts.append('<g id="transfers">')
    for transfer in transfers:
        endpoints = [next(station for station in station_sets[end['line']] if station['id']==end['station'])
                     for end in (transfer['source'],transfer['destination'])]
        transfer['points'] = [[station['x'],station['y']] for station in endpoints]
        d = 'M ' + ' L '.join(f'{x} {y}' for x,y in transfer['points'])
        transfer.setdefault('kind','metro')
        prefix = 'Пешая пересадка' if transfer['kind']=='walk' else 'Пересадка'
        label = f'{prefix} {transfer["source"]["line"]} ↔ {transfer["destination"]["line"]}: {endpoints[0]["label"]} — {endpoints[1]["label"]}'
        transfer['label'] = label
        parts.append(f'<g id="{transfer["id"]}" data-source="{escape(transfer["source"]["station"], quote=True)}" data-destination="{escape(transfer["destination"]["station"], quote=True)}" aria-label="{escape(label, quote=True)}"><title>{escape(label)}</title>')
        compact_walk = transfer['id'] in {'transfer-14-1-rokossovskogo', 'transfer-14-1-lokomotiv'}
        if compact_walk:
            transfer['connector_style'] = 'compact-walk'
        if transfer['kind'] == 'walk' and not compact_walk:
            parts.append(f'<path d="{d}" fill="none" stroke="white" stroke-width="8"/><path d="{d}" fill="none" stroke="#677789" stroke-width="2.5" stroke-dasharray="5 4"/></g>')
        else:
            parts.append(f'<path d="{d}" fill="none" stroke="white" stroke-width="15" stroke-linecap="round"/><path d="{d}" fill="none" stroke="#22344a" stroke-width="10" stroke-linecap="round"/><path d="{d}" fill="none" stroke="white" stroke-width="6" stroke-linecap="round"/></g>')

    parts.append('</g>')
    for line_id,stations in station_sets.items():
        line = next(line for line in lines if line['id']==line_id)
        color = line['color']
        coverage = 'Все станции' if line['station_coverage']=='complete' else 'Станции пересадок'
        parts.append(f'<g id="stations-{line_id}" aria-label="{coverage} линии {line_id}">')
        for index,station in enumerate(stations):
            x,y = station['x'],station['y']
            tx,ty,anchor = station['text_x'],station['text_y'],station['anchor']
            name = station['label']
            chunks = {
                'Бульвар Рокоссовского': ['Бульвар', 'Рокоссовского'],
                'Преображенская площадь': ['Преображенская', 'площадь'],
                'Библиотека имени Ленина': ['Библиотека', 'имени Ленина'],
                'Проспект Вернадского': ['Проспект', 'Вернадского'],
                'Петровско-Разумовская': ['Петровско-', 'Разумовская'],
                'Бульвар Дмитрия Донского': ['Бульвар Дмитрия', 'Донского'],
                'Китай-город': ['Китай-', 'город'],
                'Кузнецкий Мост': ['Кузнецкий', 'Мост'],
                'Площадь Революции': ['Площадь', 'Революции'],
                'Охотный ряд': ['Охотный', 'ряд'],
                'Славянский бульвар': ['Славянский','бульвар'],
                'Студенческая': ['Студен-', 'ческая'],
                'Народное Ополчение': ['Народное','Ополчение'],
                'Нахимовский проспект': ['Нахимовский','проспект'],
                'Ленинский проспект': ['Ленинский','проспект'],
                'Верхние Лихоборы': ['Верхние','Лихоборы'],
                'Улица Старокачаловская': ['Улица','Старокачаловская'],
                'Улица Скобелевская': ['Улица','Скобелевская'],
                'Бульвар Адмирала Ушакова': ['Бульвар Адмирала','Ушакова'],
                'Улица Горчакова': ['Улица','Горчакова'],
                'Шоссе Энтузиастов': ['Шоссе','Энтузиастов'],
                'Ломоносовский проспект': ['Ломоносовский','проспект'],
                'Деловой центр': ['Деловой','центр'],
                'Филёвский парк': ['Филёвский','парк'],
                'Улица Дмитриевского': ['Улица','Дмитриевского'],
                'Бульвар Генерала Карбышева': ['Бульвар','Генерала','Карбышева'],
                'Верхние Котлы': ['Верхние','Котлы'],
                'Университет Дружбы Народов': ['Университет','Дружбы Народов'],
                'Новые Черёмушки': ['Новые','Черёмушки'],
                'Генерала Тюленева': ['Генерала','Тюленева'],
                'Крестьянская застава': ['Крестьянская','застава'],
            }.get(name, [name])
            if line_id == '5' and name == 'Проспект Мира':
                chunks = ['Проспект', 'Мира']
            parts.append(f'<g id="station-{line_id}-{index+1:02d}" data-station-id="{escape(station["id"], quote=True)}" data-line="{line_id}"><title>{escape(name)}</title>')
            chunks = station.get('rows', chunks)
            if station.get('leader'):
                d = 'M ' + ' L '.join(f'{px} {py}' for px,py in station['leader'])
                parts.append(f'<path d="{d}" fill="none" stroke="#8c969f" stroke-width="1.5"/>')
            parts.append(f'<circle cx="{x}" cy="{y}" r="6" fill="white" stroke="{color}" stroke-width="3"/>')
            if not station.get('show_label', True):
                parts.append('</g>')
                continue
            parts.append(f'<text class="station station-detail" x="{tx}" y="{ty}" text-anchor="{anchor}">')
            for i,chunk in enumerate(chunks):
                parts.append(f'<tspan x="{tx}" dy="{0 if i == 0 else 17}">{escape(chunk)}</tspan>')
            parts.append('</text></g>')
        parts.append('</g>')

    for number,x,y,label in [('14',1175,275,'МЦК'),('11',1100,485,'БКЛ'),('5',1215,855,'Кольцевая')]:
        x,y = expand_point([x,y])
        color = next(row['color'] for row in LINES if row['id'] == number)
        parts.append(badge(x,y,number,color))
        parts.append(f'<text x="{x+28}" y="{y+6}" font-size="18" font-weight="700">{label}</text>')

    parts.append('''<path d="M64 2585 H2136" stroke="#e5eaf0"/>
<text x="64" y="2623" class="note">ЛИНИИ И ОБОЗНАЧЕНИЯ</text>''')
    parts.append('''<g aria-label="Обозначения пересадок"><path d="M1250 2617 H1282" stroke="#22344a" stroke-width="9" stroke-linecap="round"/><path d="M1250 2617 H1282" stroke="white" stroke-width="5" stroke-linecap="round"/><circle cx="1250" cy="2617" r="6" fill="white" stroke="#df3549" stroke-width="3"/><circle cx="1282" cy="2617" r="6" fill="white" stroke="#965c44" stroke-width="3"/><text x="1300" y="2623" class="note">Пересадка</text><path d="M1580 2617 H1620" stroke="#677789" stroke-width="2.5" stroke-dasharray="5 4"/><text x="1640" y="2623" class="note">Пешая пересадка на МЦК</text></g>''')
    for i,line in enumerate(lines):
        col,row = divmod(i,6)
        x,y = 88+col*710,2660+row*32
        parts.append(badge(x,y,line['id'],line['color'],24))
        parts.append(f'<text x="{x+29}" y="{y+6}" font-size="16">{escape(line["name"])}</text>')
    parts.append('''<text x="64" y="2870" class="note">Все станции и пересадки предоставленного образца · Метро и МЦК · Без МЦД.</text>
<text x="2136" y="2870" text-anchor="end" class="note">Авторская геометрия · SVG</text>
</svg>''')
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'moscow-metro-schema.svg').write_text('\n'.join(parts), encoding='utf-8')
    (OUT / 'moscow-metro-schema.json').write_text(json.dumps(
        dict(width=2200, height=2740+SOUTHERN_ADDED_HEIGHT, scope='complete-reference-schematic',
             summary=dict(station_count=sum(len(stations) for stations in station_sets.values()),
                          transfer_count=len(transfers), complete_route_groups=len(lines)),
             reference='User-supplied metro_map_ru_v3-2.pdf; not a live service map',
             layout=dict(method='central-expansion-then-geometric-refinement', final_geometry_revision=REVISION,
                         original_circle_radius=240,
                         circle_radius=440, center_area_factor=(440/240)**2,
                         x_source_interval=[660,1140], y_source_interval=[600,1080], added_extent=400,
                         southern_spacing=dict(y_interval_before=[1755,1840], scale=3,
                                               added_height=SOUTHERN_ADDED_HEIGHT)),
             excludes=['D1','D2','D3','D4'], lines=lines, transfers=transfers), ensure_ascii=False, indent=2)+'\n', encoding='utf-8')


if __name__ == '__main__':
    build()
