def dejkstra(start, neib, weight):
    INF = 1e7
    dist = dict()
    for i in neib:
        dist[i] = INF
    dist[start] = 0
    prev = dict()
    for i in neib:
        prev[i] = None
    used = dict()
    for i in neib:
        used[i] = False
    min_dist = 0
    min_vertex = start
    while min_dist < INF:
        i = min_vertex
        used[i] = True
        for j in neib[i]:
            if ":".join(sorted([i, j])) not in weight:
                weight[":".join(sorted([i, j]))] = 3
                print(f'Предупреждение: перегона {sorted([i, j])} нет в базе!')
            if dist[i] + weight[":".join(sorted([i, j]))] < dist[j]:
                dist[j] = dist[i] + weight[":".join(sorted([i, j]))] 
                prev[j] = i
        min_dist = INF
        for i in neib: 
            if not used[i] and dist[i] < min_dist: 
                min_dist = dist[i] 
                min_vertex = i
    return dist, prev

def path(prev, stop, weight):
    sum = 0
    path = []
    j = stop
    while j is not None:
        path.append(j) 
        if prev[j] is not None:
            sum += weight[":".join(sorted([prev[j], j]))] 
        j = prev[j]
    path = path[::-1]
    return path, sum