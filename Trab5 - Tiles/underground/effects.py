# efeitos só visuais. vivem na lista effects do main.py e, quando acabam,
# pedem pra sair com o evento DestroyEffect. a posição é em coordenadas do
# mundo e o draw recebe a câmera pra passar pra tela

import random
import pygame
from util import EventHandler

class DirtBurst:
    # pedrinhas quadradas espirrando do bloco cavado
    def __init__(self, pos, colors, count=10, life=34):
        self.parts = []
        for _ in range(count):
            vel = pygame.Vector2(random.uniform(-2.2, 2.2), random.uniform(-3.5, -0.5))
            self.parts.append([pygame.Vector2(pos), vel, random.choice(colors), random.choice((2, 4))])
        self.life = life   # em frames, 34 dá uns 0.6s
        self.elapsed = 0

    def update(self, dt):
        self.elapsed += dt
        for p in self.parts:
            p[1].y += 0.25 * dt          # gravidade
            p[0] += p[1] * dt
        if self.elapsed >= self.life:
            EventHandler().notify("DestroyEffect", self)

    def draw(self, screen, camera):
        for pos, _, color, size in self.parts:
            pygame.draw.rect(screen, color, (pos.x - camera[0], pos.y - camera[1], size, size))

class Sparkle:
    # cruz de luz rápida onde o minério foi coletado
    def __init__(self, pos, color=(200, 255, 248), life=26):
        self.pos = pygame.Vector2(pos)
        self.color = color
        self.life = life
        self.elapsed = 0

    def update(self, dt):
        self.elapsed += dt
        if self.elapsed >= self.life:
            EventHandler().notify("DestroyEffect", self)

    def draw(self, screen, camera):
        t = self.elapsed / self.life
        size = int(4 + 18 * t)
        x, y = int(self.pos.x - camera[0]), int(self.pos.y - camera[1])
        if t < 0.8:   # some antes do fim, pra não terminar grande
            pygame.draw.rect(screen, self.color, (x - size, y - 1, size * 2, 2))
            pygame.draw.rect(screen, self.color, (x - 1, y - size, 2, size * 2))
            pygame.draw.rect(screen, (255, 255, 255), (x - 2, y - 2, 4, 4))
