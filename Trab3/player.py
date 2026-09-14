
import math
import pygame
from abc import ABC, abstractmethod
from util import EventHandler, load_image, clamp
from bullet import PlayerBullet

WIDTH, HEIGHT = 960, 720
PLAYER_SPEED = 4.4
PLAYER_MAX_HP = 5
INVINCIBILITY_TIME = 90   # frames de invencibilidade depois de tomar dano (90/60 = 1.5s)
BURST_COOLDOWN = 300      # frames de recarga do burst (300/60 = 5s)
BURST_RADIUS = 155        # alcance do burst, em pixels

class Player:
    """Jogador com DUAS máquinas de estado independentes rodando ao mesmo
    tempo: `weapon_state` (qual arma está ativa: normal/rápida/espalhada) e
    `damage_state` (se está vulnerável ou piscando invencível depois de
    apanhar). Elas não se misturam — trocar de arma não afeta a
    invencibilidade, e vice-versa.
    """
    def __init__(self, pos):
        self.pos = pygame.Vector2(pos)
        self.radius = 19
        self.hp = PLAYER_MAX_HP
        self.max_hp = PLAYER_MAX_HP
        self.fire_cooldown = 0
        self.burst_cooldown = 0
        self.weapon_state = NormalWeapon(self)
        self.damage_state = VulnerableState(self)
        self.last_shot_angle = 0   # guarda o último ângulo mirado, pra nave não "resetar" de direção quando o mouse fica parado em cima dela

        bus = EventHandler()
        bus.subscribe("PowerupCollected", self.on_powerup)
        bus.subscribe("PlayerDied", self._unsubscribe)

    def update(self, dt):
        self._move()
        self.weapon_state.update(dt)
        self.damage_state.update(dt)
        self.fire_cooldown = max(0, self.fire_cooldown - dt)
        self.burst_cooldown = max(0, self.burst_cooldown - dt)

    def draw(self, screen):
        # Enquanto invencível, a nave pisca (fica invisível por alguns
        # frames a cada ciclo) — é só não desenhar nada nesses frames.
        if isinstance(self.damage_state, InvincibleState) and (self.damage_state.blink // 5) % 2 == 0:
            return
        mouse = pygame.Vector2(pygame.mouse.get_pos())
        d = mouse - self.pos
        # Se o mouse estiver bem em cima da nave (distância ~0), math.atan2
        # ficaria indefinido — nesse caso mantém o último ângulo válido em
        # vez de deixar a nave "tremer" de direção.
        angle = math.degrees(math.atan2(d.y, d.x)) if d.length_squared() else self.last_shot_angle
        self.last_shot_angle = angle
        self.weapon_state.draw(screen, angle)

    def _move(self):
        keys = pygame.key.get_pressed()
        # Suporta WASD e setas ao mesmo tempo (o "or" deixa qualquer um dos
        # dois valer). O resultado é um vetor de -1 a 1 em cada eixo.
        direction = pygame.Vector2(
            (keys[pygame.K_d] or keys[pygame.K_RIGHT]) - (keys[pygame.K_a] or keys[pygame.K_LEFT]),
            (keys[pygame.K_s] or keys[pygame.K_DOWN]) - (keys[pygame.K_w] or keys[pygame.K_UP])
        )
        if direction.length_squared():
            # normalize() é essencial aqui: sem isso, andar na diagonal
            # (dois eixos ao mesmo tempo) seria mais rápido que andar reto,
            # porque o vetor diagonal (1,1) tem comprimento maior que 1.
            self.pos += direction.normalize() * PLAYER_SPEED
        # Prende a nave dentro da tela (com uma margem pra não cortar o sprite).
        self.pos.x = clamp(self.pos.x, 28, WIDTH - 28)
        self.pos.y = clamp(self.pos.y, 35, HEIGHT - 30)

    def action_1(self):
        # Botão esquerdo do mouse: atira, respeitando o cooldown da arma atual.
        if self.fire_cooldown <= 0:
            mouse = pygame.Vector2(pygame.mouse.get_pos())
            d = mouse - self.pos
            angle = math.degrees(math.atan2(d.y, d.x))
            self.weapon_state.shoot(angle)
            self.fire_cooldown = self.weapon_state.cooldown_time
            EventHandler().notify("PlayerShot", None)

    def action_2(self):
        # Tecla espaço: dispara o burst (onda que atordoa tudo ao redor),
        # só se o cooldown de 5s já tiver passado. Quem realmente reage a
        # esse evento (atordoar inimigos, mostrar o efeito visual) é o
        # main.py — o Player só avisa que o burst aconteceu.
        if self.burst_cooldown <= 0:
            EventHandler().notify("PlayerBurst", {"pos": self.pos.copy(), "radius": BURST_RADIUS})
            self.burst_cooldown = BURST_COOLDOWN

    def change_weapon(self, cls):
        self.weapon_state.delete()
        self.weapon_state = cls(self)

    def change_damage_state(self, cls):
        self.damage_state.delete()
        self.damage_state = cls(self)

    def take_damage(self, amount=1):
        # Delega pro estado de dano atual decidir o que fazer — se estiver
        # invencível (InvincibleState), o dano é simplesmente ignorado.
        self.damage_state.take_damage(amount)

    def on_powerup(self, kind):
        if kind == "rapid":
            self.change_weapon(RapidWeapon)
        elif kind == "spread":
            self.change_weapon(SpreadWeapon)
        elif kind == "heal":
            self.hp = min(self.max_hp, self.hp + 1)

    def _unsubscribe(self, dead):
        # Importante: como o EventHandler é um Singleton global, se a gente
        # não se desinscrever quando o jogador morre, essa instância antiga
        # continuaria "viva" recebendo eventos pra sempre (memory leak) mesmo
        # depois de reset() criar um Player novo.
        if dead is self:
            bus = EventHandler()
            bus.unsubscribe("PowerupCollected", self.on_powerup)
            bus.unsubscribe("PlayerDied", self._unsubscribe)

class WeaponState(ABC):
    """Classe base do estado 'qual arma está equipada'. Cada arma concreta
    (Normal/Rapid/Spread) só precisa dizer seu cooldown, nome, sprite e como
    atirar — o resto (girar o sprite na direção do mouse, trocar de volta
    pra arma normal quando o tempo acabar) é compartilhado aqui.
    """
    sprite = None
    cooldown_time = 15
    duration = None    # None = dura pra sempre (arma normal); as outras têm um tempo limite
    name = "NORMAL"

    def __init__(self, player):
        self.P = player
        self.elapsed = 0

    def update(self, dt):
        if self.duration is not None:
            self.elapsed += dt
            if self.elapsed >= self.duration:
                self.P.change_weapon(NormalWeapon)

    def draw(self, screen, angle):
        if self.sprite is None:
            # Carregamento "preguiçoso" (lazy): só busca a imagem na primeira
            # vez que essa arma é desenhada, não quando a classe é criada.
            self.sprite = load_image("playerShip1_blue.png", (62, 62))
        # -angle-90 porque o sprite original da nave já "aponta" pra cima
        # (90°) e o Pygame gira no sentido anti-horário — sem esse ajuste
        # a nave apontaria pro lado errado do cursor.
        rotated = pygame.transform.rotate(self.sprite, -angle - 90)
        screen.blit(rotated, rotated.get_rect(center=self.P.pos))

    def delete(self):
        pass

    @abstractmethod
    def shoot(self, angle):
        pass

class NormalWeapon(WeaponState):
    name = "PLASMA"
    cooldown_time = 15
    def shoot(self, angle):
        EventHandler().notify("SpawnObj", PlayerBullet(self.P.pos, angle, 10, "Blue"))

class RapidWeapon(WeaponState):
    name = "RAPID"
    cooldown_time = 6     # atira bem mais rápido que a normal (6 frames vs 15)
    duration = 360        # mas só dura 360 frames (6s) antes de voltar pra normal
    def __init__(self, player):
        super().__init__(player)
        self.sprite = load_image("playerShip1_green.png", (62, 62))
    def shoot(self, angle):
        EventHandler().notify("SpawnObj", PlayerBullet(self.P.pos, angle, 13, "Green"))

class SpreadWeapon(WeaponState):
    name = "SPREAD"
    cooldown_time = 23
    duration = 360
    def __init__(self, player):
        super().__init__(player)
        self.sprite = load_image("playerShip1_red.png", (62, 62))
    def shoot(self, angle):
        # Atira 3 balas de uma vez, em leques de -15°/0°/+15° em volta da mira.
        for offset in (-15, 0, 15):
            EventHandler().notify("SpawnObj", PlayerBullet(self.P.pos, angle + offset, 10, "Red"))

class DamageState(ABC):
    """Classe base do estado 'vulnerável ou invencível'."""
    def __init__(self, player):
        self.P = player
    def update(self, dt):
        pass
    def delete(self):
        pass
    @abstractmethod
    def take_damage(self, amount):
        pass

class VulnerableState(DamageState):
    def take_damage(self, amount):
        self.P.hp -= amount
        EventHandler().notify("PlayerDamaged", self.P.hp)
        if self.P.hp <= 0:
            EventHandler().notify("PlayerDied", self.P)
        else:
            # Depois de tomar dano (e não morrer), vira invencível por um
            # tempinho — impede que um único grupo de inimigos tire toda a
            # vida do jogador de uma vez só.
            self.P.change_damage_state(InvincibleState)

class InvincibleState(DamageState):
    def __init__(self, player):
        super().__init__(player)
        self.timer = INVINCIBILITY_TIME
        self.blink = 0
    def update(self, dt):
        self.timer -= dt
        self.blink += dt
        if self.timer <= 0:
            self.P.change_damage_state(VulnerableState)
    def take_damage(self, amount):
        # Enquanto invencível, dano simplesmente não faz nada.
        pass
