# paleta e formas lisas usadas pelo mapa, pelo fundo, pela HUD e pelos
# efeitos. tudo é desenhado em código: desenho SS vezes maior e reduzo com
# smoothscale, que é o jeito simples de ter borda lisa no pygame

import pygame

SS = 4                       # quantas vezes maior eu desenho antes de reduzir
NIGHT = (12, 17, 34)         # o azul mais escuro do fundo da caverna
WHITE = (236, 240, 250)

def mix(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))

def tone(color, amount):
    return tuple(max(0, min(255, c + amount)) for c in color)

def smooth(size, draw, clear=(0, 0, 0)):
    # draw(surface, k) desenha com as coordenadas multiplicadas por k. clear
    # é a cor do fundo transparente: o smoothscale mistura ela na borda, então
    # passo a cor que encosta na borda pra não sair uma franja escura
    w, h = size
    big = pygame.Surface((w * SS, h * SS), pygame.SRCALPHA)
    big.fill((*clear, 0))
    draw(big, SS)
    return pygame.transform.smoothscale(big, (w, h))

def poly(surface, k, color, points, ox=0, oy=0):
    pygame.draw.polygon(surface, color, [((x + ox) * k, (y + oy) * k) for x, y in points])

def star_points(cx, cy, r, waist=0.22):
    # estrelinha de 4 pontas
    w = r * waist
    return [(cx, cy - r), (cx + w, cy - w), (cx + r, cy), (cx + w, cy + w),
            (cx, cy + r), (cx - w, cy + w), (cx - r, cy), (cx - w, cy - w)]

def glow(radius, color, strength=1.0):
    # luz em círculos lisos um dentro do outro, cada um mais forte. é somada
    # na tela (BLEND_RGB_ADD), então o fundo é preto e não tem alpha
    size = radius * 2
    big = pygame.Surface((size * SS, size * SS))
    for r, s in ((1.0, 0.07), (0.72, 0.12), (0.46, 0.18), (0.24, 0.26)):
        c = [min(255, int(v * s * strength)) for v in color]
        pygame.draw.circle(big, c, (radius * SS, radius * SS), r * radius * SS)
    return pygame.transform.smoothscale(big, (size, size))

# ---------------------------------------------------------
# minérios
# ---------------------------------------------------------

# corpo, face clara e face escura de cada um
GEM_COLORS = {
    "coal": ((57, 61, 82), (131, 139, 169), (23, 26, 41)),
    "copper": ((196, 116, 84), (240, 174, 136), (138, 72, 58)),
    "iron": ((129, 144, 163), (213, 224, 234), (77, 90, 113)),
    "gold": ((246, 192, 58), (255, 236, 150), (206, 138, 34)),
    "ruby": ((195, 64, 119), (254, 155, 194), (107, 36, 93)),
    "diamond": ((131, 128, 225), (200, 195, 255), (86, 80, 170)),
}

# pedras numa caixa de 16x16: (contorno, face de cima iluminada, face de baixo)
LUMPS = (
    ([(1, 11), (3, 6), (7, 5), (9, 8), (8, 13), (3, 14)], [(3, 6), (7, 5), (9, 8), (5, 9)], [(3, 14), (8, 13), (6, 11)]),
    ([(8, 11), (10, 8), (14, 8), (15, 12), (12, 15), (9, 14)], [(10, 8), (14, 8), (12, 11)], [(12, 15), (15, 12), (12, 12)]),
    ([(6, 4), (8, 1), (11, 2), (12, 5), (9, 6)], [(8, 1), (11, 2), (9, 4)], []),
)

# prismas do diamante: (corpo, face clara do lado esquerdo)
PRISMS = (
    ([(1, 15), (0, 10), (3, 7), (5, 10), (5, 15)], [(1, 15), (0, 10), (3, 7), (3, 15)]),
    ([(11, 15), (11, 9), (13, 6), (16, 9), (15, 15)], [(11, 15), (11, 9), (13, 6), (13, 15)]),
    ([(5, 15), (5, 6), (8, 1), (11, 6), (11, 15)], [(5, 15), (5, 6), (8, 1), (8, 15)]),
)

ORE_FACETS = {
    "coal": (
        ([(0, 11), (4, 7), (7, 8), (8, 13), (4, 15), (1, 14)], [(0, 11), (4, 7), (7, 8), (4, 11)], [(4, 15), (8, 13), (7, 8)]),
        ([(7, 5), (11, 2), (15, 4), (15, 9), (11, 12), (8, 10)], [(7, 5), (11, 2), (15, 4), (11, 7)], [(11, 12), (15, 9), (15, 4)]),
    ),
    "iron": (
        ([(1, 10), (4, 4), (10, 2), (15, 6), (15, 12), (10, 15), (4, 15)], [(1, 10), (4, 4), (10, 2), (9, 8)], [(10, 15), (15, 12), (15, 6), (10, 11)]),
    ),
    "ruby": (
        ([(0, 8), (4, 2), (11, 1), (16, 6), (15, 12), (9, 15), (3, 13)], [(0, 8), (4, 2), (11, 1), (10, 5), (4, 8)], [(9, 15), (15, 12), (16, 6), (12, 9)]),
    ),
    "diamond": tuple((shape, face, ()) for shape, face in PRISMS),
}

def draw_gem(s, k, kind, x, y, size):
    # desenha o minério numa caixa size x size começando em (x, y)
    body, light, dark = GEM_COLORS[kind]
    u = size / 16
    def p(points):
        return [(x + px * u, y + py * u) for px, py in points]
    for shape, top, bottom in ORE_FACETS.get(kind, LUMPS):
        poly(s, k, body, p(shape))
        poly(s, k, light, p(top))
        if bottom:
            poly(s, k, dark, p(bottom))
    if kind == "diamond":
        poly(s, k, WHITE, star_points(x + 9.5 * u, y + 3 * u, 2.2 * u))

def gem(kind, size, shadow=False):
    # o minério sozinho; com shadow ganha uma sombra lisa embaixo, pra
    # parecer encravado na rocha
    pad = 3 if shadow else 0
    def draw(s, k):
        if shadow:
            for shape, *_ in ORE_FACETS.get(kind, LUMPS):
                poly(s, k, (6, 8, 18, 150), [(pad / 2 + px * size / 16, pad + py * size / 16) for px, py in shape])
        draw_gem(s, k, kind, pad / 2, 0, size)
    return smooth((size + pad, size + pad), draw, GEM_COLORS[kind][0])
