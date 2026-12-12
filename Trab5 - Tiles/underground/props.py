# decoração do cenário: estalactites, estalagmites, cristais, cogumelos,
# lanternas e as construções da superfície, tudo desenhado em código. não têm
# colisão. as células livres e os apoios são consultados na hora de desenhar.

import random
import pygame
from art import smooth, poly, glow, mix, tone, star_points, WHITE
from autotile import TILE, STRATA, stratum_for_row

CRYSTALS = (((157, 64, 118), (218, 125, 174)), ((56, 95, 169), (107, 152, 217)), ((52, 141, 156), (107, 196, 201)))

def spike(w, h, base, lit, down):
    # estalactite (down) ou estalagmite: um triângulo com o lado esquerdo
    # iluminado e uma ponta menor do lado
    def draw(s, k):
        def flip(points):
            return [(x, y if down else h - y) for x, y in points]
        poly(s, k, base, flip([(w * 0.55, 0), (w, 0), (w * 0.8, h * 0.45)]))
        poly(s, k, base, flip([(0, 0), (w * 0.7, 0), (w * 0.35, h)]))
        poly(s, k, lit, flip([(0, 0), (w * 0.35, 0), (w * 0.35, h)]))
    return [smooth((w, h), draw, base)]

def crystal_cluster(body, light):
    # 3 prismas e uma estrelinha que pisca
    w, h = 26, 28
    prisms = (((2, 28), (1, 18), (5, 13), (9, 18), (9, 28)), ((16, 28), (16, 16), (20, 11), (25, 16), (24, 28)),
              ((8, 28), (8, 10), (13, 2), (18, 10), (18, 28)))
    def draw(s, k, star):
        for shape in prisms:
            poly(s, k, body, shape)
            poly(s, k, light, [p for p in shape if p[0] <= shape[2][0]] + [(shape[2][0], 28)])
        if star:
            poly(s, k, WHITE, star_points(*star, 3))
    stars = ((13, 6), None, (21, 14), None)
    return [smooth((w, h), lambda s, k, st=st: draw(s, k, st), body) for st in stars]

def mushrooms():
    # cogumelos verdes que brilham, na terra
    stem, cap, spot = (214, 230, 200), (92, 200, 118), (180, 246, 170)
    def draw(s, k):
        for x, h, r in ((6, 10, 5), (15, 14, 6), (23, 8, 4)):
            pygame.draw.rect(s, stem, ((x - 1.5) * k, (22 - h) * k, 3 * k, h * k))
            pygame.draw.circle(s, cap, (x * k, (22 - h) * k), r * k, draw_top_left=True, draw_top_right=True)
            pygame.draw.circle(s, spot, ((x - r * 0.4) * k, (22 - h - r * 0.45) * k), 1.2 * k)
    return [smooth((28, 22), draw, cap)]

def pebbles(base, lit):
    def draw(s, k):
        for shape, top in ((((1, 12), (3, 7), (8, 6), (11, 9), (10, 12)), ((3, 7), (8, 6), (6, 9))),
                           (((9, 12), (11, 8), (16, 8), (18, 12)), ((11, 8), (16, 8), (13, 10)))):
            poly(s, k, base, shape)
            poly(s, k, lit, top)
    return [smooth((20, 12), draw, base)]

def lantern(hanging):
    # caixinha escura com a chama no meio. dois quadros: a chama cresce e
    # diminui. a de parede tem um braço, a pendurada um fio
    def draw(s, k, flame):
        if hanging:
            pygame.draw.line(s, (30, 34, 52), (9 * k, 0), (9 * k, 8 * k), k)
            top = 8
        else:
            pygame.draw.line(s, (30, 34, 52), (0, 6 * k), (9 * k, 6 * k), 2 * k)
            top = 4
        pygame.draw.rect(s, (36, 40, 62), (4 * k, top * k, 10 * k, 13 * k), border_radius=2 * k)
        pygame.draw.rect(s, (255, 196, 96), (6 * k, (top + 2) * k, 6 * k, 9 * k), border_radius=k)
        pygame.draw.circle(s, (255, 244, 200), (9 * k, (top + 7) * k), flame * k)
    return [smooth((18, 26 if hanging else 22), lambda s, k, f=f: draw(s, k, f), (36, 40, 62)) for f in (2.2, 1.6)]

def headframe():
    # a torre do poço: duas pernas de madeira, travessas e a roda lá em cima
    wood, dark, wheel = (126, 78, 62), (88, 54, 48), (190, 198, 220)
    def draw(s, k):
        poly(s, k, dark, [(4, 92), (10, 92), (34, 16), (30, 14)])
        poly(s, k, wood, [(66, 92), (60, 92), (36, 16), (40, 14)])
        for y, half in ((76, 24), (56, 17), (36, 10)):
            pygame.draw.line(s, wood, ((35 - half) * k, y * k), ((35 + half) * k, y * k), 3 * k)
        pygame.draw.line(s, dark, (14 * k, 76 * k), (52 * k, 36 * k), 2 * k)
        pygame.draw.line(s, dark, (56 * k, 76 * k), (18 * k, 36 * k), 2 * k)
        pygame.draw.circle(s, wheel, (35 * k, 14 * k), 11 * k, 3 * k)
        for a in range(0, 180, 45):
            v = pygame.Vector2(10, 0).rotate(a)
            pygame.draw.line(s, wheel, ((35 - v.x) * k, (14 - v.y) * k), ((35 + v.x) * k, (14 + v.y) * k), k)
        pygame.draw.line(s, (60, 64, 84), (35 * k, 14 * k), (35 * k, 92 * k), k)
    return [smooth((70, 92), draw, wood)]

def cabin(wall, roof):
    def draw(s, k):
        poly(s, k, wall, [(6, 30), (74, 30), (74, 62), (6, 62)])
        poly(s, k, tone(wall, -14), [(54, 30), (74, 30), (74, 62), (54, 62)])
        poly(s, k, roof, [(0, 32), (40, 8), (80, 32)])
        poly(s, k, tone(roof, -22), [(40, 8), (80, 32), (60, 32)])
        pygame.draw.rect(s, (255, 206, 110), (16 * k, 38 * k, 12 * k, 10 * k), border_radius=k)
        pygame.draw.rect(s, (54, 40, 48), (36 * k, 42 * k, 11 * k, 20 * k), border_radius=k)
    return [smooth((80, 62), draw, wall)]

class Prop:
    def __init__(self, frames, pos, cells, anchors, offset, fps=0, glow=None):
        self.frames = frames
        self.pos = pos               # canto de cima à esquerda, em px do mundo
        self.cells = set(cells)      # células vazias que a decoração ocupa
        self.anchors = set(anchors)  # células sólidas onde ela se apoia
        self.fps = fps
        self.offset = offset    # pra não piscarem todas juntas
        self.glow = glow

    def image(self, t):
        if not self.fps:
            return self.frames[0]
        return self.frames[int((t + self.offset) * self.fps) % len(self.frames)]

    def rect(self):
        w, h = self.frames[0].get_size()
        return pygame.Rect(self.pos, (w, h))

class Props:
    def __init__(self, tilemap, sky_rows, shaft_x, seed):
        self.tilemap = tilemap
        self.rng = random.Random(seed)
        self.items = []
        self.used = set()
        self.load()
        self.build_surface(sky_rows, shaft_x)
        self.scatter(sky_rows, shaft_x)

    def load(self):
        self.halos = {"warm": glow(30, (255, 190, 110)), "green": glow(22, (120, 230, 140))}
        self.halos.update({f"crystal{i}": glow(24, light) for i, (_, light) in enumerate(CRYSTALS)})
        lanterns = {"lantern": (lantern(False), 3, "warm"), "hanging": (lantern(True), 3, "warm")}
        # por bioma: o que pendura no teto, o que fica no chão (pequeno e
        # alto, que precisa de 2 células) e o que vai na parede
        self.catalog = {}
        for biome, (_, info) in (("earthy", STRATA[1]), ("stone", STRATA[2]), ("crystal", STRATA[3])):
            base = tone(info["base"], 10)
            lit = mix(tone(info["base"], 40), info["light"], 0.25)
            self.catalog[biome] = dict(lanterns, **{
                "ceiling": [spike(12, 16, base, lit, True), spike(14, 20, base, lit, True)],
                "ceiling_tall": [spike(16, 40, base, lit, True)],
                "floor": [spike(12, 14, base, lit, False), pebbles(base, lit)],
                "floor_tall": [spike(16, 38, base, lit, False)],
            })
        self.catalog["earthy"]["glowing"] = [(mushrooms(), "green")]
        self.catalog["stone"]["glowing"] = [(crystal_cluster(*CRYSTALS[1]), "crystal1")]
        self.catalog["crystal"]["glowing"] = [(crystal_cluster(*c), f"crystal{i}") for i, c in enumerate(CRYSTALS)]
        self.headframe = headframe()
        self.cabins = (cabin((84, 96, 140), (196, 84, 80)), cabin((96, 84, 128), (66, 84, 140)))

    def add(self, frames, pos, cells, anchors, **kw):
        self.items.append(Prop(frames, pos, cells, anchors, self.rng.random() * 10, **kw))
        self.used.update(cells)

    def build_surface(self, sky_rows, shaft_x):
        ground = sky_rows * TILE
        w, h = self.headframe[0].get_size()
        self.add(self.headframe, (shaft_x * TILE + TILE // 2 - w // 2, ground - h + 2), [], [(shaft_x - 1, sky_rows), (shaft_x + 1, sky_rows)])
        for frames, tile_x in zip(self.cabins, (shaft_x + 4, shaft_x + 9)):
            w, h = frames[0].get_size()
            self.add(frames, (tile_x * TILE, ground - h + 2), [], [(tile_x, sky_rows), (tile_x + 2, sky_rows)])

    def scatter(self, sky_rows, shaft_x):
        tm, rng = self.tilemap, self.rng
        for y in range(sky_rows + 1, tm.h - 1):
            for x in range(1, tm.w - 1):
                if tm.solid(x, y) or (x, y) in self.used or abs(x - shaft_x) <= 1:
                    continue
                biome = STRATA[stratum_for_row(y)][1]["props"]
                kit = self.catalog[biome]
                ceiling, floor = tm.solid(x, y - 1), tm.solid(x, y + 1)
                cx, top, bottom = x * TILE + TILE // 2, y * TILE, (y + 1) * TILE
                roll = rng.random()
                if ceiling and not floor:
                    if roll < 0.03:
                        frames, fps, glow_key = kit["hanging"]
                        self.place(frames, cx, top - 2, "top", [(x, y)], [(x, y - 1)], fps=fps, glow=glow_key)
                    elif roll < 0.09 and not tm.solid(x, y + 2):
                        self.place(rng.choice(kit["ceiling_tall"]), cx, top - 2, "top", [(x, y), (x, y + 1)], [(x, y - 1)])
                    elif roll < 0.22:
                        self.place(rng.choice(kit["ceiling"]), cx, top - 2, "top", [(x, y)], [(x, y - 1)])
                elif floor and not ceiling:
                    chance = 0.12 if biome == "crystal" else 0.05
                    if roll < chance:
                        frames, glow_key = rng.choice(kit["glowing"])
                        self.place(frames, cx, bottom + 2, "bottom", [(x, y)], [(x, y + 1)], fps=3, glow=glow_key)
                    elif roll < chance + 0.05 and not tm.solid(x, y - 2):
                        self.place(rng.choice(kit["floor_tall"]), cx, bottom + 2, "bottom", [(x, y), (x, y - 1)], [(x, y + 1)])
                    elif roll < chance + 0.16:
                        self.place(rng.choice(kit["floor"]), cx, bottom + 2, "bottom", [(x, y)], [(x, y + 1)])
                elif roll < 0.03 and (tm.solid(x - 1, y) or tm.solid(x + 1, y)):
                    frames, fps, glow_key = kit["lantern"]
                    side = -1 if tm.solid(x - 1, y) else 1
                    if side > 0:
                        frames = [pygame.transform.flip(f, True, False) for f in frames]
                    self.place(frames, cx + side * 4, top + TILE // 2, "center", [(x, y)], [(x + side, y)], fps=fps, glow=glow_key)

    def place(self, frames, cx, y, anchor, cells, anchors, **kw):
        # os 2 px de sobra enterram a ponta da decoração na borda da rocha, pra
        # ela parecer presa e não flutuando
        w, h = frames[0].get_size()
        top = y if anchor == "top" else y - h if anchor == "bottom" else y - h // 2
        self.add(frames, (cx - w // 2, top), cells, anchors, **kw)

    def visible(self, prop):
        # se cavarem o apoio ou encherem o espaço dela, a decoração some
        return (all(self.tilemap.solid(*cell) for cell in prop.anchors)
                and not any(self.tilemap.solid(*cell) for cell in prop.cells))

    def draw(self, screen, camera, t):
        view = pygame.Rect(camera, screen.get_size())
        for p in self.items:
            r = p.rect()
            if r.colliderect(view) and self.visible(p):
                screen.blit(p.image(t), (r.x - camera[0], r.y - camera[1]))

    def draw_glow(self, screen, camera):
        view = pygame.Rect(camera, screen.get_size()).inflate(160, 160)
        for p in self.items:
            if p.glow and p.rect().colliderect(view) and self.visible(p):
                halo = self.halos[p.glow]
                center = p.rect().center
                screen.blit(halo, halo.get_rect(center=(center[0] - camera[0], center[1] - camera[1])),
                            special_flags=pygame.BLEND_RGB_ADD)
