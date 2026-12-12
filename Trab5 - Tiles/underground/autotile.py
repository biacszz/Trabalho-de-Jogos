# autotile por quadrantes, que é o centro deste trabalho.
#
# o mapa lógico é só uma grade de números: 0 é vazio e qualquer outro valor
# é sólido (terra, minério ou rocha-mãe). a grade não sabe nada de desenho.
# quem decide como cada tile de terreno aparece na tela é o autotile: ele
# olha os vizinhos de cada célula e escolhe o desenho certo pra terra se
# mesclar com o túnel, com chão, teto, parede e cantos chanfrados.
#
# a ideia do método por quadrantes:
#   - cada tile de 32x32 é dividido em 4 quadrantes de 16x16, um por canto;
#   - cada quadrante só olha os 3 vizinhos do próprio canto. no quadrante de
#     cima à esquerda, por exemplo, são o da esquerda, o de cima e o da
#     diagonal de cima à esquerda:
#       h = o vizinho do lado (esquerda ou direita),
#       v = o vizinho vertical (cima ou baixo),
#       d = o vizinho da diagonal entre os dois;
#   - cada vizinho é sólido (1) ou vazio (0), então são 2³ = 8 combinações,
#     que caem em só 5 desenhos:
#
#       h  v  d   caso
#       0  0  *   E  canto externo    (vazio do lado e na vertical: a ponta
#                                      do bloco fica exposta e eu chanfro)
#       1  0  *   H  borda horizontal (a borda corre na horizontal, é chão
#                                      ou teto: só a vertical está vazia)
#       0  1  *   V  borda vertical   (a borda corre na vertical, é parede:
#                                      só o lado está vazio)
#       1  1  0   I  canto interno    (lado e vertical sólidos, só a
#                                      diagonal vazia: sobra um cantinho
#                                      de túnel encostando na quina)
#       1  1  1   C  cheio            (cercado de terra, sem borda nenhuma)
#
#   o "*" quer dizer que tanto faz: se h ou v está vazio, a borda já aparece
#   por causa dele, e a diagonal não muda o desenho. por isso 8 combinações
#   viram 5 casos (E e H e V valem pros dois valores de d).
#
# comparando com o padrão 47, que precisa de 47 desenhos de tile inteiro
# (um pra cada combinação dos 8 vizinhos que faz diferença), aqui bastam
# 5 desenhos de quadrante x 4 cantos = 20 pedacinhos. as 47 combinações
# aparecem sozinhas da junção dos 4 quadrantes, porque cada canto do tile
# resolve o seu pedaço sem depender dos outros três.
#
# como os 20 pedaços são feitos (build_tileset):
#   - desenho só o quadrante de cima à esquerda de cada caso e espelho na
#     horizontal e/ou na vertical pros outros 3 cantos;
#   - cada pedaço tem duas partes: a máscara, que recorta a textura da
#     rocha (no caso E ela tira a ponta na diagonal), e a borda, que é a
#     faixa colorida desenhada por cima (chão, teto ou parede);
#   - espelhar não troca a cor, então os quadrantes de cima saem com a cor
#     de chão (clara, com dentes) e os de baixo com a cor de teto (escura);
#   - cada camada do subsolo tem a sua paleta, então gero os 20 pedaços uma
#     vez por camada, e mais uma vez pra rocha-mãe.
#
# como o mapa é desenhado (TileMap):
#   - desenho o mapa inteiro uma vez numa Surface só. em cada célula sólida
#     colo a textura, depois, pra cada um dos 4 cantos, calculo o caso
#     (corner_case), multiplico a máscara e colo a borda;
#   - quando uma célula muda (cavar ou encher), só ela e as 8 vizinhas podem
#     mudar de caso, porque nenhum outro quadrante olha pra ela. então
#     redesenho no máximo 9 tiles por edição em vez do mapa todo.
#
# no modo debug (F1), draw_debug divide cada tile sólido nos 4 quadrantes e
# escreve a letra do caso que cada um escolheu, com a cor de CASE_COLORS.

import random
import pygame
from art import gem, mix, poly, smooth, tone

TILE = 32            # px de um tile na tela
QUAD = TILE // 2     # px de um quadrante na tela

EMPTY, DIRT, DIAMOND, COPPER, GOLD, BEDROCK, COAL, IRON, RUBY = range(9)
CASES = ("C", "H", "V", "E", "I")
# os 4 cantos de um tile, guardados como a direção (dx, dy) do vizinho
# diagonal daquele canto: (-1, -1) é o quadrante de cima à esquerda, (1, 1)
# o de baixo à direita. o h do canto fica em (dx, 0) e o v em (0, dy)
CORNERS = ((-1, -1), (1, -1), (-1, 1), (1, 1))

# cor da letra de cada caso no modo debug (F1)
CASE_COLORS = {"C": (255, 255, 255), "H": (255, 210, 94), "V": (95, 227, 208),
               "E": (255, 143, 163), "I": (185, 163, 255)}

# a superfície tem duas entradas com a mesma paleta: só as primeiras linhas
# ganham a borda de grama
EARTH = {"name": "Superfície", "base": (60, 62, 106), "light": (246, 130, 62), "props": "earthy"}
STRATA = (
    (0, dict(EARTH, grass=True)),
    (4, EARTH),
    (14, {"name": "Ardósia", "base": (30, 50, 84), "light": (70, 200, 220), "props": "stone"}),
    (26, {"name": "Cristais", "base": (54, 40, 98), "light": (230, 90, 186), "props": "crystal"}),
    (36, {"name": "Profundo", "base": (34, 31, 68), "light": (120, 127, 221), "props": "crystal"}),
)
BEDROCK_PALETTE = {"base": (31, 34, 52), "light": (164, 165, 187)}
GRASS = ((128, 204, 98), (70, 150, 84))

# nome e cor de cada minério na HUD e nas partículas, na ordem do inventário
ORES = {
    COAL: ("Carvão", (182, 191, 214)),
    COPPER: ("Cobre", (240, 174, 136)),
    IRON: ("Ferro", (207, 215, 225)),
    GOLD: ("Ouro", (255, 224, 120)),
    RUBY: ("Rubi", (247, 146, 184)),
    DIAMOND: ("Diamante", (200, 195, 255)),
}
ORE_ART = {COAL: "coal", COPPER: "copper", IRON: "iron", GOLD: "gold",
           RUBY: "ruby", DIAMOND: "diamond"}

def quad_case(h, v, d):
    # a regra inteira do autotile por quadrantes, igual à tabela do topo
    if not h and not v: return "E"
    if h and not v: return "H"
    if v and not h: return "V"
    return "C" if d else "I"

def stratum_for_row(y):
    # índice da camada (paleta) que vale pra linha y da grade
    index = 0
    for i, (start, _) in enumerate(STRATA):
        if y >= start: index = i
    return index

def edge_colors(info):
    # chão claro puxado pra luz da camada, parede um tom acima da rocha e
    # teto um tom abaixo
    base = info["base"]
    rim = mix(tone(base, 44), info["light"], 0.28)
    colors = {"rim": rim, "teeth": mix(base, rim, 0.45), "side": tone(base, 12), "dark": tone(base, -16)}
    if info.get("grass"):
        colors["rim"], colors["teeth"] = GRASS
    return colors

# ---------------------------------------------------------
# os 20 pedaços (5 casos x 4 cantos), por camada
# ---------------------------------------------------------

# medidas no quadrante de 16x16, desenhado como o canto de cima à esquerda
# (os vizinhos h e v ficam à esquerda e em cima)
BAND = 5       # faixa do chão ou do teto
SIDE = 3       # faixa da parede
CUT = 7        # tamanho do chanfro do canto externo
DIAG = 5       # largura da faixa no chanfro

def corner_shape(case):
    # contorno sólido do pedaço. só o E perde a ponta, cortada na diagonal
    if case == "E":
        return [(0, CUT), (CUT, 0), (16, 0), (16, 16), (0, 16)]
    return [(0, 0), (16, 0), (16, 16), (0, 16)]

def draw_edges(s, k, case, top, colors):
    # a faixa da borda por cima do miolo. em cima é chão (claro, com dentes
    # em zigue-zague), embaixo é teto (escuro, liso)
    band = colors["rim"] if top else colors["dark"]
    teeth = []
    if case == "H":
        poly(s, k, band, [(0, 0), (16, 0), (16, BAND), (0, BAND)])
        teeth = [0, 8]
    elif case == "V":
        poly(s, k, colors["side"], [(0, 0), (SIDE, 0), (SIDE, 16), (0, 16)])
    elif case == "I":
        # as faixas dos dois vizinhos se encontram nesse canto: fecho a
        # junta com um triângulo pequeno
        poly(s, k, band, [(0, 0), (BAND + 1, 0), (0, BAND + 1)])
    elif case == "E":
        inner_x, inner_y = CUT + DIAG - BAND, CUT + DIAG - SIDE
        poly(s, k, band, [(0, CUT), (CUT, 0), (16, 0), (16, BAND), (inner_x, BAND), (SIDE, inner_y), (SIDE, 16), (0, 16)])
        poly(s, k, colors["side"], [(0, inner_y + 2), (SIDE, inner_y + 2), (SIDE, 16), (0, 16)])
        teeth = [8]
    if top:
        for x in teeth:
            poly(s, k, colors["teeth"], [(x, BAND), (x + 8, BAND), (x + 4, BAND + 4)])

def build_tileset(info):
    # os 20 pedaços de uma camada, na chave (caso, dx, dy) -> (máscara, borda).
    # desenho sempre o canto de cima à esquerda e espelho pros outros 3
    # (dx > 0 espelha na horizontal, dy > 0 na vertical). espelhar não troca
    # a cor, então os de cima já saem com cor de chão e os de baixo com cor
    # de teto. a máscara é branca onde o tile é sólido e transparente fora:
    # multiplicada sobre a textura, ela recorta o chanfro do caso E
    colors = edge_colors(info)
    pieces = {}
    for case in CASES:
        for dx, dy in CORNERS:
            top = dy < 0
            mask = smooth((QUAD, QUAD), lambda s, k: poly(s, k, (255, 255, 255), corner_shape(case)), (255, 255, 255))
            edge = smooth((QUAD, QUAD), lambda s, k: draw_edges(s, k, case, top, colors), info["base"])
            mask = pygame.transform.flip(mask, dx > 0, dy > 0)
            edge = pygame.transform.flip(edge, dx > 0, dy > 0)
            pieces[(case, dx, dy)] = (mask, edge)
    return pieces

def build_texture(w, h):
    # malha de triângulos do tamanho do mapa. as linhas da malha caem sempre
    # no começo de cada camada, então a divisa entre camadas é a própria
    # linha da malha, que sobe e desce um pouco
    rng = random.Random(7)
    bounds = sorted(set([start for start, _ in STRATA if start < h] + [h]))
    ys, row_layer = [], []
    for a, b in zip(bounds, bounds[1:]):
        n = max(1, round((b - a) * TILE / 44))
        for i in range(n):
            ys.append(a * TILE + i * (b - a) * TILE / n)
            row_layer.append(stratum_for_row(a))
    ys.append(h * TILE)
    cols = max(1, round(w * TILE / 48))
    xs = [i * w * TILE / cols for i in range(cols + 1)]
    points = []
    for j, y in enumerate(ys):
        row = []
        for i, x in enumerate(xs):
            jx = 0 if i in (0, cols) else rng.uniform(-14, 14)
            jy = 0 if j in (0, len(ys) - 1) else rng.uniform(-9, 9)
            row.append((x + jx, y + jy))
        points.append(row)
    surf = pygame.Surface((w * TILE, h * TILE), pygame.SRCALPHA)
    for j in range(len(ys) - 1):
        base = STRATA[row_layer[j]][1]["base"]
        for i in range(cols):
            a, b = points[j][i], points[j][i + 1]
            c, d = points[j + 1][i], points[j + 1][i + 1]
            pair = ((a, b, d), (a, d, c)) if rng.random() < 0.5 else ((a, b, c), (b, d, c))
            for tri in pair:
                pygame.draw.polygon(surf, tone(base, rng.choice((-5, -2, 0, 3, 6))), tri)
    return surf

def build_ore_overlays():
    # o minério encravado no meio da rocha, com sombra. a segunda variante é
    # o mesmo desenho espelhado
    overlays = {}
    for ore, kind in ORE_ART.items():
        art = gem(kind, 23, shadow=True)
        tile = pygame.Surface((TILE, TILE), pygame.SRCALPHA)
        tile.blit(art, art.get_rect(center=(TILE // 2, TILE // 2)))
        overlays[ore] = [tile, pygame.transform.flip(tile, True, False)]
    return overlays

def build_bedrock():
    art = pygame.Surface((TILE, TILE), pygame.SRCALPHA)
    base = BEDROCK_PALETTE["base"]
    art.fill(base)
    pygame.draw.polygon(art, tone(base, 13), ((0, 8), (TILE // 2, 24), (TILE - 1, 8)))
    pygame.draw.polygon(art, tone(base, 6), ((0, 8), (TILE // 2, 24), (0, TILE - 1)))
    return art

# ---------------------------------------------------------
# o mapa
# ---------------------------------------------------------

class TileMap:
    # guarda a grade lógica e uma Surface com o mapa inteiro já desenhado.
    # desenhar 4 quadrantes de cada um dos milhares de tiles todo frame seria
    # desperdício, porque o mapa só muda quando alguém cava ou enche um tile.
    # então desenho tudo uma vez (render_all) e, quando uma célula muda,
    # redesenho só ela e as 8 vizinhas, que são as únicas cujos quadrantes
    # olham pra ela e podem ter mudado de caso
    def __init__(self, cells):
        self.cells = cells
        self.h = len(cells)
        self.w = len(cells[0])
        self.tilesets = [build_tileset(pal) for _, pal in STRATA]
        self.bedrock_tileset = build_tileset(BEDROCK_PALETTE)
        self.texture = build_texture(self.w, self.h)
        self.bedrock_art = build_bedrock()
        self.ore_icons = {ore: gem(kind, 28) for ore, kind in ORE_ART.items()}
        self.ore_overlays = build_ore_overlays()
        self.surface = pygame.Surface((self.w * TILE, self.h * TILE), pygame.SRCALPHA)
        self.render_all()

    # consulta

    def get(self, x, y):
        if 0 <= x < self.w and 0 <= y < self.h:
            return self.cells[y][x]
        return EMPTY if y < 0 else DIRT

    def solid(self, x, y):
        # fora do mapa (ver get) as laterais e o fundo contam como terra, pra
        # não aparecer borda nos limites, e o céu acima conta como vazio
        return self.get(x, y) != EMPTY

    def corner_case(self, x, y, dx, dy):
        # qual dos 5 casos vale pro quadrante (dx, dy) da célula (x, y): o h é
        # o vizinho do lado desse canto, o v o vertical e o d o da diagonal
        return quad_case(self.solid(x + dx, y), self.solid(x, y + dy), self.solid(x + dx, y + dy))

    # mudança

    def set_cell(self, x, y, value):
        # troca uma célula e redesenha só ela e as 8 vizinhas. a rocha-mãe e
        # o que fica fora do mapa não mudam. devolve True se algo mudou
        if not (0 <= x < self.w and 0 <= y < self.h) or self.cells[y][x] in (value, BEDROCK):
            return False
        self.cells[y][x] = value
        for ny in range(y - 1, y + 2):
            for nx in range(x - 1, x + 2):
                self.render_cell(nx, ny)
        return True

    # desenho

    def render_cell(self, x, y):
        # textura da camada (ou a arte da rocha-mãe), depois os 4 quadrantes:
        # a máscara recorta o formato e a borda vem por cima. o minério entra
        # por último, alternando entre o desenho normal e o espelhado
        if not (0 <= x < self.w and 0 <= y < self.h):
            return
        rect = pygame.Rect(x * TILE, y * TILE, TILE, TILE)
        self.surface.fill((0, 0, 0, 0), rect)     # vazio fica transparente e o fundo aparece
        if not self.solid(x, y):
            return
        value = self.cells[y][x]
        tiles = self.bedrock_tileset if value == BEDROCK else self.tilesets[stratum_for_row(y)]
        cell = self.surface.subsurface(rect)
        if value == BEDROCK:
            cell.blit(self.bedrock_art, (0, 0))
        else:
            cell.blit(self.texture, (0, 0), rect)
        for dx, dy in CORNERS:
            case = self.corner_case(x, y, dx, dy)
            qx, qy = (dx > 0), (dy > 0)            # 0 ou 1, qual metade do tile
            mask, edge = tiles[(case, dx, dy)]
            at = (qx * QUAD, qy * QUAD)
            cell.blit(mask, at, special_flags=pygame.BLEND_RGBA_MULT)
            cell.blit(edge, at)
        if value in self.ore_overlays:
            cell.blit(self.ore_overlays[value][(x * 3 + y) % 2], (0, 0))

    def render_all(self):
        self.surface.fill((0, 0, 0, 0))
        for y in range(self.h):
            for x in range(self.w):
                self.render_cell(x, y)

    def draw(self, screen, camera):
        # só o pedaço do mapa que a câmera enxerga
        screen.blit(self.surface, (0, 0), pygame.Rect(camera, screen.get_size()))

    def visible_cells(self, screen, camera):
        sw, sh = screen.get_size()
        x0, y0 = int(camera[0] // TILE), int(camera[1] // TILE)
        for y in range(max(0, y0), min(self.h, y0 + sh // TILE + 2)):
            for x in range(max(0, x0), min(self.w, x0 + sw // TILE + 2)):
                yield x, y

    def draw_debug(self, screen, camera, font, covered_rects=()):
        # F1: grade dos quadrantes e a letra do caso que cada um escolheu.
        # covered_rects são os painéis da HUD, onde apago a grade
        grid = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
        for x, y in self.visible_cells(screen, camera):
            sx, sy = x * TILE - camera[0], y * TILE - camera[1]
            pygame.draw.rect(grid, (255, 255, 255, 40), (sx, sy, TILE, TILE), 1)
            if not self.solid(x, y):
                continue
            pygame.draw.line(grid, (255, 255, 255, 48), (sx + QUAD, sy), (sx + QUAD, sy + TILE - 1))
            pygame.draw.line(grid, (255, 255, 255, 48), (sx, sy + QUAD), (sx + TILE - 1, sy + QUAD))
            for dx, dy in CORNERS:
                case = self.corner_case(x, y, dx, dy)
                cx = sx + (dx > 0) * QUAD + QUAD // 2
                cy = sy + (dy > 0) * QUAD + QUAD // 2
                pygame.draw.rect(grid, (0, 0, 0, 150), (cx - 6, cy - 6, 12, 12))
                label = font.render(case, True, CASE_COLORS[case])
                grid.blit(label, label.get_rect(center=(cx, cy)))
        for rect in covered_rects:
            grid.fill((0, 0, 0, 0), rect)
        screen.blit(grid, (0, 0))
