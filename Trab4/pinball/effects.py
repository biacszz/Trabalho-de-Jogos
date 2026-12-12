import pygame
from util import EventHandler, additive, blit_additive

# efeitos só visuais: ficam na lista effects do main.py e se removem pelo
# evento DestroyEffect quando acabam

class ScorePopup:
    # o "+500" que sobe e some onde a bola pontuou
    def __init__(self, pos, text, color, font, life=40):
        self.pos = pygame.Vector2(pos)
        self.image = font.render(text, True, color)
        self.life = life      # em frames (40 ≈ 0.7s)
        self.elapsed = 0

    def update(self, dt):
        self.elapsed += dt
        self.pos.y -= 0.6 * dt
        if self.elapsed >= self.life:
            EventHandler().notify("DestroyEffect", self)

    def draw(self, screen):
        t = min(1, self.elapsed / self.life)
        img = self.image.copy()
        img.set_alpha(int(255 * (1 - t)))
        screen.blit(img, img.get_rect(center=self.pos))

class FlashRing:
    # anel que expande e some quando a bola bate num bumper
    def __init__(self, pos, radius, color, life=18):
        self.pos = pygame.Vector2(pos)
        self.radius = radius
        self.color = color
        self.life = life
        self.elapsed = 0

    def update(self, dt):
        self.elapsed += dt
        if self.elapsed >= self.life:
            EventHandler().notify("DestroyEffect", self)

    def draw(self, screen):
        # arredondo tamanho e força pro cache não guardar uma versão por frame
        t = min(1, self.elapsed / self.life)
        size = int(self.radius * (2.6 + 2.4 * t)) // 4 * 4
        strength = round(0.9 * (1 - t), 1)
        if strength > 0:
            blit_additive(screen, additive("ring.png", size, self.color, strength), self.pos)

class StarBurst:
    # o brilho de 4 pontas que estoura em cima da estrela coletada
    def __init__(self, pos, color, life=26):
        self.pos = pygame.Vector2(pos)
        self.color = color
        self.life = life
        self.elapsed = 0

    def update(self, dt):
        self.elapsed += dt
        if self.elapsed >= self.life:
            EventHandler().notify("DestroyEffect", self)

    def draw(self, screen):
        t = min(1, self.elapsed / self.life)
        size = int(40 + 90 * t) // 4 * 4
        strength = round(1.2 * (1 - t), 1)
        if strength > 0:
            blit_additive(screen, additive("sparkle.png", size, self.color, strength), self.pos)
