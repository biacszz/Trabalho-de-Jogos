import pygame
from palette import STARLIGHT, STAR_WHITE, mix
from util import additive, blit_additive

BALL_RADIUS = 9
GRAVITY = 0.22        # px/frame², faz o papel da inclinação da mesa
MAX_SPEED = 24        # px/frame (ver SUBSTEPS no main.py)
AIR_DRAG = 0.999      # perda mínima por frame pra bola não quicar pra sempre
TRAIL_SIZE = 10       # quantas posições antigas o rastro guarda

class Ball:
    # a bola só se move e se desenha, a colisão fica com cada elemento da
    # mesa. velocidade em px por frame
    sprite = None
    mask = None

    def __init__(self, pos):
        self.pos = pygame.Vector2(pos)
        self.vel = pygame.Vector2(0, 0)
        self.radius = BALL_RADIUS
        self.trail = []
        if Ball.sprite is None:
            Ball.sprite, Ball.mask = Ball._make_sprite()

    @staticmethod
    def _make_sprite():
        # máscara tirada do sprite com from_surface, como no exemplo do pato. o
        # halo fica fora do sprite pra não aumentar a máscara
        size = BALL_RADIUS * 2
        s = pygame.Surface((size, size), pygame.SRCALPHA)
        pygame.draw.circle(s, mix(STARLIGHT, STAR_WHITE, 0.4), (BALL_RADIUS, BALL_RADIUS), BALL_RADIUS)
        pygame.draw.circle(s, STAR_WHITE, (BALL_RADIUS - 1, BALL_RADIUS - 1), BALL_RADIUS - 2)
        pygame.draw.circle(s, (255, 255, 255), (BALL_RADIUS - 3, BALL_RADIUS - 3), 3)
        return s, pygame.mask.from_surface(s)

    @property
    def topleft(self):
        # canto superior esquerdo, que é o que o mask.overlap usa
        return (self.pos.x - self.radius, self.pos.y - self.radius)

    def step(self, dt):
        # um sub-passo da física, dt é fração de frame (1/SUBSTEPS)
        self.vel.y += GRAVITY * dt
        if self.vel.length_squared() > MAX_SPEED ** 2:
            self.vel.scale_to_length(MAX_SPEED)
        self.pos += self.vel * dt

    def update(self, dt):
        # uma vez por frame: arrasto e rastro não precisam de sub-passo
        self.vel *= AIR_DRAG
        self.trail.append(self.pos.copy())
        if len(self.trail) > TRAIL_SIZE:
            self.trail.pop(0)

    def bounce(self, normal, depth, restitution, surface_vel=None):
        # empurra a bola pra fora e, se ela vem contra a superfície, reflete a
        # componente normal: v -= (1 + e)(v·n)n. surface_vel é a velocidade do
        # flipper no contato, sem ela o flipper só servia de rampa
        self.pos += normal * depth
        surface_vel = surface_vel if surface_vel is not None else pygame.Vector2(0, 0)
        rel = self.vel - surface_vel
        vn = rel.dot(normal)
        if vn < 0:
            rel -= (1 + restitution) * vn * normal
            # atrito bem pequeno, porque roda a cada sub-passo
            tangent = rel - rel.dot(normal) * normal
            rel -= tangent * 0.002
            self.vel = rel + surface_vel
            return True
        return False

    def kick(self, normal, strength):
        # garante pelo menos `strength` na direção da normal (chute dos bumpers
        # e slingshots)
        vn = self.vel.dot(normal)
        if vn < strength:
            self.vel += normal * (strength - vn)

    def draw(self, screen):
        # rastro: brilhos aditivos cada vez menores, com um a mais no meio de
        # cada par pra não ficar pontilhado
        n = len(self.trail)
        points = []
        for i in range(n - 1):
            a, b = self.trail[i], self.trail[i + 1]
            points += [(a, i / n), ((a + b) / 2, (i + 0.5) / n)]
        for p, t in points:
            size = 8 + int(16 * t)
            blit_additive(screen, additive("glow.png", size, STARLIGHT, round(0.15 + 0.35 * t, 2)), p)
        blit_additive(screen, additive("glow.png", 46, STARLIGHT, 0.55), self.pos)
        screen.blit(self.sprite, self.topleft)
