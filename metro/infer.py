from data_load import load_lines, load_weights_neibs
from metro.algorithms.dejkstra import dejkstra, path

def infer():
    lines, neib = load_lines()
    weight = load_weights_neibs(neib)
    first_stop = 'Алтуфьево'
    second_stop = 'Севастопольская'
    dist, prev = dejkstra(first_stop, neib, weight)
    now_path, sum = path(prev, second_stop, weight)
    print(f'Маршрут от {first_stop} к {second_stop}')
    #print(neib)
    for i in now_path:
        print(i)
    #print(f'Садитесь в сторону {now_path[1]}')
    #for i in range(1, len(now_path)):
        #if lines[now_path[i]] != lines[now_path[i - 1]]:
            #print(f'Следуйте по {lines[now_path[i - 1]]} до {now_path[i]}')
            #print(f'Пересадка с {lines[now_path[i - 1]]} на {lines[now_path[i]]}')
            #if i != len(now_path) - 1:
                #print(f'Садитесь в сторону {now_path[i + 1]}')
    print('Вы на месте!')
    print(sum)