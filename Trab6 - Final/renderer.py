# desenho do mapa. o terreno é pintado uma vez só, quando o mapa nasce, numa
# superfície pequena (16 px por célula) que depois é ampliada 2x sem
# suavizar, e é isso que deixa tudo com cara de pixel art.
# por cima, a cada frame: brilho da água, recursos, rota e explorador

import math
import random
import pygame
from util import asset_path
from world import GRASS, SAND, FOREST, MOUNTAIN, WATER, SNOW_LEVEL

BASE = 16                 # célula na arte
SCALE = 2
CELL = BASE * SCALE       # célula na tela

INK = (74, 59, 42)
PAPER = (242, 232, 207)
ALERT = (217, 100, 74)
ENERGY = (232, 176, 75)

WATER_DEEP = (80, 118, 166)
WATER_COLOR = (87, 127, 173)
WATER_SHALLOW = (110, 152, 191)
FOAM = (214, 230, 234)
SAND_COLOR = (226, 212, 160)
SAND_LIP = (196, 178, 125)
GRASS_COLOR = (142, 173, 105)
GRASS_LIP = (112, 141, 82)
GRASS_TUFT = (118, 150, 86)
FOREST_FLOOR = (114, 148, 88)
MOUNTAIN_COLOR = (170, 162, 141)
MOUNTAIN_LIP = (128, 121, 104)
DIRT = (201, 178, 128)

# ---------------------------------------------------------
# manchas arredondadas
# ---------------------------------------------------------

# a máscara de cada camada nasce numa imagem de 1 px por célula (branco onde
# a camada está). amplio com suavização, o que interpola os valores entre os
# centros das células, e corto em 50%. a borda continua passando entre as
# células certas, mas os cantos viram curvas e a grade some

HALF = BASE // 2

def smooth_mask(values, cols, rows):
    # values(x, y) dá um número de 0 a 1 por célula. repito a borda numa
    # moldura de 1 célula para a interpolação não puxar a beira para fora
    small = pygame.Surface((cols + 2, rows + 2))
    for y in range(-1, rows + 1):
        for x in range(-1, cols + 1):
            v = int(255 * values(min(max(x, 0), cols - 1), min(max(y, 0), rows - 1)))
            small.set_at((x + 1, y + 1), (v, v, v))
    size = ((cols + 2) * BASE, (rows + 2) * BASE)
    big = pygame.transform.smoothscale(small, size)
    # uma ida e volta de escala funciona como um desfoque e arredonda os
    # bicos de 45 graus que a interpolação sozinha deixa
    quarter = pygame.transform.smoothscale(big, ((cols + 2) * 4, (rows + 2) * 4))
    big = pygame.transform.smoothscale(quarter, size)
    crop = big.subsurface((BASE, BASE, cols * BASE, rows * BASE))
    return pygame.mask.from_threshold(crop, (255, 255, 255), (128, 128, 128, 255))

def layer_mask(world, inside):
    # inside(terreno) diz se a célula faz parte desta camada
    return smooth_mask(lambda x, y: 1 if inside(world.terrain[y][x]) else 0, world.cols, world.rows)

def paint(target, mask, color, offset=(0, 0)):
    target.blit(mask.to_surface(setcolor=color, unsetcolor=(0, 0, 0, 0)), offset)

def grown(mask, px):
    # dilata a máscara somando cópias deslocadas
    out = mask.copy()
    for dx in range(-px, px + 1):
        for dy in range(-px, px + 1):
            if abs(dx) + abs(dy) <= px:
                out.draw(mask, (dx, dy))
    return out

# ---------------------------------------------------------
# decoração
# ---------------------------------------------------------

def shade(color, amount):
    return tuple(max(0, min(255, c + amount)) for c in color)

def draw_round_tree(s, x, y, rng):
    # x, y é o pé do tronco. raio e tom sorteados, senão a mata vira carimbo
    green = rng.choice(((74, 112, 68), (82, 121, 72), (68, 104, 64), (78, 116, 66)))
    r = rng.choice((4, 5, 5, 6))
    top = y - r - 2
    pygame.draw.ellipse(s, (60, 86, 55), (x - r, y - 1, r * 2 + 1, 4))
    pygame.draw.rect(s, (104, 76, 52), (x - 1, y - 3, 2, 3))
    pygame.draw.circle(s, (46, 66, 44), (x, top), r + 1)
    pygame.draw.circle(s, green, (x, top), r)
    pygame.draw.circle(s, shade(green, 26), (x - 1, top - 2), max(2, r - 2))
    pygame.draw.circle(s, shade(green, 44), (x - 2, top - 3), 1)

def draw_pine(s, x, y, rng):
    green = rng.choice(((62, 100, 66), (56, 92, 62), (66, 104, 70)))
    k = rng.choice((0.8, 1.0, 1.0, 1.2))
    pygame.draw.ellipse(s, (60, 86, 55), (x - 4, y - 1, 9, 4))
    pygame.draw.rect(s, (98, 72, 50), (x - 1, y - 2, 2, 2))
    for i, (w, top) in enumerate(((5, 7), (4, 10), (3, 13))):
        w, top = round(w * k), round(top * k)
        pts = [(x - w - 1, y - top + 6), (x + w + 1, y - top + 6), (x, y - top - 1)]
        pygame.draw.polygon(s, (40, 62, 44), pts)
        pts = [(x - w, y - top + 5), (x + w, y - top + 5), (x, y - top)]
        pygame.draw.polygon(s, shade(green, i * 8), pts)
        pygame.draw.line(s, shade(green, 30 + i * 8), (x - 1, y - top + 1), (x - w + 1, y - top + 4))

def draw_peak(s, x, y, height, snow, w=7, lean=0):
    # x, y é o meio da base do pico. lean tira o cume do centro
    top = (x + lean, y - height)
    pygame.draw.polygon(s, (88, 82, 70), [(x - w - 1, y + 1), (x + w + 1, y + 1), (top[0], top[1] - 1)])
    pygame.draw.polygon(s, (186, 178, 158), [(x - w, y), (top[0], y), top])
    pygame.draw.polygon(s, (132, 125, 108), [(top[0], y), (x + w, y), top])
    if snow:
        k = height // 3
        sx = w * k / height
        pygame.draw.polygon(s, (246, 244, 236), [(top[0] - sx, y - height + k), (top[0], y - height + k - 1),
                                                 (top[0] + sx * 0.6, y - height + k), top])

def draw_tuft(s, x, y, color):
    s.set_at((x, y), color)
    s.set_at((x + 2, y), color)
    s.set_at((x + 1, y + 1), color)
    s.set_at((x - 1, y - 1), color)
    s.set_at((x + 3, y - 1), color)

def draw_flower(s, x, y, color):
    s.set_at((x, y), color)
    s.set_at((x, y + 1), GRASS_LIP)

CAMPFIRE = (-12, 7)        # fogueira em relação ao centro da base, na arte

def draw_camp(s, x, y):
    # x, y é o centro da célula da base. a clareira transborda para os
    # vizinhos de propósito, para o acampamento aparecer com o explorador lá
    pygame.draw.ellipse(s, shade(DIRT, -18), (x - 18, y - 9, 36, 21))
    pygame.draw.ellipse(s, DIRT, (x - 17, y - 9, 34, 19))
    # barraca
    tx, ty = x - 5, y - 1
    pygame.draw.polygon(s, (78, 58, 44), [(tx - 10, ty + 1), (tx + 10, ty + 1), (tx, ty - 13)])
    pygame.draw.polygon(s, (236, 226, 196), [(tx - 9, ty), (tx, ty), (tx, ty - 12)])
    pygame.draw.polygon(s, (214, 128, 78), [(tx, ty), (tx + 9, ty), (tx, ty - 12)])
    pygame.draw.line(s, (250, 244, 226), (tx - 1, ty - 10), (tx - 6, ty - 2))
    pygame.draw.polygon(s, (78, 58, 44), [(tx - 3, ty), (tx + 3, ty), (tx, ty - 5)])
    # bandeira alta, que aparece por cima do explorador
    fx = x + 11
    pygame.draw.line(s, (78, 58, 44), (fx, y + 3), (fx, y - 18))
    pygame.draw.polygon(s, (205, 82, 64), [(fx + 1, y - 18), (fx + 8, y - 15), (fx + 1, y - 12)])
    # fogueira com pedrinhas
    cx, cy = x + CAMPFIRE[0], y + CAMPFIRE[1]
    for dx in (-3, 3):
        pygame.draw.rect(s, (150, 140, 120), (cx + dx - 1, cy, 2, 2))
    pygame.draw.line(s, (104, 76, 52), (cx - 2, cy + 1), (cx + 2, cy + 1))

# ---------------------------------------------------------
# recursos (ícones de 12 px)
# ---------------------------------------------------------

def resource_icon(kind):
    s = pygame.Surface((12, 12), pygame.SRCALPHA)
    if kind == GRASS:          # frutinhas
        pygame.draw.circle(s, (46, 66, 44), (6, 7), 5)
        pygame.draw.circle(s, (92, 138, 76), (6, 7), 4)
        for p in ((4, 6), (7, 5), (6, 9), (9, 8)):
            pygame.draw.circle(s, (120, 30, 40), p, 1)
            s.set_at(p, (226, 70, 80))
    elif kind == SAND:         # concha
        pts = [(1, 6), (6, 1), (11, 6), (8, 10), (4, 10)]
        pygame.draw.polygon(s, (120, 70, 74), [(0, 6), (6, 0), (12, 6), (8, 11), (4, 11)])
        pygame.draw.polygon(s, (246, 182, 170), pts)
        for dx in (-2, 0, 2):
            pygame.draw.line(s, (214, 132, 126), (6, 9), (6 + dx * 2, 3))
    elif kind == FOREST:       # cogumelo
        pygame.draw.rect(s, (90, 64, 50), (4, 5, 4, 7))
        pygame.draw.rect(s, (244, 232, 210), (5, 6, 2, 5))
        pygame.draw.ellipse(s, (90, 34, 34), (0, 0, 12, 8))
        pygame.draw.ellipse(s, (212, 72, 60), (1, 1, 10, 6))
        s.set_at((3, 3), (250, 240, 230))
        s.set_at((7, 2), (250, 240, 230))
        s.set_at((8, 4), (250, 240, 230))
    else:                      # cristal
        pygame.draw.polygon(s, (40, 50, 96), [(6, 0), (11, 5), (6, 11), (1, 5)])
        pygame.draw.polygon(s, (120, 170, 236), [(6, 1), (10, 5), (6, 10), (2, 5)])
        pygame.draw.polygon(s, (196, 228, 255), [(6, 1), (6, 10), (2, 5)])
        s.set_at((5, 4), (255, 255, 255))
    return s

# ---------------------------------------------------------
# o mapa pintado
# ---------------------------------------------------------

class TerrainArt:
    def __init__(self, world):
        self.world = world
        self.surface = self.build()
        rng = random.Random(world.seed or 0)
        water = [c for c in world.cells() if world.at(c) == WATER]
        self.sparkles = [(c, rng.randrange(3, BASE - 5), rng.randrange(3, BASE - 3), rng.uniform(0, 6.28))
                         for c in rng.sample(water, min(len(water), len(water) // 4 + 1))] if water else []

    def build(self):
        w = self.world
        ground = pygame.Surface((w.cols * BASE, w.rows * BASE))
        ground.fill(WATER_COLOR)

        # água funda onde a altitude é bem baixa
        if w.altitude:
            # aqui uso a altitude direto, o contorno fica mais solto que o das
            # células e não importa, porque é tudo água
            deep = smooth_mask(lambda x, y: min(1, max(0, (0.26 - w.altitude[y][x]) * 5)), w.cols, w.rows)
            paint(ground, deep, WATER_DEEP)

        land = layer_mask(w, lambda t: t != WATER)
        paint(ground, grown(land, 3), WATER_SHALLOW)
        paint(ground, grown(land, 1), FOAM)
        paint(ground, land, SAND_LIP, (0, 2))
        paint(ground, land, SAND_COLOR)

        grass = layer_mask(w, lambda t: t in (GRASS, FOREST, MOUNTAIN))
        paint(ground, grass, GRASS_LIP, (0, 1))
        paint(ground, grass, GRASS_COLOR)

        forest = layer_mask(w, lambda t: t == FOREST)
        paint(ground, forest, FOREST_FLOOR)

        rock = layer_mask(w, lambda t: t == MOUNTAIN)
        paint(ground, rock, MOUNTAIN_LIP, (0, 2))
        paint(ground, rock, MOUNTAIN_COLOR)

        self.decorate(ground)
        return pygame.transform.scale(ground, (w.cols * CELL, w.rows * CELL))

    def decorate(self, ground):
        w = self.world
        rng = random.Random((w.seed or 0) * 7 + 1)
        camp = w.base
        items = []   # (y do pé, função) para desenhar de cima para baixo
        for x, y in w.cells():
            t = w.at((x, y))
            ox, oy = x * BASE, y * BASE
            if (x, y) == camp:
                continue
            if t == GRASS:
                if rng.random() < 0.45:
                    draw_tuft(ground, ox + rng.randrange(2, 12), oy + rng.randrange(3, 14), GRASS_TUFT)
                if rng.random() < 0.10:
                    draw_flower(ground, ox + rng.randrange(2, 14), oy + rng.randrange(2, 13),
                                rng.choice(((250, 246, 232), (244, 214, 104), (236, 160, 170))))
            elif t == SAND:
                if rng.random() < 0.25:
                    px, py = ox + rng.randrange(3, 12), oy + rng.randrange(3, 13)
                    pygame.draw.rect(ground, SAND_LIP, (px, py, 2, 1))
            elif t == FOREST:
                # mais seco, mais pinheiro. cada árvore sorteia o próprio tipo.
                # com 2 ou 3 por célula a mata virava um bloco só, baixei para 1 ou 2
                pines = max(0.15, min(0.85, (0.72 - w.moisture[y][x]) * 4)) if w.moisture else 0.4
                spots = ((8, 13),) if rng.random() < 0.55 else ((4, 8), (11, 15))
                for sx, sy in spots:
                    tx = ox + sx + rng.randrange(-2, 3)
                    ty = oy + sy + rng.randrange(-1, 2)
                    draw = draw_pine if rng.random() < pines else draw_round_tree
                    seed = rng.random()
                    items.append((ty, lambda s, tx=tx, ty=ty, draw=draw, seed=seed: draw(s, tx, ty, random.Random(seed))))
            elif t == MOUNTAIN:
                alt = w.altitude[y][x] if w.altitude else 0.8
                height = 9 + int((alt - 0.74) * 40) + rng.randrange(0, 3)
                # linhas ímpares deslocadas, senão os picos formam fileiras
                px, py = ox + 8 + (3 if y % 2 else -1) + rng.randrange(-1, 2), oy + 14 + rng.randrange(-1, 2)
                snow = alt > SNOW_LEVEL
                width, lean = rng.choice((6, 7, 7, 8)), rng.randrange(-1, 2)
                items.append((py, lambda s, px=px, py=py, h=height, snow=snow, wd=width, ln=lean:
                              draw_peak(s, px, py, min(h, 15), snow, wd, ln)))
                # às vezes um pico pequeno do lado, quebrando a fileira
                if rng.random() < 0.3:
                    qx, qy = px + rng.choice((-6, 6)), py + 2
                    items.append((qy, lambda s, qx=qx, qy=qy, h=height: draw_peak(s, qx, qy, max(5, h // 2), False, 4)))
        if camp:
            cx, cy = camp[0] * BASE + HALF, camp[1] * BASE + HALF
            items.append((cy + 4, lambda s: draw_camp(s, cx, cy)))
        for _, draw in sorted(items, key=lambda it: it[0]):
            draw(ground)

    def draw(self, screen, origin, t):
        screen.blit(self.surface, origin)
        if self.world.base:
            # chama da fogueira, a única coisa viva no acampamento
            bx, by = self.world.base
            fx = origin[0] + (bx * BASE + HALF + CAMPFIRE[0]) * SCALE
            fy = origin[1] + (by * BASE + HALF + CAMPFIRE[1]) * SCALE
            h = 4 + round(2 * math.sin(t * 9) + math.sin(t * 23))
            pygame.draw.rect(screen, (232, 120, 52), (fx - 3, fy - h, 6, h))
            pygame.draw.rect(screen, (250, 214, 110), (fx - 1, fy - h + 2, 2, h - 2))
        # brilhos na água: só uns tracinhos piscando devagar
        for (x, y), sx, sy, phase in self.sparkles:
            k = math.sin(t * 1.6 + phase)
            if k > 0.2:
                px = origin[0] + (x * BASE + sx) * SCALE
                py = origin[1] + (y * BASE + sy) * SCALE
                width = 6 if k > 0.7 else 4
                pygame.draw.rect(screen, (168, 198, 224), (px, py, width, 2))

# ---------------------------------------------------------
# recursos, rota e explorador (desenhados a cada frame)
# ---------------------------------------------------------

class Pieces:
    # tudo que é desenhado por cima do terreno. origin é o canto do mapa na tela
    def __init__(self):
        self.icons = {k: pygame.transform.scale(resource_icon(k), (24, 24)) for k in (GRASS, SAND, FOREST, MOUNTAIN)}
        self.small_icons = {k: resource_icon(k) for k in self.icons}
        self.sheet = load_sheet()

    def cell_center(self, origin, cell):
        return (origin[0] + cell[0] * CELL + CELL // 2, origin[1] + cell[1] * CELL + CELL // 2)

    def draw_resources(self, screen, origin, resources, t):
        for (x, y), kind in resources.items():
            cx, cy = self.cell_center(origin, (x, y))
            bob = round(math.sin(t * 3 + x * 0.7 + y) * 1.5)
            # argola clara no chão, o que separa o achado da decoração
            ring = pygame.Rect(0, 0, 26, 10)
            ring.center = (cx, cy + 9)
            pygame.draw.ellipse(screen, (60, 70, 50), ring.move(0, 1), 2)
            pygame.draw.ellipse(screen, PAPER, ring, 2)
            icon = self.icons[kind]
            screen.blit(icon, icon.get_rect(midbottom=(cx, cy + 8 + bob)))

    def draw_route(self, screen, origin, route, color, stop_index=None, t=0):
        # tracejado de mapa do tesouro ligando os centros das células. como só
        # tem passo reto, cada traço é uma fileira de pixels grossos: contorno
        # de papel primeiro, cor por cima, e o tracejado anda devagar no
        # sentido da viagem
        pts = [self.cell_center(origin, c) for c in route.cells]
        dash, gap = 8, 6
        period = dash + gap
        offset = (t * 16) % period
        trail = []                 # (x, y, distância desde o início)
        walked = 0
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            seg = abs(bx - ax) + abs(by - ay)
            sx, sy = (bx > ax) - (bx < ax), (by > ay) - (by < ay)
            for i in range(seg):
                trail.append((ax + sx * i, ay + sy * i, walked + i))
            walked += seg
        cut = None
        if stop_index is not None:
            # stop_index é a primeira célula que ele não paga. o traço clareia
            # a partir da última que ele alcança, onde ele vai parar
            cut = (stop_index - 1) * CELL
        # não desenho embaixo do explorador nem em cima do X
        visible = [(x, y, d) for x, y, d in trail if 14 <= d <= walked - 12 and (d - offset) % period < dash]
        for x, y, d in visible:
            pygame.draw.rect(screen, PAPER, (x - 3, y - 3, 7, 7))
        for x, y, d in visible:
            c = shade(color, 80) if cut is not None and d > cut else color
            pygame.draw.rect(screen, c, (x - 1, y - 1, 3, 3))
        gx, gy = pts[-1]
        draw_x(screen, gx, gy, color)
        if cut is not None:
            if stop_index > 1:
                px, py = self.cell_center(origin, route.cells[stop_index - 1])
                pygame.draw.circle(screen, PAPER, (px, py), 7)
                pygame.draw.circle(screen, INK, (px, py), 5)
            cx, cy = self.cell_center(origin, route.cells[stop_index])
            pygame.draw.circle(screen, PAPER, (cx, cy), 9)
            pygame.draw.circle(screen, ALERT, (cx, cy), 7, 2)
            pygame.draw.line(screen, ALERT, (cx - 4, cy + 4), (cx + 4, cy - 4), 2)

    def draw_label(self, screen, origin, cell, img):
        # plaquinha de papel em cima da célula, como nome de lugar num atlas
        cx, cy = self.cell_center(origin, cell)
        tag = img.get_rect().inflate(10, 2)
        tag.midbottom = (cx, cy - 38)
        pygame.draw.rect(screen, PAPER, tag, border_radius=4)
        pygame.draw.rect(screen, INK, tag, 1, border_radius=4)
        screen.blit(img, img.get_rect(center=tag.center))

    def draw_hover(self, screen, origin, cell, color=PAPER):
        # cantoneiras, em vez de um quadrado fechado
        x, y = origin[0] + cell[0] * CELL, origin[1] + cell[1] * CELL
        k = 7
        for cx, cy, dx, dy in ((x, y, 1, 1), (x + CELL - 1, y, -1, 1), (x, y + CELL - 1, 1, -1), (x + CELL - 1, y + CELL - 1, -1, -1)):
            pygame.draw.line(screen, color, (cx, cy), (cx + dx * k, cy), 2)
            pygame.draw.line(screen, color, (cx, cy), (cx, cy + dy * k), 2)

    def draw_explorer(self, screen, origin, explorer):
        frame, flip = explorer_frame(explorer)
        img = self.sheet[frame]
        if flip:
            img = pygame.transform.flip(img, True, False)
        # perto da base ele vai um pouco para a direita e para baixo, assim a
        # barraca não some atrás dele. o desvio diminui conforme ele se afasta
        bx, by = explorer.world.base
        near = max(0.0, 1 - abs(explorer.pos[0] - bx) - abs(explorer.pos[1] - by))
        cx = origin[0] + explorer.pos[0] * CELL + CELL / 2 + 10 * near
        feet = origin[1] + explorer.pos[1] * CELL + CELL / 2 + 9 + 5 * near
        shadow = pygame.Rect(0, 0, 22, 8)
        shadow.center = (round(cx), round(feet - 1))
        pygame.draw.ellipse(screen, (52, 60, 44), shadow)
        screen.blit(img, img.get_rect(midbottom=(round(cx), round(feet + 2))))

def draw_x(screen, x, y, color):
    for d in (-1, 1):
        pygame.draw.line(screen, PAPER, (x - 7, y - 7 * d), (x + 7, y + 7 * d), 6)
    for d in (-1, 1):
        pygame.draw.line(screen, color, (x - 6, y - 6 * d), (x + 6, y + 6 * d), 3)

# a folha do explorador tem quadros de 20x24 em 8 colunas: andar para baixo,
# cima, esquerda e direita (4 de cada), depois parado (2), coletar (3), sem
# energia (2) e comemorando (1)
FRAME_W, FRAME_H = 20, 24
WALK_ROWS = {"down": 0, "up": 4, "left": 8, "right": 12}
IDLE, COLLECT, TIRED, CHEER = 16, 18, 21, 23

def load_sheet():
    sheet = pygame.image.load(asset_path("explorer.png"))
    frames = []
    for n in range(24):
        sub = sheet.subsurface(((n % 8) * FRAME_W, (n // 8) * FRAME_H, FRAME_W, FRAME_H))
        frames.append(pygame.transform.scale(sub, (FRAME_W * SCALE, FRAME_H * SCALE)))
    return frames

def explorer_frame(e):
    # devolve (quadro, espelhar). os quadros extras olham para a direita
    flip = e.facing == "left"
    if e.action == "tired":
        return (TIRED if e.timer < 0.5 else TIRED + 1), flip
    if e.action == "cheer":
        return CHEER, False
    if e.action == "collect":
        k = min(2, int((1 - e.timer / 0.5) * 3))
        return COLLECT + k, flip
    if e.walking and e.progress > 0:
        step = int((e.index + e.progress) * 2) % 4
        return WALK_ROWS[e.facing] + step, False
    if e.facing in ("left", "right", "up"):
        return WALK_ROWS[e.facing], False
    return IDLE + int(e.clock * 1.5) % 2, False
