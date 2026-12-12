# fundo da caverna em duas camadas com paralaxe e o céu da superfície. o
# fundo só aparece pelos túneis, porque o mapa é desenhado por cima. as
# camadas são geradas uma vez só, em Surfaces maiores que a tela, e a cada
# frame eu só copio o pedaço visível

import math
import random
import pygame
from art import NIGHT, WHITE, mix, tone, glow
from autotile import TILE, STRATA, stratum_for_row

FAR, MID = 0.45, 0.7          # quanto cada camada anda em relação à câmera
HEAT = (0, 0.2, 0.4, 0.6)   # degraus da luz, pra ela sair em faixas lisas

def light_at(world_y):
    # cor da luz numa profundidade. faço a média das linhas vizinhas pra a
    # troca de uma camada pra outra não ser seca
    row = int(world_y // TILE)
    colors = [STRATA[stratum_for_row(row + d)][1]["light"] for d in range(-3, 4)]
    return tuple(sum(c[i] for c in colors) // len(colors) for i in range(3))

class Background:
    def __init__(self, world_size, screen_size, seed):
        self.screen = screen_size
        rng = random.Random(seed)
        self.far = self.build_far(world_size, rng)
        self.mid = self.build_mid(world_size, rng)

    def layer_size(self, world, k):
        sw, sh = self.screen
        return int((world[0] - sw) * k) + sw, int((world[1] - sh) * k) + sh

    def world_y(self, y, k):
        # a linha y da camada passa no meio da tela quando a câmera está em
        # (y - meio) / k, então é essa a profundidade que ela representa
        half = self.screen[1] / 2
        return (y - half) / k + half

    def build_far(self, world, rng):
        # malha de triângulos que vai do azul da noite até a cor da luz da
        # camada, mais clara perto de alguns focos de luz
        w, h = self.layer_size(world, FAR)
        surf = pygame.Surface((w, h))
        surf.fill(NIGHT)
        foci = [(rng.uniform(0, w), rng.uniform(0, h), rng.uniform(130, 230), rng.uniform(0.55, 1))
                for _ in range(max(3, w * h // 160000))]
        step = 56
        grid = [[((i - 1) * step + rng.uniform(-18, 18), (j - 1) * step + rng.uniform(-18, 18))
                 for i in range(w // step + 4)] for j in range(h // step + 4)]
        for j in range(len(grid) - 1):
            for i in range(len(grid[0]) - 1):
                a, b, c, d = grid[j][i], grid[j][i + 1], grid[j + 1][i], grid[j + 1][i + 1]
                for tri in ((a, b, d), (a, d, c)) if (i + j) % 2 else ((a, b, c), (b, d, c)):
                    cx, cy = sum(p[0] for p in tri) / 3, sum(p[1] for p in tri) / 3
                    heat = max(s * (1 - math.hypot(cx - fx, cy - fy) / r) for fx, fy, r, s in foci)
                    level = max(l for l in HEAT if l <= max(0, heat))
                    color = mix(NIGHT, light_at(self.world_y(cy, FAR)), level * 0.85)
                    pygame.draw.polygon(surf, tone(color, rng.choice((-3, 0, 3))), tri)
        # os focos mais fortes ganham um sol em círculos e uns pontinhos
        for fx, fy, r, s in foci:
            if s < 0.8:
                continue
            light = mix(light_at(self.world_y(fy, FAR)), WHITE, 0.4)
            halo = glow(40, light)
            surf.blit(halo, halo.get_rect(center=(fx, fy)), special_flags=pygame.BLEND_RGB_ADD)
            pygame.draw.circle(surf, mix(light, WHITE, 0.5), (fx, fy), 5)
            for _ in range(6):
                dot = (fx + rng.uniform(-60, 60), fy + rng.uniform(-50, 50))
                pygame.draw.circle(surf, mix(light, WHITE, 0.3), dot, rng.choice((1, 1.5, 2)))
        return surf

    def build_mid(self, world, rng):
        # rochas soltas mais perto, em azul escuro, com as faces viradas pra
        # cima puxando um pouco pra cor da luz
        w, h = self.layer_size(world, MID)
        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        base = (19, 27, 52)
        for _ in range(w * h // 140000):
            cx, cy = rng.uniform(0, w), rng.uniform(0, h)
            rx, ry = rng.uniform(60, 140), rng.uniform(40, 100)
            n = rng.randint(7, 9)
            ring = [(cx + math.cos(a) * rx * rng.uniform(0.75, 1.1), cy + math.sin(a) * ry * rng.uniform(0.75, 1.1))
                    for a in (i * 2 * math.pi / n for i in range(n))]
            lit = mix(base, light_at(self.world_y(cy, MID)), 0.22)
            peak = (cx - rx * 0.15, cy - ry * 0.2)
            for p, q in zip(ring, ring[1:] + ring[:1]):
                mx, my = (p[0] + q[0]) / 2 - cx, (p[1] + q[1]) / 2 - cy
                facing = max(0, -(mx / rx + my / ry) / math.sqrt(2))
                pygame.draw.polygon(surf, mix(base, lit, round(facing * 2) / 2), (peak, p, q))
        return surf

    def draw(self, screen, camera):
        for layer, k in ((self.far, FAR), (self.mid, MID)):
            screen.blit(layer, (0, 0), pygame.Rect(camera[0] * k, camera[1] * k, *self.screen))

def build_sky(width, height):
    # entardecer em faixas lisas, um sol baixo e morros facetados no horizonte
    bands = ((24, 34, 72), (34, 46, 92), (58, 60, 116), (104, 74, 126),
             (170, 92, 116), (228, 124, 98), (248, 168, 102))
    sky = pygame.Surface((width, height))
    band_h = height / len(bands)
    for i, color in enumerate(bands):
        sky.fill(color, (0, round(i * band_h), width, round(band_h) + 1))
    sun = (width * 0.72, height - 44)
    halo = glow(70, (255, 190, 120))
    sky.blit(halo, halo.get_rect(center=sun), special_flags=pygame.BLEND_RGB_ADD)
    pygame.draw.circle(sky, (255, 222, 150), sun, 18)
    rng = random.Random(3)
    for color, top, rough in (((52, 52, 98), height - 70, 26), ((36, 44, 86), height - 46, 18)):
        x, points = 0, [(0, height)]
        while x < width + 60:
            points.append((x, top + rng.uniform(-rough, rough)))
            x += rng.uniform(50, 110)
        points.append((width, height))
        pygame.draw.polygon(sky, color, points)
    return sky
