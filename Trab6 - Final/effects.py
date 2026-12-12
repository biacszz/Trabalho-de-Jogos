# efeitos só visuais, no mesmo esquema do Trab3/Trab5: update/draw, ficam na
# lista effects do main.py e se removem pelo evento DestroyEffect. posição em
# pixels da tela, tempo em segundos

import math
import random
import pygame
from util import EventHandler
from renderer import PAPER

rng = random.Random()

class Effect:
    def __init__(self, pos, life):
        self.pos = pygame.Vector2(pos)
        self.life = life
        self.elapsed = 0.0

    def update(self, dt):
        self.elapsed += dt
        if self.elapsed >= self.life:
            EventHandler().notify("DestroyEffect", self)

class FloatText(Effect):
    # texto que sobe e some, como o nome do achado na coleta
    def __init__(self, pos, msg, font, color, life=0.9):
        super().__init__(pos, life)
        self.img = font.render(msg, True, color)
        self.outline = font.render(msg, True, PAPER)

    def draw(self, screen):
        t = self.elapsed / self.life
        x, y = self.pos.x, self.pos.y - 22 * (1 - (1 - t) ** 2)
        alpha = 255 if t < 0.6 else round(255 * (1 - t) / 0.4)
        for img, offsets in ((self.outline, ((-1, 0), (1, 0), (0, -1), (0, 1))), (self.img, ((0, 0),))):
            img.set_alpha(alpha)
            for dx, dy in offsets:
                screen.blit(img, img.get_rect(center=(x + dx, y + dy)))

class Dust(Effect):
    # poeirinha no pé a cada passo
    def __init__(self, pos, color, life=0.35):
        super().__init__(pos, life)
        self.color = color
        self.bits = [(rng.uniform(-1, 1), rng.uniform(-0.6, -0.1)) for _ in range(4)]

    def draw(self, screen):
        t = self.elapsed / self.life
        size = round(4 * (1 - t))
        if size <= 0:
            return
        for vx, vy in self.bits:
            pygame.draw.rect(screen, self.color, (self.pos.x + vx * 14 * t, self.pos.y + vy * 10 * t, size, size))

class Sparkle(Effect):
    # estrelinhas girando em volta de um achado
    def __init__(self, pos, color, life=0.7):
        super().__init__(pos, life)
        self.color = color

    def draw(self, screen):
        t = self.elapsed / self.life
        for i in range(5):
            a = t * 5 + i * math.tau / 5
            r = 10 + 16 * t
            s = round(4 * (1 - t))
            if s <= 0:
                continue
            x, y = self.pos.x + math.cos(a) * r, self.pos.y + math.sin(a) * r * 0.8
            pygame.draw.rect(screen, self.color, (x - s // 2, y - s * 3 // 2, s, s * 3))
            pygame.draw.rect(screen, self.color, (x - s * 3 // 2, y - s // 2, s * 3, s))
