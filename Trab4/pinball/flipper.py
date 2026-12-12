import math
import pygame
from shape import Polygon
from collision import Collide
from palette import STARLIGHT, COSMIC_PINK, STAR_WHITE, DEEP_SPACE, mix
from util import neon_lines

FLIPPER_LENGTH = 70          # px, do pivô até o centro da ponta
FLIPPER_BASE_R = 11          # raio do lado do pivô
FLIPPER_TIP_R = 6            # raio da ponta, o flipper afina
REST_ANGLE = math.radians(30)    # abaixado: 30° pra baixo
UP_ANGLE = math.radians(-30)     # levantado: 30° pra cima
FLIP_SPEED = 0.2             # rad/frame subindo (60° em uns 5 frames)
RETURN_SPEED = 0.12          # rad/frame descendo, volta mais devagar do que sobe
FLIPPER_RESTITUTION = 0.3    # quica pouco pra bola conseguir parar em cima do flipper levantado

class Flipper:
    # cápsula convexa girando no pivô, refeita a cada sub-passo. o ângulo é
    # guardado como no flipper esquerdo e o direito é o espelho
    def __init__(self, pivot, side):
        self.pivot = pygame.Vector2(pivot)
        self.side = side              # "left" ou "right"
        self.angle = REST_ANGLE
        self.prev_world = self._world_angle()
        self.pressed = False
        self.dt = 1
        self.polygon = Polygon(self._build_points())
        self.color = STARLIGHT if side == "left" else COSMIC_PINK

    def _world_angle(self):
        # ângulo real na tela, o do direito é pi - ângulo
        return self.angle if self.side == "left" else math.pi - self.angle

    def _build_points(self):
        # monto a cápsula deitada no eixo x com o pivô na origem (meia volta
        # na ponta + meia volta na base), depois giro e somo o pivô
        local = []
        for i in range(7):
            t = -math.pi / 2 + math.pi * i / 6            # -90° a +90°, frente da ponta
            local.append((FLIPPER_LENGTH + FLIPPER_TIP_R * math.cos(t), FLIPPER_TIP_R * math.sin(t)))
        for i in range(7):
            t = math.pi / 2 + math.pi * i / 6             # +90° a +270°, costas da base
            local.append((FLIPPER_BASE_R * math.cos(t), FLIPPER_BASE_R * math.sin(t)))
        w = self._world_angle()
        c, s = math.cos(w), math.sin(w)
        return [(self.pivot.x + x * c - y * s, self.pivot.y + x * s + y * c) for x, y in local]

    def step(self, dt):
        # anda o ângulo na direção do alvo e só refaz o polígono se mexeu
        self.prev_world = self._world_angle()
        if self.pressed:
            self.angle = max(UP_ANGLE, self.angle - FLIP_SPEED * dt)
        else:
            self.angle = min(REST_ANGLE, self.angle + RETURN_SPEED * dt)
        if self._world_angle() != self.prev_world:
            self.polygon = Polygon(self._build_points())
        self.dt = dt

    def surface_velocity(self, point):
        # velocidade do ponto de contato: desgiro o ponto pelo giro do sub-passo
        # e vejo quanto ele andou
        delta = self._world_angle() - self.prev_world
        if delta == 0:
            return pygame.Vector2(0, 0)
        r = pygame.Vector2(point) - self.pivot
        before = self.pivot + r.rotate_rad(-delta)
        return (pygame.Vector2(point) - before) / self.dt

    def resolve(self, ball):
        hit = False
        for normal, depth, point in Collide.contacts(ball, self.polygon):
            ball.bounce(normal, depth, FLIPPER_RESTITUTION, self.surface_velocity(point))
            hit = True
        return hit

    def draw(self, screen):
        # sem brilho: contorno liso, fio claro e o pivô com anel
        pts = self.polygon.points
        pygame.draw.polygon(screen, mix(self.color, STAR_WHITE, 0.15), pts)
        neon_lines(screen, self.color, pts, closed=True, width=2, glow=0, core=False)
        w = self._world_angle()
        direction = pygame.Vector2(math.cos(w), math.sin(w))
        pygame.draw.line(screen, STAR_WHITE, self.pivot + direction * 12, self.pivot + direction * (FLIPPER_LENGTH - 2), 3)
        pygame.draw.circle(screen, DEEP_SPACE, self.pivot, 6)
        pygame.draw.circle(screen, mix(self.color, STAR_WHITE, 0.5), self.pivot, 6, 2)
