# gera o mapa lógico, só números (quem desenha é o autotile.py): céu nas
# primeiras linhas, terra no resto, túneis e cavernas já abertos pra o
# autotile ter formatos variados desde o começo, veios de minério e uma
# última linha de rocha-mãe

import random
from autotile import BEDROCK, COAL, COPPER, DIAMOND, DIRT, EMPTY, GOLD, IRON, RUBY, STRATA, TILE

MAP_W, MAP_H = 72, 44     # em tiles, maior que a tela, a câmera segue o minerador
SKY_ROWS = 3              # linhas de céu no topo
SPAWN_TILE = (3, 1)       # começa no céu e cai até o chão

SHAFT_X = 7               # coluna do poço de entrada
TUNNEL_ROWS = (7, 8)      # galeria rasa que sai do poço
TUNNEL_END = 20

# minérios de cada faixa de profundidade, com quantos blocos de cada. as
# faixas vão de ORE_ROWS[i] até ORE_ROWS[i + 1] e seguem as camadas do STRATA
ORE_BANDS = (
    ((COPPER, 32), (COAL, 16)),
    ((COPPER, 17), (IRON, 21), (GOLD, 6)),
    ((RUBY, 14), (GOLD, 10), (DIAMOND, 4)),
    ((DIAMOND, 7), (RUBY, 3)),
)
ORE_ROWS = (SKY_ROWS + 2, *(start for start, _ in STRATA[2:]), MAP_H - 1)

def carve_walk(cells, rng, x, y, steps, min_y):
    # caminhada aleatória que abre túnel por onde passa. sai irregular, bom
    # pra aparecer todo tipo de canto e parede do autotile. o peso maior no
    # lado deixa as cavernas mais largas que altas
    for _ in range(steps):
        if 0 <= x < MAP_W and min_y <= y < MAP_H - 1:
            cells[y][x] = EMPTY
        dx, dy = rng.choice(((1, 0), (-1, 0), (0, 1), (0, -1), (1, 0), (-1, 0)))
        x = max(1, min(MAP_W - 2, x + dx))
        y = max(min_y, min(MAP_H - 2, y + dy))

def place_ores(cells, rng):
    for (start, stop), ores in zip(zip(ORE_ROWS, ORE_ROWS[1:]), ORE_BANDS):
        starts = [(x, y) for y in range(start, stop) for x in range(MAP_W) if cells[y][x] == DIRT]
        rng.shuffle(starts)
        for ore, remaining in ores:
            while remaining and starts:
                x, y = starts.pop()
                if cells[y][x] != DIRT:
                    continue
                # o veio cresce pra terra vizinha sem sair da própria faixa
                size = min(remaining, rng.randint(2, 4))
                for i in range(size):
                    cells[y][x] = ore
                    remaining -= 1
                    if i == size - 1:
                        break
                    neighbors = [(nx, ny) for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1))
                                 if 0 <= nx < MAP_W and start <= ny < stop and cells[ny][nx] == DIRT]
                    if not neighbors:
                        break
                    x, y = rng.choice(neighbors)

def generate(seed=None):
    # devolve a grade e a posição inicial do minerador em px
    rng = random.Random(seed)
    cells = [[EMPTY if y < SKY_ROWS else DIRT for _ in range(MAP_W)] for y in range(MAP_H)]
    cells[-1] = [BEDROCK] * MAP_W

    # cavernas aleatórias, abaixo da galeria inicial
    for _ in range(14):
        carve_walk(cells, rng, rng.randrange(4, MAP_W - 4), rng.randrange(12, MAP_H - 3),
                   rng.randrange(25, 70), min_y=11)

    # poço de entrada e galeria rasa
    for y in range(SKY_ROWS, TUNNEL_ROWS[1] + 1):
        cells[y][SHAFT_X] = EMPTY
    for y in TUNNEL_ROWS:
        for x in range(SHAFT_X, TUNNEL_END + 1):
            cells[y][x] = EMPTY

    place_ores(cells, rng)

    spawn = (SPAWN_TILE[0] * TILE + TILE // 2, SPAWN_TILE[1] * TILE)
    return cells, spawn
