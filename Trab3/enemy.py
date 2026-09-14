import math
import pygame
from abc import ABC, abstractmethod
from util import EventHandler, circle_collision, load_image

ENEMY_SIZE = (52, 52)

class Enemy:
    """Inimigo comum, controlado por uma máquina de estados (ver EnemyState
    logo abaixo): começa em ApproachingState (indo em direção ao jogador),
    e pode passar por StunnedState (atordoado, depois de levar dano) ou,
    no caso do ShooterEnemy, por AimingState (mirando pra atirar).
    """
    def __init__(self, pos, player, speed=1.55, hp=2, contact_damage=1):
        self.pos = pygame.Vector2(pos)
        self.player = player
        self.speed = speed
        self.radius = 22
        self.max_hp = hp
        self.hp = hp
        self.contact_damage = contact_damage
        self.state = ApproachingState(self)

    def update(self, dt):
        # A lógica de "o que fazer agora" mora inteira no estado atual —
        # o Enemy só repassa a chamada, não decide nada sozinho.
        self.state.update(dt)

    def draw(self, screen):
        self.state.draw(screen)
        # Só desenha a barrinha de vida em cima do inimigo se ele já tiver
        # apanhado (hp < max_hp) — inimigo com vida cheia não mostra barra.
        if self.hp < self.max_hp:
            w = 40
            x, y = self.pos.x - w/2, self.pos.y - self.radius - 9
            pygame.draw.rect(screen, (35, 10, 15), (x, y, w, 4), border_radius=2)      # fundo da barra
            pygame.draw.rect(screen, (80, 230, 110), (x, y, w * self.hp/self.max_hp, 4), border_radius=2)  # parte preenchida

    def change_state(self, cls):
        self.state.delete()
        self.state = cls(self)

    def take_damage(self, amount):
        self.hp -= amount
        if self.hp <= 0:
            self.destroy()
        else:
            EventHandler().notify("EnemyHit", self)
            self.change_state(StunnedState)

    def stun(self):
        # Usado pelo burst do jogador (ver player_burst em main.py) — mesmo
        # efeito de tomar dano sem realmente perder vida.
        self.change_state(StunnedState)

    def destroy(self):
        EventHandler().notify("EnemyKilled", self)
        EventHandler().notify("DestroyObj", self)

class EnemyState(ABC):
    """Classe base de todo estado de inimigo. `sprite` é um atributo de
    CLASSE (não de instância) — assim todo inimigo no mesmo estado
    compartilha a mesma imagem já carregada, em vez de cada um carregar a
    sua (ver load_enemy_assets no fim do arquivo).
    """
    def __init__(self, enemy):
        self.E = enemy

    sprite = None

    def draw(self, screen):
        image = self.sprite
        screen.blit(image, image.get_rect(center=self.E.pos))
    def delete(self):
        pass
    @abstractmethod
    def update(self, dt):
        pass

class ApproachingState(EnemyState):
    """Estado "padrão": anda reto em direção ao jogador. Se encostar nele,
    causa dano por contato e se autodestrói (inimigo comum é kamikaze)."""
    sprite = None

    def update(self, dt):
        d = self.E.player.pos - self.E.pos
        if d.length_squared():
            self.E.pos += d.normalize() * self.E.speed * dt
        if circle_collision(self.E.pos, self.E.radius, self.E.player.pos, self.E.player.radius):
            self.E.player.take_damage(self.E.contact_damage)
            self.E.destroy()

class StunnedState(EnemyState):
    """Depois de levar um tiro (e sobreviver), o inimigo fica parado por
    um tempinho antes de voltar a perseguir o jogador."""
    sprite = None
    STUN_TIME = 25
    def __init__(self, enemy):
        super().__init__(enemy)
        self.timer = self.STUN_TIME
    def update(self, dt):
        self.timer -= dt
        if self.timer <= 0:
            self.E.change_state(ApproachingState)

class AimingState(EnemyState):
    """Exclusivo do ShooterEnemy: para de andar, "mira" por um tempo e
    depois solta uma bala na direção do jogador."""
    sprite = None
    AIM_TIME = 48
    def __init__(self, enemy):
        super().__init__(enemy)
        self.timer = self.AIM_TIME
    def update(self, dt):
        self.timer -= dt
        if self.timer <= 0:
            d = self.E.player.pos - self.E.pos
            angle = math.degrees(math.atan2(d.y, d.x))
            # Import feito aqui dentro (e não no topo do arquivo) pra evitar
            # import circular: bullet.py não precisa saber nada de enemy.py,
            # só enemy.py precisa de bullet.py, e só nesse ponto específico.
            from bullet import EnemyBullet
            EventHandler().notify("SpawnObj", EnemyBullet(self.E.pos, angle, 5))
            self.E.change_state(ApproachingState)

class ShooterEnemy(Enemy):
    """Variante de inimigo que, ao chegar perto o suficiente do jogador,
    para de avançar e passa a atirar à distância em vez de colidir."""
    def __init__(self, pos, player):
        super().__init__(pos, player, speed=0.9, hp=3, contact_damage=1)
        self.aim_range = 260
    def update(self, dt):
        if isinstance(self.state, ApproachingState) and self.pos.distance_to(self.player.pos) < self.aim_range:
            self.change_state(AimingState)
        self.state.update(dt)

# Carrega os sprites de cada estado de uma vez só (chamado pelo main.py logo
# depois que a tela é criada — ver comentário em main.py sobre por quê a
# ordem importa aqui).
def load_enemy_assets():
    ApproachingState.sprite = load_image("Enemies/enemyBlue1.png", ENEMY_SIZE)
    StunnedState.sprite = load_image("Enemies/enemyGreen2.png", ENEMY_SIZE)
    AimingState.sprite = load_image("Enemies/enemyRed2.png", ENEMY_SIZE)
