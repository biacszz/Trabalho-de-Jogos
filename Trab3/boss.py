
import math
import pygame
from enemy import Enemy, EnemyState
from util import EventHandler, circle_collision, load_image
from bullet import EnemyBullet

class BossEnemy(Enemy):
    """Herda de Enemy (reaproveita pos/hp/destroy/etc.), mas tem sua própria
    máquina de estados: alterna entre se aproximar (BossApproachState) e
    "carregar" um ataque em círculo de balas (BossChargeState) sem parar,
    enquanto tiver vida."""
    def __init__(self, pos, player):
        super().__init__(pos, player, speed=.55, hp=50, contact_damage=2)
        self.radius = 38
        self.enraged = False
        self.contact_cooldown = 0
        self.state = BossApproachState(self)

    def update(self, dt):
        self.contact_cooldown = max(0, self.contact_cooldown-dt)
        # Ao chegar na metade da vida, fica "enfurecido": mais rápido e
        # solta mais balas por ataque (ver BossChargeState). Só acontece
        # uma vez (por isso o `not self.enraged` na condição).
        if not self.enraged and self.hp <= self.max_hp/2:
            self.enraged = True
            self.speed *= 1.55
            EventHandler().notify("BossEnraged", self)
        self.state.update(dt)

    def take_damage(self, amount):
        self.hp -= amount
        if self.hp <= 0:
            self.destroy()
        else:
            # Diferente do Enemy comum, tomar dano NÃO interrompe o estado
            # do boss (nada de mudar pra um "atordoado"). No começo ele
            # também atordoava — só que o atordoamento reiniciava a cada
            # tiro, e como o jogador atira mais rápido do que o atordoamento
            # durava, o boss ficava travado pra sempre e nunca atacava de
            # volta enquanto estava sendo baleado. Por isso aqui só avisamos
            # que ele foi atingido (pro som/feedback), e ele continua se
            # aproximando ou carregando normalmente.
            EventHandler().notify("EnemyHit", self)

    def destroy(self):
        EventHandler().notify("BossKilled", self)
        super().destroy()

class BossApproachState(EnemyState):
    sprite = None
    def __init__(self, enemy):
        super().__init__(enemy)
        self.timer = 165   # frames até passar pro estado de ataque (165/60 ≈ 2.75s)
    def update(self, dt):
        d = self.E.player.pos - self.E.pos
        if d.length_squared():
            self.E.pos += d.normalize() * self.E.speed * dt
        # contact_cooldown evita que o dano por toque seja aplicado em TODO
        # frame enquanto o boss estiver encostado no jogador — só a cada 45
        # frames (0.75s), senão a vida ia derreter instantaneamente.
        if self.E.contact_cooldown <= 0 and circle_collision(self.E.pos,self.E.radius,self.E.player.pos,self.E.player.radius):
            self.E.player.take_damage(self.E.contact_damage)
            self.E.contact_cooldown = 45
        self.timer -= dt
        if self.timer <= 0:
            self.E.change_state(BossChargeState)

class BossChargeState(EnemyState):
    """Estado de ataque: depois de "carregar" por um tempo, dispara um
    anel de balas em todas as direções ao mesmo tempo (padrão bullet-hell
    bem simples) e volta a se aproximar."""
    sprite = None
    def __init__(self, enemy):
        super().__init__(enemy)
        self.timer = 55
    def update(self, dt):
        self.timer -= dt
        if self.timer <= 0:
            # Enfurecido, solta mais balas (16 em vez de 10) — distribuídas
            # em ângulos igualmente espaçados ao redor do boss (360/count).
            count = 16 if self.E.enraged else 10
            for i in range(count):
                EventHandler().notify("SpawnObj", EnemyBullet(self.E.pos, i*360/count, 4.5))
            self.E.change_state(BossApproachState)

def load_boss_assets():
    BossApproachState.sprite = load_image("Enemies/enemyBlack5.png", (82, 82))
    BossChargeState.sprite = load_image("Enemies/enemyBlack4.png", (82, 82))
