# terreno da expedição: perlin noise, classificação, base e recursos.
# aqui não tem nada de desenho, só a grade lógica (quem pinta é o renderer)

import math
import random
from collections import deque
from pathfinding import dijkstra

COLS, ROWS = 30, 21
MAX_ENERGY = 60

GRASS, SAND, FOREST, MOUNTAIN, WATER = range(5)

# nome, custo de entrar e cor de referência (a do F2 e da legenda)
TERRAINS = {
    GRASS:    ("Grama",    1,    (142, 173, 105)),
    SAND:     ("Areia",    2,    (226, 212, 160)),
    FOREST:   ("Floresta", 4,    (80, 117, 73)),
    MOUNTAIN: ("Montanha", 8,    (147, 142, 125)),
    WATER:    ("Água",     None, (87, 127, 173)),
}
LETTERS = {"G": GRASS, "S": SAND, "F": FOREST, "M": MOUNTAIN, "W": WATER}

# cada terreno tem o seu achado. todos valem igual, um achado é um achado
RESOURCES = {GRASS: "Frutinhas", SAND: "Concha", FOREST: "Cogumelo", MOUNTAIN: "Cristal"}
RESOURCE_COUNT = 8

# ---------------------------------------------------------
# perlin noise
# ---------------------------------------------------------

# só 8 gradientes (eixos e diagonais). com tão poucas direções o resultado
# já fica bom e o produto escalar vira soma de coordenadas
GRADIENTS = ((1, 1), (-1, 1), (1, -1), (-1, -1), (1, 0), (-1, 0), (0, 1), (0, -1))

def fade(t):
    # a curva 6t^5 - 15t^4 + 10t^3 do perlin "melhorado": derivada zero nas
    # pontas, então não aparece emenda entre um quadrado da grade e outro
    return t * t * t * (t * (t * 6 - 15) + 10)

def lerp(a, b, t):
    return a + (b - a) * t

class Perlin:
    def __init__(self, seed):
        # a seed só embaralha a tabela de permutação. dobro a tabela para não
        # precisar de módulo quando somo índices
        perm = list(range(256))
        random.Random(seed).shuffle(perm)
        self.perm = perm + perm

    def gradient(self, hx, hy, dx, dy):
        gx, gy = GRADIENTS[self.perm[self.perm[hx] + hy] & 7]
        return gx * dx + gy * dy

    def noise(self, x, y):
        # cada canto do quadrado da grade tem um gradiente sorteado. faço o
        # produto escalar dele com o vetor canto -> ponto e misturo os 4
        # valores com o fade. dá algo entre -1 e 1, e 0 nos pontos inteiros
        x0, y0 = math.floor(x), math.floor(y)
        dx, dy = x - x0, y - y0
        hx, hy = x0 & 255, y0 & 255
        u, v = fade(dx), fade(dy)
        top = lerp(self.gradient(hx, hy, dx, dy), self.gradient(hx + 1, hy, dx - 1, dy), u)
        bottom = lerp(self.gradient(hx, hy + 1, dx, dy - 1), self.gradient(hx + 1, hy + 1, dx - 1, dy - 1), u)
        return lerp(top, bottom, v)

    def fbm(self, x, y, octaves=4, lacunarity=2.0, gain=0.5):
        # várias oitavas somadas: a primeira faz as manchas grandes (lagos,
        # serras) e as outras, cada vez mais finas e fracas, recortam as bordas
        total, amp, freq, norm = 0.0, 1.0, 1.0, 0.0
        for _ in range(octaves):
            total += amp * self.noise(x * freq, y * freq)
            norm += amp
            amp *= gain
            freq *= lacunarity
        return total / norm

# ---------------------------------------------------------
# classificação
# ---------------------------------------------------------

# dois campos: altitude decide água, praia e montanha, e umidade separa
# floresta de grama no meio. escala é quantas células cabem numa "mancha"
ALTITUDE_SCALE = 9.0
MOISTURE_SCALE = 11.0
OCTAVES = 4
WATER_LEVEL = 0.30
SAND_LEVEL = 0.38
MOUNTAIN_LEVEL = 0.74
SNOW_LEVEL = 0.86          # só visual: pico com neve
FOREST_MOISTURE = 0.56

def classify(altitude, moisture):
    if altitude < WATER_LEVEL:
        return WATER
    if altitude < SAND_LEVEL:
        return SAND
    if altitude > MOUNTAIN_LEVEL:
        return MOUNTAIN
    return FOREST if moisture > FOREST_MOISTURE else GRASS

def noise_field(seed, scale, cols=COLS, rows=ROWS):
    perlin = Perlin(seed)
    # desloco a amostragem por um valor da seed: sem isso o canto (0, 0)
    # cairia sempre num ponto inteiro, onde o perlin vale 0
    rng = random.Random(seed)
    ox, oy = rng.uniform(0, 200), rng.uniform(0, 200)
    field = [[perlin.fbm(ox + (x + 0.5) / scale, oy + (y + 0.5) / scale, OCTAVES)
              for x in range(cols)] for y in range(rows)]
    # normalizo pelo mínimo e máximo do próprio mapa. assim os limiares acima
    # dão proporções parecidas em qualquer seed
    lo = min(min(r) for r in field)
    hi = max(max(r) for r in field)
    return [[(v - lo) / (hi - lo) for v in r] for r in field]

# ---------------------------------------------------------
# o mundo
# ---------------------------------------------------------

class World:
    def __init__(self, terrain, seed=None, altitude=None, moisture=None):
        self.terrain = terrain
        self.rows, self.cols = len(terrain), len(terrain[0])
        self.seed = seed
        self.altitude = altitude
        self.moisture = moisture
        self.base = None
        self.resources = {}        # célula -> terreno de origem do achado
        self.home = None           # busca to_source a partir da base

    @classmethod
    def from_rows(cls, rows, base=None, resources=()):
        # mapa escrito à mão, para os testes: G S F M W
        world = cls([[LETTERS[ch] for ch in row] for row in rows])
        if base:
            world.set_base(base)
        for cell in resources:
            world.resources[cell] = world.at(cell)
        return world

    def inside(self, cell):
        x, y = cell
        return 0 <= x < self.cols and 0 <= y < self.rows

    def at(self, cell):
        return self.terrain[cell[1]][cell[0]]

    def cost(self, cell):
        return TERRAINS[self.at(cell)][1]

    def passable(self, cell):
        return self.inside(cell) and self.at(cell) != WATER

    def neighbors(self, cell):
        x, y = cell
        for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if self.passable(n):
                yield n

    def set_base(self, cell):
        # a volta para a base de todas as células sai de uma busca só
        self.base = cell
        self.home = dijkstra(self, cell, to_source=True)

    def return_cost(self, cell):
        return self.home.cost(cell)

    def cells(self):
        for y in range(self.rows):
            for x in range(self.cols):
                yield x, y

def largest_region(world):
    # flood fill nas células transitáveis, fico com a maior região conexa
    seen, best = set(), set()
    for start in world.cells():
        if start in seen or not world.passable(start):
            continue
        region = {start}
        queue = deque([start])
        while queue:
            for n in world.neighbors(queue.popleft()):
                if n not in region:
                    region.add(n)
                    queue.append(n)
        seen |= region
        if len(region) > len(best):
            best = region
    return best

def pick_base(world, region):
    # grama mais perto do centro, dentro da maior região
    cx, cy = world.cols / 2, world.rows / 2
    options = [c for c in region if world.at(c) == GRASS] or list(region)
    return min(options, key=lambda c: (abs(c[0] + 0.5 - cx) + abs(c[1] + 0.5 - cy), c))

def place_resources(world, rng):
    # ida (busca saindo da base) + volta (busca to_source) tem que caber na
    # energia cheia, senão o recurso seria uma armadilha
    out = dijkstra(world, world.base)
    trips = {}
    for c, d in out.dist.items():
        if c != world.base and abs(c[0] - world.base[0]) + abs(c[1] - world.base[1]) >= 3:
            trip = d + world.return_cost(c)
            if trip <= MAX_ENERGY:
                trips[c] = trip
    # faixas de risco: perto, médio e quase no limite
    bands = ((0.0, 0.45, 3), (0.45, 0.75, 3), (0.75, 1.0, 2))
    chosen = []
    for lo, hi, count in bands:
        pool = sorted(c for c, t in trips.items() if lo * MAX_ENERGY < t <= hi * MAX_ENERGY)
        rng.shuffle(pool)
        for c in pool:
            if count == 0:
                break
            if all(abs(c[0] - o[0]) + abs(c[1] - o[1]) >= 4 for o in chosen):
                chosen.append(c)
                count -= 1
    for c in chosen:
        world.resources[c] = world.at(c)
    return trips

def build(seed):
    altitude = noise_field(seed, ALTITUDE_SCALE)
    moisture = noise_field(seed + 1013, MOISTURE_SCALE)
    terrain = [[classify(a, m) for a, m in zip(ra, rm)] for ra, rm in zip(altitude, moisture)]
    world = World(terrain, seed, altitude, moisture)
    region = largest_region(world)
    if len(region) < world.cols * world.rows * 0.45:
        return None
    world.set_base(pick_base(world, region))
    trips = place_resources(world, random.Random(seed))
    near = sum(1 for c in world.resources if trips[c] <= MAX_ENERGY * 0.7)
    if len(world.resources) < RESOURCE_COUNT - 2 or near < 3:
        return None
    return world

def generate(seed):
    # se a seed der um mapa ruim (muita água, pouco recurso alcançável) tento
    # seeds derivadas dela. é determinístico, então a mesma seed sempre chega
    # no mesmo mapa, e o mapa guarda a seed que deu certo
    candidate = seed
    for attempt in range(1, 50):
        world = build(candidate)
        if world:
            return world
        candidate = (seed * 31 + attempt) % 1_000_000
    raise RuntimeError("nenhum mapa jogável a partir da seed %d" % seed)
