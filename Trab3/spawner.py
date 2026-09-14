
import random
from enemy import Enemy, ShooterEnemy
from meteor import Meteor
from util import EventHandler

class EnemySpawner:
    """Decide QUANDO e O QUÊ spawnar, sem se importar em desenhar ou
    atualizar nada — só dispara "SpawnObj" e quem escuta (main.py) que
    coloca o objeto na lista de verdade.
    """
    def __init__(self, player, width, height, count_fn):
        self.player, self.width, self.height = player, width, height
        # count_fn é uma função (não um número) — assim o spawner sempre
        # consulta a contagem ATUAL de inimigos vivos, em vez de guardar um
        # valor que ficaria desatualizado (living_hostiles, lá no main.py).
        self.count_fn = count_fn
        self.timer = 100
        self.elapsed = 0

    def update(self, dt):
        self.elapsed += dt
        self.timer -= dt
        # O intervalo entre spawns vai diminuindo com o tempo (jogo fica
        # mais difícil aos poucos), mas nunca menor que 42 frames — sem
        # esse piso, depois de muito tempo de jogo ele tentaria spawnar
        # praticamente todo frame.
        interval = max(42, 105 - self.elapsed/85)
        if self.timer <= 0:
            self.timer = interval
            # Só spawna se ainda não tiver "muito" inimigo vivo na tela —
            # evita virar uma bagunça impossível de jogar.
            if self.count_fn() < 13:
                self.spawn()

    def spawn(self):
        # Nasce sempre um pouco fora da tela (55px), num dos 4 lados
        # sorteados, e numa posição aleatória ao longo daquele lado.
        side = random.choice(("top","bottom","left","right"))
        if side == "top": pos=(random.uniform(20,self.width-20),-55)
        elif side == "bottom": pos=(random.uniform(20,self.width-20),self.height+55)
        elif side == "left": pos=(-55,random.uniform(20,self.height-20))
        else: pos=(self.width+55,random.uniform(20,self.height-20))

        # A chance de cada tipo cresce com o tempo (self.elapsed), até um
        # teto (min(.38, ...) / min(.32, ...)) — assim o jogo vai ficando
        # mais puxado aos poucos em vez de já começar difícil.
        # Meteors make the space-shooter identity explicit.
        if random.random() < min(.38, .18 + self.elapsed/9000):
            # Velocidade fixa calculada na hora do spawn, apontando pro
            # jogador NAQUELE instante — o meteoro não persegue depois, só
            # segue reto (ver DriftingState em meteor.py).
            velocity = (self.player.pos - pos).normalize()
            EventHandler().notify("SpawnObj", Meteor(pos, self.player, random.choice(("large","medium")), velocity))
        elif random.random() < min(.32, .10 + self.elapsed/7000):
            EventHandler().notify("SpawnObj", ShooterEnemy(pos, self.player))
        else:
            EventHandler().notify("SpawnObj", Enemy(pos, self.player))
