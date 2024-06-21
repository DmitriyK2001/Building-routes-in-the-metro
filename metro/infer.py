neib = dict()
neib['Севастопольская'] = ['Чертановская', 'Нахимовский проспект', 'Каховская']
neib['Чертановская'] = ['Севастопольская']
neib['Каховская'] = ['Севастопольская', 'Варшавская', 'Зюзино']
neib['Варшавская'] = ['Каховская']
neib['Нахимовский проспект'] = ['Севастопольская']
neib['Зюзино'] = ['Каховская', 'Воронцовская']
neib['Воронцовская'] = ['Зюзино', 'Калужская']
neib['Калужская'] = ['Воронцовская']
weight = dict()
weight[tuple(sorted(['Севастопольская', 'Чертановская']))] = 1
weight[tuple(sorted(['Севастопольская', 'Нахимовский проспект']))] = 1
weight[tuple(sorted(['Севастопольская', 'Каховская']))] = 1
weight[tuple(sorted(['Каховская', 'Варшавская']))] = 1
weight[tuple(sorted(['Каховская', 'Зюзино']))] = 1
weight[tuple(sorted(['Воронцовская', 'Зюзино']))] = 1
weight[tuple(sorted(['Воронцовская', 'Калужская']))] = 1
lines = dict()
lines['Севастопольская'] = 9
lines['Чертановская'] = 9
lines['Каховская'] = 11
lines['Варшавская'] = 11
lines['Нахимовский проспект'] = 9
lines['Зюзино'] = 11
lines['Воронцовская'] = 11
lines['Калужская'] = 6

from metro.algorithms.dejkstra import dejkstra, path
def infer():
    first_stop = 'Калужская'
    second_stop = 'Варшавская'
    dist, prev = dejkstra(first_stop, neib, weight)
    now_path, sum = path(prev, second_stop, weight)
    print(f'Маршрут от {first_stop} к {second_stop}')
    print(f'Садитесь в сторону {now_path[1]}')
    for i in range(1, len(now_path)):
        if lines[now_path[i]] != lines[now_path[i - 1]]:
            print(f'Следуйте по {lines[now_path[i - 1]]} до {now_path[i]}')
            print(f'Пересадка с {lines[now_path[i - 1]]} на {lines[now_path[i]]}')
            if i != len(now_path) - 1:
                print(f'Садитесь в сторону {now_path[i + 1]}')
    print('Вы на месте!')
    print(sum)