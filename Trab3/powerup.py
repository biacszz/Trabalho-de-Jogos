
import random, math
import pygame
from util import EventHandler, load_image

class Powerup:
    # cada tipo: (imagem do ícone, cor do brilho ao redor, texto mostrado quando pega)
    ICONS = {
        "rapid": ("Effects/speed.png", (80, 210, 255), "RAPID"),
        "spread": ("Effects/star3.png", (255, 90, 110), "SPREAD"),
        "heal": ("Effects/shield2.png", (100, 255, 160), "REPAIR"),
    }
    def __init__(self, pos, kind=None):
        self.pos = pygame.Vector2(pos)
        # Se não disser qual tipo, sorteia um entre os disponíveis — é assim
        # que os drops aleatórios de inimigo comum funcionam (main.py só
        # chama Powerup(pos), sem "kind"). Quando precisa de um tipo
        # específico (o "heal" garantido do boss), quem cria passa o kind.
        self.kind = kind or random.choice(list(self.ICONS))
        path, self.glow, self.label = self.ICONS[self.kind]
        self.icon = load_image(path, (32,32))
        self.radius = 17
        self.time = 0
    def update(self, dt):
        self.time += dt
        if self.time > 600:
            # Powerup que ninguém pegou em 600 frames (10s) some sozinho,
            # pra não acumular lixo na tela pra sempre.
            EventHandler().notify("DestroyObj", self)
    def draw(self, screen):
        # Efeito de brilho pulsando: o raio do círculo de fundo varia com
        # seno do tempo, dando uma respiração suave em vez de ficar estático.
        r = self.radius + int(3 + 2*math.sin(self.time/8))
        glow = pygame.Surface((r*2+10,r*2+10), pygame.SRCALPHA)
        pygame.draw.circle(glow, (*self.glow, 45), (r+5,r+5), r)   # alpha baixo (45) = brilho bem suave, não cobre o ícone
        screen.blit(glow, glow.get_rect(center=self.pos))
        screen.blit(self.icon, self.icon.get_rect(center=self.pos))
    def collect(self):
        # Avisa o jogo (via evento) qual efeito aplicar — quem decide o que
        # "rapid"/"spread"/"heal" fazem de verdade é o Player.on_powerup,
        # não o Powerup em si.
        EventHandler().notify("PowerupCollected", self.kind)
        EventHandler().notify("DestroyObj", self)
