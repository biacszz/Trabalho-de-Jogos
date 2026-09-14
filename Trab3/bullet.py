
import math
import pygame
from abc import ABC, abstractmethod
from util import EventHandler, load_image_or_fallback

class Bullet(ABC):
    """Classe base pra qualquer projétil (do jogador ou de inimigo). Não
    persegue nada — nasce com um ângulo fixo e voa reto até o tempo de vida
    acabar (life_time) ou colidir com algo (ver collisions() em main.py)."""
    def __init__(self, pos, angle, speed, life_time, radius, owner, sprite_path):
        self.pos = pygame.Vector2(pos)
        self.angle = angle
        self.speed = speed
        self.life_time = life_time
        self.radius = radius
        self.owner = owner   # "player" ou "enemy" — usado em collisions() pra saber quem pode acertar quem
        self.elapsed = 0
        self.sprite = load_image_or_fallback(sprite_path, (10, 28))

    @property
    def center(self):
        # Existe só pra Bullet ter a mesma "interface" que os outros objetos
        # (Enemy/Meteor usam .pos, mas o código de colisão em main.py chama
        # .center pra bala) sem precisar duplicar o valor.
        return self.pos

    def update(self, dt):
        self.elapsed += dt
        if self.elapsed >= self.life_time:
            # A bala "expira" sozinha depois de um tempo, mesmo sem acertar
            # nada — evita balas voando pra sempre fora da tela.
            self.destroy()
            return
        direction = pygame.Vector2(math.cos(math.radians(self.angle)),
                                   math.sin(math.radians(self.angle)))
        self.pos += direction * self.speed * dt

    def draw(self, screen):
        image = pygame.transform.rotate(self.sprite, -self.angle - 90)
        screen.blit(image, image.get_rect(center=self.pos))

    def destroy(self):
        EventHandler().notify("DestroyObj", self)

class PlayerBullet(Bullet):
    # color_theme escolhe qual sprite de laser usar (o nome do arquivo é
    # montado dinamicamente: "laserBlue01.png", "laserGreen01.png", etc.)
    def __init__(self, pos, angle, speed=10, color_theme="Blue"):
        super().__init__(pos, angle, speed, 75, 5, "player",
                         f"Lasers/laser{color_theme}01.png")

class EnemyBullet(Bullet):
    def __init__(self, pos, angle, speed=5):
        super().__init__(pos, angle, speed, 150, 6, "enemy",
                         "Lasers/laserRed01.png")
