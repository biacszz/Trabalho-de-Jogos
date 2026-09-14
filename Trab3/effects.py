import pygame
from util import EventHandler

class BurstEffect:
    """Anel de onda de choque que expande e some — só o feedback visual do
    burst do jogador (a lógica de atordoar inimigo de verdade fica em
    player_burst, no main.py; isso aqui é puramente cosmético).

    Segue a mesma "interface" dos outros objetos do jogo (update/draw), por
    isso dá pra jogar ele direto na lista `objects` do main.py e ele se
    comporta como qualquer outro: atualiza, desenha, e se autodestrói via
    evento quando termina a animação.
    """
    def __init__(self, pos, max_radius, life=24):
        self.pos = pygame.Vector2(pos)
        self.max_radius = max_radius
        self.life = life     # duração da animação, em frames (24/60 = 0.4s — igual ao tempo de atordoamento)
        self.elapsed = 0

    def update(self, dt):
        self.elapsed += dt
        if self.elapsed >= self.life:
            EventHandler().notify("DestroyObj", self)

    def draw(self, screen):
        # t vai de 0 (acabou de nascer) a 1 (fim da vida) — usado tanto pra
        # calcular o raio atual (cresce) quanto o alpha (diminui/some).
        t = min(1, self.elapsed / self.life)
        radius = int(self.max_radius * t)
        if radius <= 0:
            return
        alpha = int(200 * (1 - t))   # começa quase opaco e vai sumindo conforme expande
        size = radius * 2 + 8
        ring = pygame.Surface((size, size), pygame.SRCALPHA)
        # width=4 desenha só o CONTORNO do círculo (um anel), não preenchido
        # — se não passasse width, pygame.draw.circle preenche o círculo todo.
        pygame.draw.circle(ring, (140, 200, 255, alpha), (size // 2, size // 2), radius, width=4)
        screen.blit(ring, ring.get_rect(center=self.pos))
