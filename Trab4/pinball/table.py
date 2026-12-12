import math
import random
import pygame
from shape import Polygon
from collision import Collide
from util import EventHandler, load_image, load_font, additive, blit_additive, neon_lines, render_spaced, smooth_surface
from palette import DEEP_SPACE, DARK_NEBULA, NEBULA_PURPLE, COSMIC_PINK, STARLIGHT, SOLAR_GOLD, STAR_WHITE, mix

# tudo que fica parado na mesa. separei em dois grupos, um pra cada técnica:
#
#   sólidos (refletem a bola), colisão por polígono (SAT):
#     Wall, Slingshot, AsteroidBumper, Plunger, Gate e o Bumper, que é círculo.
#     resolve(ball) empurra/reflete a bola se encostou
#
#   sensores (não mudam a trajetória), colisão por máscara:
#     StarSensor (pontua) e BoostPad (acelera sem mudar a direção).
#     check(ball) dispara o evento só quando a bola entra

TABLE_W, TABLE_H = 560, 800

WALL_RESTITUTION = 0.45
SLING_KICK = 11        # px/frame, velocidade mínima que o slingshot devolve (ver Slingshot.resolve)
BUMPER_KICK = 10       # mesma coisa pro bumper redondo
ASTEROID_KICK = 7
HIT_COOLDOWN = 8       # frames sem pontuar de novo no mesmo elemento, senão pontuava a cada sub-passo
BOOST_FACTOR = 1.4
PLUNGER_TOP = 778      # y da cabeça do plunger em repouso
PLUNGER_TRAVEL = 18    # quanto ele desce com a carga cheia

BUMPER_POINTS = 100
CORE_CHARGE = 3        # acertos no star core pra ele sobrecarregar
CORE_BONUS = 2000
STAR_POS = [(202, 128), (272, 110), (342, 128)]

_fonts = {}

def label_font(size):
    # carregada só quando precisa, a fonte só existe depois do pygame.init
    if size not in _fonts:
        _fonts[size] = load_font("kenvector_future_thin.ttf", size)
    return _fonts[size]

# ---------------------------------------------------------
# sólidos
# ---------------------------------------------------------

class Wall:
    # parede da mesa (côncava ou não). o desenho vai pro fundo pré-renderizado
    restitution = WALL_RESTITUTION

    def __init__(self, points):
        self.polygon = Polygon(points)

    def resolve(self, ball):
        hit = False
        for normal, depth, _ in Collide.contacts(ball, self.polygon):
            ball.bounce(normal, depth, self.restitution)
            hit = True
        return hit

    def update(self, dt):
        pass

    def draw(self, screen):
        pass

class Slingshot(Wall):
    # triângulo acima dos flippers. só a hipotenusa chuta, o resto é parede
    def __init__(self, points, kick_face, color):
        super().__init__(points)
        self.color = color
        a, b = pygame.Vector2(kick_face[0]), pygame.Vector2(kick_face[1])
        # normal da face de chute apontando pra fora do triângulo
        n = (b - a).rotate(90).normalize()
        center = pygame.Vector2(self.polygon.center())
        if n.dot((a + b) / 2 - center) < 0:
            n = -n
        self.kick_normal = n
        self.kick_face = (a, b)
        self.cooldown = 0
        self.flash = 0

    def resolve(self, ball):
        hit = False
        for normal, depth, point in Collide.contacts(ball, self.polygon):
            ball.bounce(normal, depth, self.restitution)
            hit = True
            if normal.dot(self.kick_normal) > 0.9 and self.cooldown <= 0:
                # com chute fixo a bola ficava presa quicando de um slingshot
                # pro outro, então coloquei uma variação pequena no chute
                direction = self.kick_normal.rotate(random.uniform(-8, 8))
                ball.kick(direction, SLING_KICK * random.uniform(0.9, 1.15))
                self.cooldown = HIT_COOLDOWN
                self.flash = 10
                EventHandler().notify("SlingshotHit", {"pos": pygame.Vector2(point), "points": 10, "color": self.color})
        return hit

    def update(self, dt):
        self.cooldown = max(0, self.cooldown - dt)
        self.flash = max(0, self.flash - dt)

    def draw(self, screen):
        lit = self.flash > 0
        pts = self.polygon.points
        # preenchimento translúcido, que acende quando chuta
        box = self.polygon.bounding_box
        fill = pygame.Surface(box.size, pygame.SRCALPHA)
        pygame.draw.polygon(fill, (*self.color, 90 if lit else 25), [(x - box.x, y - box.y) for x, y in pts])
        screen.blit(fill, box.topleft)
        # parado quase sem brilho, só acende quando chuta
        if lit:
            neon_lines(screen, self.color, pts, closed=True, width=3, glow=10, glow_alpha=150, cache=True)
        else:
            neon_lines(screen, self.color, pts, closed=True, width=2, glow=4, glow_alpha=40, cache=True)
        # o elástico da face de chute num tom mais claro
        a, b = self.kick_face
        inset = self.kick_normal * -3
        pygame.draw.line(screen, STAR_WHITE if lit else mix(self.color, STAR_WHITE, 0.5), a + inset, b + inset, 2)

def make_ring(rx, ry, tilt, color, alpha, width=1):
    # anel orbital: elipse partida na metade de trás e na da frente,
    # desenhada em 3x pra ficar lisa
    halves = []
    for start, stop in ((0, math.pi), (math.pi, 2 * math.pi)):
        def draw(s, k, start=start, stop=stop):
            pygame.draw.arc(s, (*color, alpha), (2 * k, 2 * k, rx * 2 * k, ry * 2 * k), start, stop, width * k)
        flat = smooth_surface((rx * 2 + 4, ry * 2 + 4), draw, color)
        halves.append(pygame.transform.rotozoom(flat, -tilt, 1))
    return halves

def ring_point(center, rx, ry, tilt, angle):
    # ponto da elipse inclinada no ângulo dado, e se ele tá na metade de trás
    p = pygame.Vector2(rx * math.cos(angle), -ry * math.sin(angle)).rotate(tilt)
    return pygame.Vector2(center) + p, math.sin(angle) > 0

class Bumper:
    # bumper redondo, o único sólido que é círculo. troquei os planetas por um
    # orbe neon: dois com anel orbital e o do meio com mini constelação
    def __init__(self, pos, color, style, tilt=0, radius=24):
        self.pos = pygame.Vector2(pos)
        self.radius = radius
        self.color = color
        self.style = style            # "ring" ou "constellation"
        self.tilt = tilt
        self.cooldown = 0
        self.flash = 0
        self.t = 0
        self.bodies = {lit: self._make_body(lit) for lit in (False, True)}
        if style == "ring":
            self.rings = {lit: make_ring(40, 11, tilt, mix(color, STAR_WHITE, 0.5 if lit else 0.15), 230 if lit else 150, 2 if lit else 1)
                          for lit in (False, True)}
        self.label = render_spaced(label_font(11), str(BUMPER_POINTS), mix(color, STAR_WHITE, 0.3), 1)

    def _make_body(self, lit):
        # núcleo indo do escuro pra quase branco no centro, com contorno fino
        r = self.radius
        edge = mix(DARK_NEBULA, self.color, 0.35)
        hot = mix(self.color, STAR_WHITE, 0.9 if lit else 0.55)

        def draw(s, k):
            c = (r + 2) * k
            for i in range(r - 2, 0, -1):
                t = (1 - i / (r - 2)) ** 1.6
                pygame.draw.circle(s, (*mix(edge, hot, t), 255), (c, c), i * k)
            pygame.draw.circle(s, (*mix(self.color, STAR_WHITE, 0.4 if lit else 0.15), 255), (c, c), (r - 1) * k, 2 * k)
        return smooth_surface((r * 2 + 4, r * 2 + 4), draw, self.color)

    def resolve(self, ball):
        hit = Collide.circle_circle(ball.pos, ball.radius, self.pos, self.radius)
        if not hit:
            return False
        normal, depth = hit
        ball.bounce(normal, depth, WALL_RESTITUTION)
        ball.kick(normal, BUMPER_KICK)
        if self.cooldown <= 0:
            self.cooldown = HIT_COOLDOWN
            self.flash = 10
            EventHandler().notify("BumperHit", {"pos": self.pos.copy(), "points": BUMPER_POINTS, "radius": self.radius, "color": self.color})
        return True

    def update(self, dt):
        self.cooldown = max(0, self.cooldown - dt)
        self.flash = max(0, self.flash - dt)
        self.t += dt

    def draw(self, screen):
        lit = self.flash > 0
        # brilho fraquinho parado, forte só quando a bola bate
        blit_additive(screen, additive("glow.png", 96, self.color, 0.6 if lit else 0.15), self.pos)
        body = self.bodies[lit]
        if self.style == "ring":
            back, front = self.rings[lit]
            moon, behind = ring_point(self.pos, 40, 11, self.tilt, self.t * 0.035)
            screen.blit(back, back.get_rect(center=self.pos))
            if behind:
                pygame.draw.circle(screen, mix(self.color, STAR_WHITE, 0.4), moon, 2)
            screen.blit(body, body.get_rect(center=self.pos))
            screen.blit(front, front.get_rect(center=self.pos))
            if not behind:
                pygame.draw.circle(screen, STAR_WHITE, moon, 2)
        else:
            # mini constelação: 6 pontos girando ligados por linhas em 3x (o aaline
            # deixava pixels coloridos no canvas 24-bit)
            dots = [self.pos + pygame.Vector2(34, 0).rotate(i * 60 + self.t * 0.4) for i in range(6)]
            line = mix(DEEP_SPACE, self.color, 0.6 if lit else 0.35)
            neon_lines(screen, line, dots, closed=True, width=1, glow=0, core=False)
            screen.blit(body, body.get_rect(center=self.pos))
            for p in dots:
                pygame.draw.circle(screen, mix(self.color, STAR_WHITE, 0.6), p, 2)
        screen.blit(self.label, self.label.get_rect(center=(self.pos.x, self.pos.y + self.radius + 13)))

class AsteroidBumper(Wall):
    # star core: côncavo de propósito (duas mordidas) pra usar a decomposição
    # convexa. a cada CORE_CHARGE acertos sobrecarrega e dá bônus
    def __init__(self, points):
        super().__init__(points)
        self.cooldown = 0
        self.flash = 0
        self.overload = 0
        self.charge = 0
        self.t = 0
        self.center = pygame.Vector2(self.polygon.bounding_box.center)
        self.ring = make_ring(86, 20, -16, mix(COSMIC_PINK, STAR_WHITE, 0.2), 110)
        self.label = render_spaced(label_font(13), "STAR CORE", mix(COSMIC_PINK, STAR_WHITE, 0.6), 5)

    def resolve(self, ball):
        hit = False
        for normal, depth, point in Collide.contacts(ball, self.polygon):
            ball.bounce(normal, depth, WALL_RESTITUTION)
            ball.kick(normal, ASTEROID_KICK)
            hit = True
            if self.cooldown <= 0:
                self.cooldown = HIT_COOLDOWN
                self.flash = 10
                EventHandler().notify("AsteroidHit", {"pos": pygame.Vector2(point), "points": 250})
                self.charge += 1
                if self.charge >= CORE_CHARGE:
                    self.charge = 0
                    self.overload = 45
                    EventHandler().notify("CoreOverload", {"pos": self.center.copy(), "points": CORE_BONUS})
        return hit

    def update(self, dt):
        self.cooldown = max(0, self.cooldown - dt)
        self.flash = max(0, self.flash - dt)
        self.overload = max(0, self.overload - dt)
        self.t += dt

    def draw(self, screen):
        lit = self.flash > 0
        # pulso: o brilho respira devagar e acende quando a bola bate
        pulse = 0.42 + 0.14 * math.sin(self.t * 0.05)
        blit_additive(screen, additive("glow.png", 160, NEBULA_PURPLE, round(0.9 if lit else pulse, 2)), self.center)
        if self.overload:
            k = self.overload / 45
            blit_additive(screen, additive("ring.png", int(120 + 160 * (1 - k)) // 4 * 4, SOLAR_GOLD, round(k, 1)), self.center)
            blit_additive(screen, additive("glow.png", 200, SOLAR_GOLD, round(0.6 * k, 1)), self.center)
        # órbita tracejada girando devagar, com umas partículas passando nela
        r = 64
        rect = pygame.Rect(0, 0, r * 2, r * 2)
        rect.center = self.center
        offset = self.t * 0.004
        for i in range(24):
            start = offset + i * 2 * math.pi / 24
            pygame.draw.arc(screen, mix(DEEP_SPACE, NEBULA_PURPLE, 0.55), rect, start, start + 0.13, 1)
        for i, speed in enumerate((0.012, -0.009, 0.007, -0.014, 0.01)):
            p = self.center + pygame.Vector2(r, 0).rotate_rad(i * 1.3 + self.t * speed)
            blit_additive(screen, additive("glow.png", 12, COSMIC_PINK, 0.7), p)
        back, front = self.ring
        screen.blit(back, back.get_rect(center=self.center))
        pts = self.polygon.points
        self.polygon.draw(screen, mix(NEBULA_PURPLE, COSMIC_PINK, 0.4) if lit else mix(DARK_NEBULA, NEBULA_PURPLE, 0.6))
        # as facetas do cristal são as próprias diagonais da decomposição
        for a, b in self.polygon.decomposition_edges:
            neon_lines(screen, mix(NEBULA_PURPLE, COSMIC_PINK, 0.6), [a, b], width=1, glow=0, core=False, cache=True)
        neon_lines(screen, COSMIC_PINK, pts, closed=True, width=2, glow=10, glow_alpha=170 if lit else 120, cache=True)
        screen.blit(front, front.get_rect(center=self.center))
        # rótulo e a carga: um losango por acerto até sobrecarregar
        y = self.center.y + r + 14
        screen.blit(self.label, self.label.get_rect(center=(self.center.x, y)))
        for i in range(CORE_CHARGE):
            cx, cy = self.center.x + (i - (CORE_CHARGE - 1) / 2) * 14, y + 16
            diamond = [(cx, cy - 4), (cx + 4, cy), (cx, cy + 4), (cx - 4, cy)]
            if i < self.charge:
                pygame.draw.polygon(screen, SOLAR_GOLD, diamond)
            else:
                pygame.draw.polygon(screen, mix(DEEP_SPACE, SOLAR_GOLD, 0.45), diamond, 1)

class Plunger(Wall):
    # chão da canaleta. desce enquanto o espaço tá apertado e quem lança a
    # bola é o launch() do main.py
    def __init__(self, x0, x1):
        self.x0, self.x1 = x0, x1
        self.charge = 0         # de 0 a 1
        self._rebuild()

    def _rebuild(self):
        top = PLUNGER_TOP + PLUNGER_TRAVEL * self.charge
        self.top = top
        self.polygon = Polygon([(self.x0, top), (self.x1, top), (self.x1, TABLE_H + 30), (self.x0, TABLE_H + 30)])

    def set_charge(self, charge):
        if charge != self.charge:
            self.charge = charge
            self._rebuild()

    def holds(self, ball):
        # pra saber se dá pra lançar
        return self.x0 <= ball.pos.x <= self.x1 and ball.pos.y > self.top - 30

    def draw(self, screen):
        head = pygame.Rect(self.x0 + 3, self.top, self.x1 - self.x0 - 6, TABLE_H - self.top)
        pygame.draw.rect(screen, DARK_NEBULA, head, border_radius=3)
        # a mola: risquinhos que ficam mais juntos e mais claros com a carga
        color = mix(NEBULA_PURPLE, STARLIGHT, self.charge)
        for y in range(int(self.top) + 6, TABLE_H, 6):
            pygame.draw.line(screen, color, (head.left + 3, y), (head.right - 4, y), 1)
        neon_lines(screen, STARLIGHT, [(head.left, self.top), (head.right, self.top)], width=2, glow=3, glow_alpha=40)

class Gate(Wall):
    # portinha de mão única no topo da canaleta, pra bola não voltar pro
    # plunger. inclinada pra bola não parar em cima. é um Wall que ignora a
    # bola vindo de baixo ou se afastando
    def __init__(self, hinge, free_end, thickness=4):
        self.hinge = pygame.Vector2(hinge)
        free = pygame.Vector2(free_end)
        super().__init__([self.hinge, free, free + (0, thickness), self.hinge + (0, thickness)])
        self.x_range = (min(free.x, self.hinge.x), max(free.x, self.hinge.x))
        n = (free - self.hinge).rotate(90).normalize()
        self.normal = n if n.y < 0 else -n      # normal da face de cima
        self.free = free
        self.open = 0           # de 0 a 1, só pra animação
        self.opening = False

    def above(self, ball):
        return (ball.pos - self.hinge).dot(self.normal) > 0

    def resolve(self, ball):
        above = self.above(ball)
        # o desenho começa a abrir quando a bola vem subindo e chega perto
        in_span = self.x_range[0] <= ball.pos.x <= self.x_range[1]
        coming = in_span and ball.vel.y < 0 and -ball.radius * 3 < ball.pos.y - self.hinge.y < 90
        self.opening = self.opening or coming
        if not above or ball.vel.dot(self.normal) >= 0:
            return False
        return super().resolve(ball)

    def update(self, dt):
        # abre rápido e fecha devagar
        if self.opening:
            self.open = min(1, self.open + 0.25 * dt)
        else:
            self.open = max(0, self.open - 0.05 * dt)
        self.opening = False

    def draw(self, screen):
        # a física usa a porta sempre fechada, o desenho só recolhe ela pra
        # dentro da parede
        k = 1 - (1 - self.open) ** 2
        end = self.hinge + (self.free - self.hinge) * (1 - k)
        if (end - self.hinge).length() < 2:
            return
        neon_lines(screen, NEBULA_PURPLE, [self.hinge, end], width=3, glow=8, glow_alpha=100, cache=self.open == 0)

# ---------------------------------------------------------
# sensores (máscara)
# ---------------------------------------------------------

class Sensor:
    # base dos sensores: máscara tirada da imagem, como no exemplo do pato. o
    # inside faz o efeito disparar só na entrada da bola. mask_image é pra
    # quando o desenho tem coisa em volta que não deve ativar
    def __init__(self, image, center, mask_image=None):
        self.image = image
        # limiar 1 em vez do padrão 127: a segunda seta do boost tem alpha 120
        # e ficava fora da máscara
        self.mask = pygame.mask.from_surface(mask_image if mask_image else image, 1)
        self.rect = image.get_rect(center=center)
        self.inside = False

    def check(self, ball):
        touching = Collide.mask_overlap(self.mask, self.rect.topleft, ball.mask, ball.topleft)
        if touching and not self.inside:
            self.on_enter(ball)
        self.inside = touching

    def on_enter(self, ball):
        pass

    def update(self, dt):
        pass

class StarSensor(Sensor):
    # estrela rollover: +500 e acende, não mexe na bola
    SIZE = 40

    def __init__(self, center):
        self.lit_image = self.make_image(True)
        self.off_image = self.make_image(False)
        # a máscara é só a estrela, sem o disco de fundo
        shape = pygame.Surface((self.SIZE, self.SIZE), pygame.SRCALPHA)
        pygame.draw.polygon(shape, (255, 255, 255), self.star_points())
        super().__init__(self.lit_image, center, shape)
        self.lit = False

    @classmethod
    def star_points(cls, outer=15, inner=4.5, center=None):
        c = center if center else (cls.SIZE / 2, cls.SIZE / 2)
        pts = []
        for i in range(8):
            r = outer if i % 2 == 0 else inner
            a = -math.pi / 2 + i * math.pi / 4
            pts.append((c[0] + r * math.cos(a), c[1] + r * math.sin(a)))
        return pts

    @classmethod
    def make_image(cls, lit, size=None):
        # disco escuro com anel e a estrela por cima, o HUD usa o mesmo desenho
        size = size or cls.SIZE
        k = size / cls.SIZE
        s = pygame.Surface((size, size), pygame.SRCALPHA)
        c = size / 2
        pygame.draw.circle(s, (*DARK_NEBULA, 230), (c, c), 19 * k)
        pygame.draw.circle(s, (*mix(NEBULA_PURPLE, COSMIC_PINK, 0.5), 150 if lit else 70), (c, c), 19 * k, 1)
        pts = cls.star_points(15 * k, 4.5 * k, (c, c))
        if lit:
            pygame.draw.polygon(s, mix(COSMIC_PINK, STAR_WHITE, 0.55), pts)
            pygame.draw.polygon(s, COSMIC_PINK, pts, 1)
        else:
            pygame.draw.polygon(s, mix(DARK_NEBULA, NEBULA_PURPLE, 0.3), pts)
            pygame.draw.polygon(s, mix(DARK_NEBULA, NEBULA_PURPLE, 0.8), pts, 1)
        return s

    def on_enter(self, ball):
        # estrela já acesa não pontua de novo até as três apagarem
        if self.lit:
            return
        self.lit = True
        EventHandler().notify("StarCollected", {"pos": pygame.Vector2(self.rect.center), "points": 500, "star": self})

    def draw(self, screen):
        if self.lit:
            blit_additive(screen, additive("glow.png", 72, COSMIC_PINK, 0.4), self.rect.center)
            screen.blit(self.lit_image, self.rect)
        else:
            screen.blit(self.off_image, self.rect)

class BoostPad(Sensor):
    # seta de aceleração: multiplica a velocidade sem mudar a direção, só se a
    # bola estiver subindo (senão jogava ela direto no dreno)
    def __init__(self, center, direction=(0, -1)):
        super().__init__(self._make_image(), center)
        # cópia mais escura pra seta parada, a máscara sai da original
        self.dim_image = self.image.copy()
        self.dim_image.fill((165, 165, 165, 255), special_flags=pygame.BLEND_RGBA_MULT)
        self.direction = pygame.Vector2(direction)
        self.flash = 0

    @staticmethod
    def _make_image():
        # dois chevrons côncavos, a máscara sai desse desenho
        s = pygame.Surface((36, 44), pygame.SRCALPHA)
        for y0, alpha in ((0, 240), (20, 120)):
            pts = [(2, y0 + 18), (18, y0 + 2), (34, y0 + 18), (34, y0 + 24), (18, y0 + 9), (2, y0 + 24)]
            pygame.draw.polygon(s, (*STARLIGHT, alpha), pts)
        return s

    def on_enter(self, ball):
        if ball.vel.dot(self.direction) > 0.5:
            ball.vel *= BOOST_FACTOR
            self.flash = 12
            EventHandler().notify("Boost", {"pos": pygame.Vector2(self.rect.center), "points": 50})

    def update(self, dt):
        self.flash = max(0, self.flash - dt)

    def draw(self, screen):
        blit_additive(screen, additive("glow.png", 70, STARLIGHT, 0.7 if self.flash else 0.1), self.rect.center)
        screen.blit(self.image if self.flash else self.dim_image, self.rect)

# ---------------------------------------------------------
# layout
# ---------------------------------------------------------

def mirror(points, axis_x=272):
    # o campo é simétrico em x = 272, então só escrevo o lado esquerdo
    return [(2 * axis_x - x, y) for x, y in points]

def arc_points(cx, cy, rx, ry, steps=18):
    # arco do topo, da esquerda pra direita, como sequência de vértices
    return [(cx + rx * math.cos(math.pi - math.pi * i / steps),
             cy - ry * math.sin(math.pi - math.pi * i / steps)) for i in range(steps + 1)]

TOP_ARC = arc_points(291, 200, 249, 170)

# contorno do campo, só pro desenho do fundo. o arco tem mais pontos que o
# da parede pra curva não sair quebrada
PLAYFIELD_OUTLINE = (
    [(42, 590), (42, 200)] + arc_points(291, 200, 249, 170, steps=90) +
    [(540, 800), (512, 800), (512, 300), (502, 300), (502, 590),
     (364, 690), (364, 800), (180, 800), (180, 690)]
)

LEFT_SLING = [(95, 520), (95, 591), (160, 638)]
ASTEROID = [(230, 420), (262, 400), (300, 412), (318, 446), (292, 466),
            (306, 500), (262, 494), (236, 476), (248, 450)]

def build_table():
    # paredes são polígonos sólidos com a bola do lado de fora. o teto é
    # côncavo e vira 21 pedaços convexos
    walls = [
        Wall(TOP_ARC + [(TABLE_W, 200), (TABLE_W, -30), (0, -30), (0, 200)]),          # teto em arco
        Wall([(0, 195), (42, 195), (42, 590), (180, 690), (180, 830), (0, 830)]),        # parede esq. + inlane esq.
        Wall([(502, 300), (512, 300), (512, 830), (364, 830), (364, 690), (502, 590)]),  # canaleta + inlane dir.
        Wall([(540, 195), (TABLE_W, 195), (TABLE_W, 830), (540, 830)]),                  # parede direita
    ]
    slings = [
        Slingshot(LEFT_SLING, (LEFT_SLING[0], LEFT_SLING[2]), STARLIGHT),
        Slingshot(mirror(LEFT_SLING), (mirror(LEFT_SLING)[0], mirror(LEFT_SLING)[2]), COSMIC_PINK),
    ]
    bumpers = [
        Bumper((212, 230), COSMIC_PINK, "ring", -14),
        Bumper((332, 230), STARLIGHT, "ring", 14),
        Bumper((272, 315), mix(NEBULA_PURPLE, COSMIC_PINK, 0.5), "constellation"),
    ]
    asteroid = AsteroidBumper(ASTEROID)
    plunger = Plunger(512, 540)
    # dobradiça na parede direita, ponta solta em cima da canaleta
    gate = Gate((540, 281), (502, 301))
    stars = [StarSensor(pos) for pos in STAR_POS]
    boosts = [BoostPad((68, 345)), BoostPad((476, 345))]
    return {
        "walls": walls, "slings": slings, "bumpers": bumpers, "asteroid": asteroid,
        "plunger": plunger, "gate": gate, "stars": stars, "boosts": boosts,
    }

def offset_line(points, d):
    # desloca a linha d px pra dentro do campo (média das normais nos vértices)
    pts = [pygame.Vector2(p) for p in points]
    out = []
    for i, p in enumerate(pts):
        normals = []
        if i > 0:
            normals.append((p - pts[i - 1]).rotate(90).normalize())
        if i < len(pts) - 1:
            normals.append((pts[i + 1] - p).rotate(90).normalize())
        n = sum(normals, pygame.Vector2())
        n = n.normalize() if n.length_squared() else normals[0]
        scale = min(2.5, 1 / max(0.2, n.dot(normals[0])))
        out.append(p + n * d * scale)
    return out

def build_background():
    # pré-renderiza o que é estático: o gradiente do mockup com a nebulosa
    # fraquinha por baixo pra dar textura
    surf = pygame.Surface((TABLE_W, TABLE_H), 0, 24)
    surf.fill(DEEP_SPACE)
    field = pygame.Surface((TABLE_W, TABLE_H), 0, 24)
    field.fill(DEEP_SPACE)
    # recorte da nebulosa, sem emenda de tile
    nebula = load_image("nebula.png").subsurface(pygame.Rect(180, 120, TABLE_W, TABLE_H)).copy()
    nebula.set_alpha(110)
    field.blit(nebula, (0, 0))

    # gradiente radial: elipses de fora pra dentro, cada uma mais roxa
    grad = pygame.Surface((TABLE_W, TABLE_H), pygame.SRCALPHA)
    center_color = mix(NEBULA_PURPLE, COSMIC_PINK, 0.15)
    steps = 90
    for i in range(steps):
        t = i / (steps - 1)
        rx, ry = 330 * (1 - t) + 10, 470 * (1 - t) + 10
        color = mix(DEEP_SPACE, center_color, 0.5 * t ** 1.6)
        pygame.draw.ellipse(grad, (*color, int(210 * min(1, t * 3))), pygame.Rect(272 - rx, 400 - ry, rx * 2, ry * 2))
    field.blit(grad, (0, 0))

    # estrelas de um pixel com semente fixa, o céu sai sempre igual
    rng = random.Random(11)
    for _ in range(170):
        x, y = rng.randrange(TABLE_W), rng.randrange(TABLE_H)
        c = mix(DEEP_SPACE, rng.choice((STAR_WHITE, COSMIC_PINK, STARLIGHT, STAR_WHITE)), 0.25 + 0.6 * rng.random())
        field.set_at((x, y), c)

    # recorto o campo no formato da mesa com uma máscara
    cut = pygame.Surface((TABLE_W, TABLE_H), pygame.SRCALPHA)
    pygame.draw.polygon(cut, (255, 255, 255, 255), PLAYFIELD_OUTLINE)
    field = field.convert_alpha()
    field.blit(cut, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    # fora da mesa, só umas estrelas bem apagadas
    for _ in range(60):
        surf.set_at((rng.randrange(TABLE_W), rng.randrange(TABLE_H)), mix(DEEP_SPACE, STAR_WHITE, 0.25))
    surf.blit(field, (0, 0))

    # borda neon terminando nas bordas do dreno, com um fio interno mais fino
    start = PLAYFIELD_OUTLINE.index((180, 800))
    end = PLAYFIELD_OUTLINE.index((364, 800))
    edge = PLAYFIELD_OUTLINE[start:] + PLAYFIELD_OUTLINE[:end + 1]
    inner_color = mix(mix(NEBULA_PURPLE, COSMIC_PINK, 0.5), DEEP_SPACE, 0.45)
    neon_lines(surf, inner_color, offset_line(edge, 7), width=1, glow=0, core=False)
    neon_lines(surf, NEBULA_PURPLE, edge, width=3, glow=10, glow_alpha=120)
    return surf
