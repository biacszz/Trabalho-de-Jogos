# barra lateral em estilo de legenda de mapa, faixa de comandos, intro em
# abas, cartões de fim e os overlays dos modos de estudo (F1 dijkstra, F2
# perlin, G grade)

import pygame
from renderer import CELL, INK, PAPER, ALERT, ENERGY, resource_icon, shade, draw_x
from world import (TERRAINS, RESOURCES, WATER, GRASS, SAND, FOREST, MOUNTAIN, MAX_ENERGY,
                   WATER_LEVEL, SAND_LEVEL, MOUNTAIN_LEVEL, FOREST_MOISTURE, OCTAVES,
                   ALTITUDE_SCALE, MOISTURE_SCALE)

BG = (218, 203, 166)
CARD = PAPER
MUTED = (112, 94, 70)
LINE = (208, 192, 156)
SAFE = (86, 122, 70)
KEY = (252, 247, 234)
SIDEBAR = pygame.Rect(992, 24, 272, 672)

# ícones pequenos em pixel art, uma letra por cor
ICONS = {
    "energy": ([
        "....kkk",
        "...kyyk",
        "..kyyk.",
        ".kyyykk",
        "kkkyyyk",
        "..kyyk.",
        ".kyyk..",
        ".kyk...",
        ".kk....",
    ], {"k": INK, "y": ENERGY}),
    "bag": ([
        "..kkkk..",
        ".k....k.",
        "kkkkkkkk",
        "kbbbbbbk",
        "kbkkkkbk",
        "kbbbbbbk",
        "kbbbbbbk",
        "kkkkkkkk",
    ], {"k": INK, "b": (176, 104, 70)}),
    "tent": ([
        "....k....",
        "...kok...",
        "..kwook..",
        ".kwwoook.",
        "kwwkkoook",
        "kkkkkkkkk",
    ], {"k": INK, "w": (236, 226, 196), "o": (214, 128, 78)}),
    "steps": ([
        "kk.....",
        "kk.....",
        ".......",
        "...kk..",
        "...kk..",
        ".......",
        "kk.....",
    ], {"k": INK}),
}

def pixel_icon(name, scale=2):
    rows, colors = ICONS[name]
    w = max(len(r) for r in rows)
    s = pygame.Surface((w, len(rows)), pygame.SRCALPHA)
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch in colors:
                s.set_at((x, y), colors[ch])
    return pygame.transform.scale(s, (w * scale, len(rows) * scale))


class Fonts:
    # josefin em dois pesos: semibold para título e número, regular para o resto
    def __init__(self, load):
        bold, regular = "JosefinSans-SemiBold.ttf", "JosefinSans-Regular.ttf"
        self.title = load(bold, 30)
        self.big = load(bold, 26)
        self.body = load(bold, 18)
        self.label = load(regular, 18)
        self.small = load(regular, 16)
        self.tiny = load(regular, 15)
        self.key = load(bold, 15)
        self.caps = load(bold, 13)

def overhang(font, msg):
    # acento de maiúscula (o Á de Água) passa do ascent da josefin e o pygame
    # cresce a imagem por cima. sem descontar isso a palavra descia uns 4 px
    tops = [m[3] for m in font.metrics(msg) if m]
    return max(0, max(tops, default=0) - font.get_ascent())

def text(screen, font, msg, color, pos, anchor="topleft"):
    img = font.render(msg, True, color)
    rect = img.get_rect(**{anchor: pos})
    rect.y -= overhang(font, msg)
    screen.blit(img, rect)
    return rect

def text_mid(screen, font, msg, color, pos, anchor="midleft"):
    # centralizando a caixa inteira o texto da josefin ficava alto, porque
    # metade dela é descendente. então centralizo só a altura das maiúsculas
    img = font.render(msg, True, color)
    x, cy = pos
    top = cy - font.get_ascent() // 2 - overhang(font, msg)
    rect = img.get_rect()
    if anchor == "midleft":
        rect.topleft = (x, top)
    elif anchor == "midright":
        rect.topright = (x, top)
    else:
        rect.midtop = (x, top)
    screen.blit(img, rect)
    return rect

def spaced(screen, font, msg, color, pos, gap=2):
    # cabeçalho em versalete com as letras mais abertas
    x, y = pos
    for ch in msg:
        img = font.render(ch, True, color)
        screen.blit(img, (x, y))
        x += img.get_width() + gap
    return x

ARROWS = {"←": -1, "→": 1}       # a josefin não tem as setas, então eu desenho

def keycap(screen, font, label, x, cy):
    width = 24 if label in ARROWS else font.size(label)[0] + 14
    rect = pygame.Rect(x, cy - 11, max(24, width), 22)
    pygame.draw.rect(screen, INK, rect.move(0, 2), border_radius=4)
    pygame.draw.rect(screen, KEY, rect, border_radius=4)
    pygame.draw.rect(screen, INK, rect, 1, border_radius=4)
    if label in ARROWS:
        d, (mx, my) = ARROWS[label], rect.center
        pygame.draw.line(screen, INK, (mx - 5 * d, my), (mx + 4 * d, my), 2)
        pygame.draw.polygon(screen, INK, [(mx + 5 * d, my), (mx + d, my - 4), (mx + d, my + 4)])
    else:
        text_mid(screen, font, label, INK, (rect.centerx, rect.centery + 1), "center")
    return rect

def cross(screen, color, center, r=3, width=2):
    x, y = center
    pygame.draw.line(screen, color, (x - r, y - r), (x + r, y + r), width)
    pygame.draw.line(screen, color, (x - r, y + r), (x + r, y - r), width)

def steps(n):
    return "1 passo" if n == 1 else "%d passos" % n

def swatch(screen, color, rect):
    pygame.draw.rect(screen, color, rect, border_radius=3)
    pygame.draw.rect(screen, INK, rect, 1, border_radius=3)

def mini_legend(screen, font, x, cy, gap=10, size=12, tent=None):
    # a legenda dos terrenos numa linha só: quadradinho e custo
    for kind in (GRASS, SAND, FOREST, MOUNTAIN, WATER):
        name, cost, color = TERRAINS[kind]
        swatch(screen, color, pygame.Rect(x, cy - size // 2, size, size))
        if cost:
            x = text_mid(screen, font, str(cost), MUTED, (x + size + 4, cy)).right + gap
        else:
            cross(screen, MUTED, (x + size + 8, cy))
            x += size + 12 + gap
    if tent:
        screen.blit(tent, tent.get_rect(midleft=(x, cy - 1)))
        r = text_mid(screen, font, "base", MUTED, (x + tent.get_width() + 4, cy))
        x = r.right
    return x

class Sidebar:
    # quatro blocos (energia, coleta, rota e cursor) separados por um
    # cabeçalho e uma linha fina. a única moldura é a de fora
    def __init__(self, fonts):
        self.f = fonts
        self.icons = {n: pixel_icon(n) for n in ICONS}
        self.res_icons = {k: resource_icon(k) for k in RESOURCES}

    def card(self, screen):
        r = SIDEBAR
        pygame.draw.rect(screen, shade(BG, -22), r.move(0, 3), border_radius=8)
        pygame.draw.rect(screen, CARD, r, border_radius=8)
        pygame.draw.rect(screen, INK, r, 2, border_radius=8)

    def rule(self, screen, y):
        pygame.draw.line(screen, LINE, (SIDEBAR.x + 16, y), (SIDEBAR.right - 16, y), 2)

    def header(self, screen, label, y, x0):
        spaced(screen, self.f.caps, label, MUTED, (x0, y))

    def row(self, screen, label, value, y, x0, right, color=INK, extra=None):
        # extra vai colado à direita do valor, tipo o "/ 47" do total
        text_mid(screen, self.f.label, label, MUTED, (x0, y))
        if extra:
            right = text_mid(screen, self.f.small, extra, MUTED, (right, y), "midright").left - 5
        text_mid(screen, self.f.body, value, color, (right, y), "midright")

    def draw(self, screen, info):
        f = self.f
        self.card(screen)
        x0, right = SIDEBAR.x + 16, SIDEBAR.right - 16
        text(screen, f.title, "Expedição", INK, (x0, 42))
        text(screen, f.small, "seed %d" % info["seed"], MUTED, (x0, 78))
        self.rule(screen, 104)
        self.energy(screen, info, x0, right, 118)
        self.rule(screen, 232)
        self.bag(screen, info, x0, right, 246)
        self.rule(screen, 328)
        if info["mode_panel"] == "perlin":
            self.perlin(screen, info, x0, right, 342)
            return
        self.route(screen, info, x0, right, 342)
        self.rule(screen, 586)
        # no F1 o mapa já mostra os custos, então a busca fica no lugar do cursor
        if info["mode_panel"] == "dijkstra":
            self.dijkstra(screen, info, x0, right, 600)
        else:
            self.cursor(screen, info, x0, right, 600)

    # -----------------------------------------------------

    def energy(self, screen, info, x0, right, y):
        f = self.f
        self.header(screen, "ENERGIA", y, x0)
        energy = info["energy"]
        screen.blit(self.icons["energy"], (x0, y + 28))
        r = text(screen, f.big, str(energy), INK, (x0 + 22, y + 28))
        text(screen, f.small, "/ %d" % MAX_ENERGY, MUTED, (r.right + 6, y + 36))
        bar = pygame.Rect(x0, y + 62, right - x0, 14)
        pygame.draw.rect(screen, LINE, bar, border_radius=4)
        unit = bar.w / MAX_ENERGY
        fill = bar.copy()
        fill.w = round(unit * max(0, energy))
        pygame.draw.rect(screen, ENERGY, fill, border_radius=4)
        route = info.get("route")
        if route and not info["walking"]:
            # a parte que a viagem vai gastar fica listrada, e a marca mostra
            # quanto precisa sobrar para voltar. passando pela base pode até
            # chegar com mais do que tem agora, aí não listra nada
            after = route.arrival(energy)
            after = 0 if after is None else min(after, energy)
            spend = pygame.Rect(bar.x + round(unit * after), bar.y, round(unit * (energy - after)), bar.h)
            for sx in range(spend.x - bar.h, spend.right, 5):
                pygame.draw.line(screen, shade(ENERGY, -60), (max(sx, spend.x), bar.y + (max(sx, spend.x) - sx)),
                                 (min(sx + bar.h, spend.right), bar.y + min(bar.h, spend.right - sx)), 2)
            back = info.get("back")
            if back is not None:
                mx = bar.x + round(unit * min(back, MAX_ENERGY))
                color = ALERT if after < back else INK
                pygame.draw.line(screen, color, (mx, bar.y - 4), (mx, bar.bottom + 3), 2)
                pygame.draw.polygon(screen, color, [(mx - 4, bar.bottom + 8), (mx + 4, bar.bottom + 8), (mx, bar.bottom + 3)])
        pygame.draw.rect(screen, INK, bar, 1, border_radius=4)
        # passos e gasto lado a lado, para mostrar que distância não é custo
        text(screen, f.tiny, "%s  ·  %d de energia gasta" % (steps(info["walked"]), info["spent"]), MUTED, (x0, y + 90))

    def bag(self, screen, info, x0, right, y):
        f = self.f
        self.header(screen, "COLETA", y, x0)
        cy = y + 34
        screen.blit(self.icons["bag"], (x0, cy - 9))
        text_mid(screen, f.label, "Na mochila", MUTED, (x0 + 24, cy))
        bag = info["bag"]
        r = text_mid(screen, f.body, str(len(bag)), INK, (right, cy), "midright")
        for i, kind in enumerate(bag[:6]):
            icon = self.res_icons[kind]
            screen.blit(icon, icon.get_rect(midright=(r.left - 8 - i * 14, cy)))
        cy += 28
        screen.blit(self.icons["tent"], (x0 - 1, cy - 7))
        text_mid(screen, f.label, "Na base", MUTED, (x0 + 24, cy))
        r = text_mid(screen, f.small, "/ %d" % info["total"], MUTED, (right, cy), "midright")
        text_mid(screen, f.body, str(info["deposited"]), INK, (r.left - 5, cy), "midright")

    def status(self, screen, label, color, detail, y, x0):
        pygame.draw.circle(screen, color, (x0 + 4, y), 4)
        text_mid(screen, self.f.body, label, color, (x0 + 14, y))
        if detail:
            text_mid(screen, self.f.small, detail, MUTED, (x0 + 14, y + 24))

    def route(self, screen, info, x0, right, y):
        f = self.f
        self.header(screen, "ROTA", y, x0)
        route, state = info.get("route"), info.get("route_state")
        cy = y + 34
        if info["walking"]:
            left, cost = info["remaining"]
            self.status(screen, "A caminho", INK, "Esc para na próxima célula", cy, x0)
            self.row(screen, "Faltam", steps(left), cy + 62, x0, right)
            self.row(screen, "Energia a gastar", str(cost), cy + 88, x0, right)
            return
        if state == "blocked":
            self.status(screen, "Inalcançável", ALERT, "água no destino ou sem caminho", cy, x0)
            return
        if not route:
            text_mid(screen, f.body, "Leve os %d achados à base" % info["total"], INK, (x0, cy))
            text_mid(screen, f.small, "clique no mapa para planejar", MUTED, (x0, cy + 28))
            text_mid(screen, f.small, "uma rota a partir do explorador", MUTED, (x0, cy + 50))
            return

        # o número que decide: ida + volta contra a energia que se tem. se a
        # rota passa pela base, só conta o trecho depois da recarga
        energy, back = info["energy"], info.get("back") or 0
        have, spend = route.leg(energy)
        total = spend + back
        enough = state != "short" and total <= have
        via_base = spend != route.cost
        self.row(screen, "Ida depois da base" if via_base else "Ida", str(spend), cy, x0, right)
        self.row(screen, "Volta", str(back), cy + 26, x0, right)
        self.row(screen, "Total", str(total), cy + 52, x0, right, INK if enough else ALERT, "/ %d" % have)

        cy += 88
        if state == "short":
            # stop é a célula que ele não paga, então ele para na anterior
            stop = route.runs_out_at(energy)
            detail = "não paga nem o primeiro passo" if stop == 1 else "para no passo %d de %d" % (stop - 1, route.steps)
            self.status(screen, "Energia não chega", ALERT, detail, cy, x0)
        elif not enough:
            self.status(screen, "Sem retorno", ALERT, "faltam %d de energia para voltar" % (total - have), cy, x0)
        else:
            self.status(screen, "Com retorno", SAFE, "sobram %d depois de voltar" % (have - total), cy, x0)
        text_mid(screen, f.small, "%s até o destino" % steps(route.steps), MUTED, (x0 + 14, cy + 48))

        # comparação com a rota de menor distância (mesmo dijkstra, peso 1)
        cy += 84
        short = info.get("short")
        if short and short.cost > route.cost:
            saving = round(100 * (short.cost - route.cost) / short.cost)
            text_mid(screen, f.tiny, "menor distância: %d passos, custa %d" % (short.steps, short.cost), MUTED, (x0, cy))
            text_mid(screen, f.body, "%d%% mais econômica" % saving, SAFE, (x0, cy + 24))
            text_mid(screen, f.tiny, "+%d passos" % (route.steps - short.steps), MUTED, (right, cy + 24), "midright")
        else:
            text_mid(screen, f.tiny, "a rota mais barata já é", MUTED, (x0, cy))
            text_mid(screen, f.small, "a de menor distância", INK, (x0, cy + 22))

    def cursor(self, screen, info, x0, right, y):
        f = self.f
        self.header(screen, "CURSOR", y, x0)
        hover = info.get("hover")
        cy = y + 34
        if hover is None:
            text_mid(screen, f.small, "fora do mapa", MUTED, (x0, cy))
        else:
            name, cost, color = TERRAINS[info["hover_terrain"]]
            pygame.draw.circle(screen, color, (x0 + 6, cy), 6)
            pygame.draw.circle(screen, INK, (x0 + 6, cy), 6, 1)
            r = text_mid(screen, f.body, name, INK, (x0 + 18, cy))
            text_mid(screen, f.tiny, "(%d, %d)" % hover, MUTED, (r.right + 8, cy))
            text_mid(screen, f.body, "Custo %d" % cost if cost else "intransitável", INK if cost else ALERT, (right, cy), "midright")
        mini_legend(screen, f.tiny, x0, cy + 32, tent=self.icons["tent"])

    def dijkstra(self, screen, info, x0, right, y):
        f = self.f
        rp = info.get("replay")
        self.header(screen, "DIJKSTRA", y, x0)
        if rp:
            text(screen, f.tiny, "passo %d de %d" % (rp.k, len(rp.search.order)), MUTED, (right, y), "topright")
        items = ((CLOSED_LOW, "fechada"), (FRONTIER, "fronteira"), (INK, "caminho"), (HATCH, "intransitável"))
        for i, (color, name) in enumerate(items):
            cx = x0 + (i % 2) * 120
            cy = y + 34 + (i // 2) * 24
            swatch(screen, color, pygame.Rect(cx, cy - 6, 12, 12))
            text_mid(screen, f.small, name, INK, (cx + 18, cy))
        if rp:
            text_mid(screen, f.tiny, "fechadas %d  ·  na fila %d" % (len(rp.closed), len(rp.frontier)), MUTED, (x0, y + 84))
        else:
            text_mid(screen, f.tiny, "planeje uma rota para ver a busca", MUTED, (x0, y + 84))

    def perlin(self, screen, info, x0, right, y):
        f = self.f
        field = info["noise_field"]
        names = ("Altitude", "Umidade", "Classificação")
        self.header(screen, "PERLIN NOISE", y, x0)
        text_mid(screen, f.body, names[field], INK, (right, y + 6), "midright")
        text_mid(screen, f.tiny, "%d oitavas  ·  escala %g / %g células" % (OCTAVES, ALTITUDE_SCALE, MOISTURE_SCALE), MUTED, (x0, y + 30))
        # régua de 0 a 1 com os limiares e o valor da célula sob o cursor
        bar = pygame.Rect(x0 + 4, y + 52, 18, 150)
        for i in range(bar.h):
            v = 1 - i / bar.h
            if field < 2:
                g = int(v * 255)
                c = (g, g, g)
            else:
                c = TERRAINS[WATER if v < WATER_LEVEL else SAND if v < SAND_LEVEL else MOUNTAIN if v > MOUNTAIN_LEVEL else GRASS][2]
            pygame.draw.line(screen, c, (bar.x, bar.y + i), (bar.right - 1, bar.y + i))
        pygame.draw.rect(screen, INK, bar, 1)
        marks = ((FOREST_MOISTURE, "floresta acima de %.2f" % FOREST_MOISTURE),) if field == 1 else (
            (WATER_LEVEL, "água abaixo de %.2f" % WATER_LEVEL), (SAND_LEVEL, "areia até %.2f" % SAND_LEVEL),
            (MOUNTAIN_LEVEL, "montanha acima de %.2f" % MOUNTAIN_LEVEL))
        # areia e água ficam a 0.08 uma da outra, e os rótulos se encostavam.
        # o traço fica no lugar certo e só o texto se afasta
        last = None
        for v, label in sorted(marks, key=lambda m: -m[0]):
            my = bar.y + round((1 - v) * bar.h)
            pygame.draw.line(screen, INK, (bar.x - 4, my), (bar.right + 4, my), 1)
            ty = my if last is None else max(my, last + 17)
            text_mid(screen, f.tiny, label, INK, (bar.right + 10, ty))
            last = ty
        hover = info.get("hover")
        if hover is not None:
            alt, moist = info["hover_noise"]
            v = moist if field == 1 else alt
            my = bar.y + round((1 - v) * bar.h)
            pygame.draw.polygon(screen, ALERT, [(bar.x - 10, my - 5), (bar.x - 10, my + 5), (bar.x - 2, my)])
        y = bar.bottom + 18
        self.rule(screen, y)
        y += 12
        self.header(screen, "CURSOR", y, x0)
        if hover is None:
            text_mid(screen, f.small, "fora do mapa", MUTED, (x0, y + 30))
            return
        alt, moist = info["hover_noise"]
        name, cost, color = TERRAINS[info["hover_terrain"]]
        text(screen, f.tiny, "(%d, %d)" % hover, MUTED, (right, y), "topright")
        self.row(screen, "altitude", "%.3f" % alt, y + 30, x0, right)
        self.row(screen, "umidade", "%.3f" % moist, y + 54, x0, right)
        pygame.draw.circle(screen, color, (x0 + 6, y + 80), 6)
        pygame.draw.circle(screen, INK, (x0 + 6, y + 80), 6, 1)
        text_mid(screen, f.body, name, INK, (x0 + 18, y + 80))
        text_mid(screen, f.body, "Custo %d" % cost if cost else "intransitável", INK, (right, y + 80), "midright")


# ---------------------------------------------------------
# overlays
# ---------------------------------------------------------

CLOSED_LOW = (250, 226, 150)
CLOSED_HIGH = (214, 92, 62)
FRONTIER = (255, 252, 240)
HATCH = (46, 62, 92)

def heat(t):
    t = max(0.0, min(1.0, t))
    return tuple(round(a + (b - a) * t) for a, b in zip(CLOSED_LOW, CLOSED_HIGH))

def draw_dijkstra(screen, origin, world, replay, font, route=None, short=None, pieces=None):
    ox, oy = origin
    layer = pygame.Surface((world.cols * CELL, world.rows * CELL), pygame.SRCALPHA)
    # apago o mapa por baixo para as cores da busca aparecerem
    layer.fill((*PAPER, 120))
    # água hachurada
    for cell in world.cells():
        if world.at(cell) == WATER:
            x, y = cell[0] * CELL, cell[1] * CELL
            for k in range(-CELL, CELL, 8):
                pygame.draw.line(layer, (*HATCH, 110), (x + max(0, k), y + max(0, -k)), (x + min(CELL, CELL + k), y + min(CELL, CELL - k)), 2)
    top = max((replay.search.dist[c] for c in replay.closed), default=1) or 1
    for c in replay.closed:
        d = replay.search.dist[c]
        pygame.draw.rect(layer, (*heat(d / top), 150), (c[0] * CELL, c[1] * CELL, CELL, CELL))
    for c in replay.frontier:
        pygame.draw.rect(layer, (*FRONTIER, 190), (c[0] * CELL, c[1] * CELL, CELL, CELL))
        pygame.draw.rect(layer, (*FRONTIER, 255), (c[0] * CELL + 1, c[1] * CELL + 1, CELL - 2, CELL - 2), 2)
    screen.blit(layer, origin)
    for c in replay.closed:
        img = font.render(str(replay.search.dist[c]), True, INK)
        screen.blit(img, img.get_rect(center=(ox + c[0] * CELL + CELL // 2, oy + c[1] * CELL + CELL // 2)))
    for c, cost in replay.frontier.items():
        img = font.render(str(cost), True, MUTED)
        screen.blit(img, img.get_rect(center=(ox + c[0] * CELL + CELL // 2, oy + c[1] * CELL + CELL // 2)))
    if replay.done:
        if short and route and short.cells != route.cells:
            pts = [(ox + x * CELL + CELL // 2, oy + y * CELL + CELL // 2) for x, y in short.cells]
            pygame.draw.lines(screen, (90, 90, 110), False, pts, 2)

def noise_surface(world, field):
    surf = pygame.Surface((world.cols, world.rows))
    for x, y in world.cells():
        if field == 2:
            c = TERRAINS[world.terrain[y][x]][2]
        else:
            v = (world.altitude if field == 0 else world.moisture)[y][x]
            g = int(v * 255)
            c = (g, g, g)
        surf.set_at((x, y), c)
    return pygame.transform.scale(surf, (world.cols * CELL, world.rows * CELL))

def draw_grid(screen, origin, world, color=(40, 40, 30), alpha=60):
    layer = pygame.Surface((world.cols * CELL, world.rows * CELL), pygame.SRCALPHA)
    for x in range(1, world.cols):
        pygame.draw.line(layer, (*color, alpha), (x * CELL, 0), (x * CELL, world.rows * CELL))
    for y in range(1, world.rows):
        pygame.draw.line(layer, (*color, alpha), (0, y * CELL), (world.cols * CELL, y * CELL))
    screen.blit(layer, origin)

def draw_keys(screen, font, keys, x, cy, gap=22):
    # keys é uma lista de (tecla, rótulo, ligada). devolve onde terminou
    for key, label, on in keys:
        cap = keycap(screen, font, key, x, cy)
        if not label:
            x = cap.right + 6
            continue
        lab = text_mid(screen, font, label, INK if on else MUTED, (cap.right + 7, cy))
        x = lab.right + gap
        if on:
            pygame.draw.circle(screen, SAFE, (lab.right + 7, cy), 3)
            x += 10
    return x

def keys_width(font, keys, gap=22):
    w = 0
    for key, label, on in keys:
        cap = 24 if key in ARROWS else max(24, font.size(key)[0] + 14)
        w += cap + 6 if not label else cap + 7 + font.size(label)[0] + gap + (10 if on else 0)
    return w - gap

def draw_keybar(screen, fonts, keys, center_x, cy):
    # os comandos saíram da lateral e ficam numa faixa só embaixo do mapa
    draw_keys(screen, fonts.key, keys, center_x - keys_width(fonts.key, keys) // 2, cy)

def draw_card(screen, fonts, center, title, lines, keys):
    w = 380
    h = 84 + len(lines) * 24 + 44
    r = pygame.Rect(0, 0, w, h)
    r.center = center
    pygame.draw.rect(screen, shade(BG, -40), r.move(0, 4), border_radius=10)
    pygame.draw.rect(screen, CARD, r, border_radius=10)
    pygame.draw.rect(screen, INK, r, 2, border_radius=10)
    text(screen, fonts.title, title, INK, (r.centerx, r.y + 26), "midtop")
    for i, line in enumerate(lines):
        text_mid(screen, fonts.label, line, MUTED, (r.centerx, r.y + 80 + i * 24), "center")
    keys = [(k, l, False) for k, l in keys]
    draw_keys(screen, fonts.key, keys, r.centerx - keys_width(fonts.key, keys) // 2, r.bottom - 30)

# ---------------------------------------------------------
# intro em abas
# ---------------------------------------------------------

INTRO = (
    ("Objetivo", ("Explore o mapa e colete os %(total)d achados.",
                  "Eles só contam quando chegam ao acampamento.")),
    ("Energia", ("Entrar em cada terreno gasta energia.",
                 "Você começa com %(max)d, e a água não dá para atravessar.")),
    ("Rotas", ("Clique no mapa para planejar uma rota.",
               "O Dijkstra acha a de menor gasto, não a mais curta.",
               "Enter, ou outro clique no destino, para ir.")),
    ("Acampamento", ("Lá a energia enche de novo e os achados",
                     "da mochila ficam guardados. Se a energia",
                     "acabar no caminho, a mochila se perde.")),
)

def dashed(screen, pts, color=INK):
    # o mesmo tracejado de papel e tinta da rota no mapa, só que parado
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        n = abs(bx - ax) + abs(by - ay)
        sx, sy = (bx > ax) - (bx < ax), (by > ay) - (by < ay)
        for i in range(0, n, 14):
            x, y = ax + sx * i, ay + sy * i
            for k in range(0, min(8, n - i)):
                pygame.draw.rect(screen, PAPER, (x + sx * k - 3, y + sy * k - 3, 7, 7))
        for i in range(0, n, 14):
            x, y = ax + sx * i, ay + sy * i
            for k in range(0, min(8, n - i)):
                pygame.draw.rect(screen, color, (x + sx * k - 1, y + sy * k - 1, 3, 3))

def intro_art(screen, fonts, page, cx, cy, art):
    if page == 0:
        for i, kind in enumerate((GRASS, SAND, FOREST, MOUNTAIN)):
            x = cx + (i - 1.5) * 76
            ring = pygame.Rect(0, 0, 40, 14)
            ring.center = (x, cy + 18)
            pygame.draw.ellipse(screen, LINE, ring, 2)
            icon = art["resources"][kind]
            screen.blit(icon, icon.get_rect(midbottom=(x, cy + 16)))
    elif page == 1:
        for i, kind in enumerate((GRASS, SAND, FOREST, MOUNTAIN, WATER)):
            name, cost, color = TERRAINS[kind]
            x = cx + (i - 2) * 88
            swatch(screen, color, pygame.Rect(x - 13, cy - 30, 26, 26))
            text_mid(screen, fonts.small, name, MUTED, (x, cy + 10), "center")
            if cost:
                text_mid(screen, fonts.body, str(cost), INK, (x, cy + 32), "center")
            else:
                cross(screen, ALERT, (x, cy + 32), 4)
    elif page == 2:
        # a rota dá a volta na montanha: mais passos, menos energia
        hill = pygame.Rect(0, 0, 40, 40)
        hill.center = (cx, cy + 6)
        swatch(screen, TERRAINS[MOUNTAIN][2], hill)
        text_mid(screen, fonts.body, "8", INK, hill.center, "center")
        left, right = cx - 120, cx + 120
        dashed(screen, [(left, cy + 6), (cx - 44, cy + 6), (cx - 44, cy - 30), (cx + 44, cy - 30), (cx + 44, cy + 6), (right - 14, cy + 6)])
        sprite = art["sprite"]
        screen.blit(sprite, sprite.get_rect(midbottom=(left - 16, cy + 26)))
        draw_x(screen, right, cy + 6, INK)
    else:
        tent = art["tent"]
        screen.blit(tent, tent.get_rect(midright=(cx - 16, cy)))
        energy = art["energy"]
        screen.blit(energy, energy.get_rect(midleft=(cx + 16, cy)))
        r = text_mid(screen, fonts.big, str(MAX_ENERGY), INK, (cx + 16 + energy.get_width() + 8, cy))
        text_mid(screen, fonts.small, "/ %d" % MAX_ENERGY, MUTED, (r.right + 6, cy + 2))

def draw_intro(screen, fonts, center, page, total, art):
    r = pygame.Rect(0, 0, 540, 360)
    r.center = center
    pygame.draw.rect(screen, shade(BG, -40), r.move(0, 4), border_radius=10)
    pygame.draw.rect(screen, CARD, r, border_radius=10)
    pygame.draw.rect(screen, INK, r, 2, border_radius=10)
    spaced(screen, fonts.caps, "COMO JOGAR", MUTED, (r.x + 24, r.y + 22))
    text(screen, fonts.tiny, "%d / %d" % (page + 1, len(INTRO)), MUTED, (r.right - 24, r.y + 22), "topright")
    title, lines = INTRO[page]
    text(screen, fonts.title, title, INK, (r.centerx, r.y + 50), "midtop")
    intro_art(screen, fonts, page, r.centerx, r.y + 140, art)
    for i, line in enumerate(lines):
        msg = line % {"total": total, "max": MAX_ENERGY}
        text_mid(screen, fonts.label, msg, INK if i == 0 else MUTED, (r.centerx, r.y + 210 + i * 24), "center")
    for i in range(len(INTRO)):
        x = r.centerx + (i - (len(INTRO) - 1) / 2) * 16
        if i == page:
            pygame.draw.circle(screen, INK, (x, r.bottom - 60), 4)
        else:
            pygame.draw.circle(screen, LINE, (x, r.bottom - 60), 4)
    last = page == len(INTRO) - 1
    keys = [("←", "", False), ("→", "navegar", False),
            ("Enter", "começar" if last else "próximo", False), ("Esc", "pular", False)]
    draw_keys(screen, fonts.key, keys, r.centerx - keys_width(fonts.key, keys) // 2, r.bottom - 30)
