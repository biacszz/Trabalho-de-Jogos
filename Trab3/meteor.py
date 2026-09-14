
import random
import pygame
from abc import ABC, abstractmethod
from util import EventHandler, circle_collision, load_image

WIDTH, HEIGHT = 960, 720
OFFSCREEN_MARGIN = 120   # distância além da borda da tela até considerarmos o meteoro "perdido"

class Meteor:
    """Obstáculo/inimigo com sua própria máquina de estados. Meteoros
    grandes se partem em dois médios ao serem destruídos (ver
    meteor_destroyed em main.py)."""
    def __init__(self, pos, player, size="large", velocity=None):
        self.pos = pygame.Vector2(pos)
        self.player = player
        self.size = size
        # (largura_sprite, altura_sprite, raio_de_colisão, vida_máxima, velocidade, caminho_da_imagem)
        data = {
            "large":  (48, 48, 30, 3, 1.1, "Meteors/meteorBrown_big1.png"),
            "medium": (34, 34, 20, 2, 1.5, "Meteors/meteorBrown_med1.png"),
            "small":  (23, 23, 13, 1, 2.0, "Meteors/meteorBrown_small1.png"),
        }[size]
        # Cuidado: essa linha desempacota os 3 primeiros valores da tupla
        # todos em `self.radius` — os dois primeiros (largura/altura do
        # sprite) acabam sobrescritos e descartados, só o terceiro (o raio
        # de colisão de verdade) sobra no final. Funciona, mas só porque
        # Python permite atribuir o mesmo nome várias vezes numa mesma linha
        # e vai ficando só o último valor.
        self.radius, self.radius, self.radius, self.max_hp, self.speed, path = data
        self.sprite = load_image(path, (data[0], data[1]))
        self.hp = self.max_hp
        self.angle = random.uniform(0, 360)
        # spin = velocidade de rotação visual (só estética, não afeta a
        # colisão) — sorteia sentido (-1 ou 1) e velocidade aleatórios pra
        # cada meteoro girar de um jeito diferente.
        self.spin = random.choice([-1, 1]) * random.uniform(0.8, 2.2)
        # Se não vier velocidade definida, cai reto pra baixo (0, 1).
        self.velocity = pygame.Vector2(velocity) if velocity else pygame.Vector2(0, 1)

        self.state = DriftingState(self)

    def update(self, dt):
        self.state.update(dt)

    def draw(self, screen):
        image = pygame.transform.rotate(self.sprite, self.angle)
        screen.blit(image, image.get_rect(center=self.pos))

    def take_damage(self, amount):
        self.hp -= amount
        if self.hp <= 0:
            self.destroy()
        else:
            self.change_state(MeteorStunnedState)

    def stun(self):
        self.change_state(MeteorStunnedState)

    def change_state(self, cls):
        self.state = cls(self)

    def destroy(self):
        # Dispara os três eventos: "MeteorDestroyed" (pra main.py checar se
        # precisa se partir em dois), "EnemyKilled" (pontuação) e
        # "DestroyObj" (remove da lista de objetos vivos).
        EventHandler().notify("MeteorDestroyed", self)
        EventHandler().notify("EnemyKilled", self)
        EventHandler().notify("DestroyObj", self)

class MeteorState(ABC):
    def __init__(self, meteor):
        self.M = meteor
    @abstractmethod
    def update(self, dt): pass

class DriftingState(MeteorState):
    """Estado "normal": o meteoro voa em linha reta na velocidade e direção
    com que nasceu (não persegue o jogador, diferente dos inimigos)."""
    def update(self, dt):
        self.M.pos += self.M.velocity * self.M.speed * dt
        self.M.angle = (self.M.angle + self.M.spin * dt) % 360
        if circle_collision(self.M.pos, self.M.radius, self.M.player.pos, self.M.player.radius):
            self.M.player.take_damage(1)
            self.M.destroy()
        elif not (-OFFSCREEN_MARGIN <= self.M.pos.x <= WIDTH+OFFSCREEN_MARGIN
                  and -OFFSCREEN_MARGIN <= self.M.pos.y <= HEIGHT+OFFSCREEN_MARGIN):
            # Um meteoro que sai da tela sem acertar o jogador NUNCA mais
            # volta (velocidade fixa, sem perseguição) — se deixado quieto,
            # ele fica "vivo" pra sempre, contando pro limite de inimigos
            # simultâneos do spawner (ver EnemySpawner.update), até que nada
            # de novo consiga aparecer. Por isso ele é removido em silêncio
            # aqui: sem pontuação e sem soltar item, já que o jogador não
            # fez nada pra "merecer" isso — só saiu da área de jogo.
            EventHandler().notify("DestroyObj", self.M)

class MeteorStunnedState(MeteorState):
    """Depois de levar um tiro (sem morrer) ou pegar um burst, o meteoro
    para de se mover por um tempo (mas continua girando) antes de voltar a
    derivar."""
    def __init__(self, meteor):
        super().__init__(meteor)
        self.timer = 20
    def update(self, dt):
        self.M.angle = (self.M.angle + self.M.spin * dt) % 360
        self.timer -= dt
        if self.timer <= 0:
            self.M.change_state(DriftingState)
