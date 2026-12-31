def pas(n):      # la distance d'une petite marche de n images : 1000 px/s2 pour partir comme pour s'arreter, 90 px/s au plus
    x = v = 0
    for i in range(n + 14): v = min(90, v + 1000 / 60) if i < n else max(0, v - 1000 / 60); x += v / 60
    return x
