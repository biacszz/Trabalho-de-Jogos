import random
import pygame
pygame.init()
pygame.font.init()
from util import EventHandler, load_image, circle_collision
from player import Player
from enemy import load_enemy_assets, ShooterEnemy, Enemy
from meteor import Meteor
from boss import load_boss_assets, BossEnemy
from bullet import Bullet
from powerup import Powerup
from spawner import EnemySpawner
from sounds import register_sounds
from effects import BurstEffect

WIDTH, HEIGHT = 960, 720
FPS = 60
screen = pygame.display.set_mode((WIDTH, HEIGHT))

# Em vez de desenhar direto na `screen`, tudo é desenhado primeiro nesse
# `canvas`, colado na tela inteiro só no fim do frame. Motivo: em alguns
# drivers de vídeo (ex.: Wayland) a `screen` já vem com alpha por pixel, e
# nesse caso blitar um sprite transparente nela vira um buraco preto do
# tamanho do sprite (o alpha é sobrescrito, não misturado). Um Surface de
# 24 bits (abaixo) não tem como ter alpha, então o bug nem acontece nele.
canvas = pygame.Surface((WIDTH, HEIGHT), 0, 24)

# Os sprites de inimigo/boss só podem ser carregados DEPOIS que a
# tela existe (pygame.display.set_mode acima) — código de imagem que roda
# antes disso pode não conseguir preparar o canal alpha direito.
load_enemy_assets()
load_boss_assets()

pygame.display.set_caption("STARFALL // Space Survivor")
clock = pygame.time.Clock()

try:
    FONT = pygame.font.Font("assets/Bonus/kenvector_future.ttf", 18)
    SMALL = pygame.font.Font("assets/Bonus/kenvector_future_thin.ttf", 14)
    TITLE = pygame.font.Font("assets/Bonus/kenvector_future.ttf", 38)
except:
    # Se a fonte customizada não carregar por algum motivo, cai pra fonte
    # padrão do sistema em vez de travar o jogo.
    FONT, SMALL, TITLE = pygame.font.Font(None,20), pygame.font.Font(None,16), pygame.font.Font(None,42)

register_sounds()
bus=EventHandler()
objects=[]           # todos os objetos "vivos" do jogo: jogador, inimigos, balas, etc.
score=0
game_over=False
boss_alive=False
boss_timer=1800       # frames até o próximo boss aparecer (1800 frames / 60 FPS = 30s)
wave=1
elapsed=0             # contador de frames desde o início da partida
shake=0                # (não usado ainda — deixado pra um possível efeito de câmera tremendo)

# Fundo com estrelas: um "tile" (ladrilho) de imagem é repetido até cobrir
# a tela inteira, uma única vez no início — bem mais barato do que redesenhar
# o fundo pixel a pixel a cada frame.
background=pygame.Surface((WIDTH,HEIGHT), 0, 24)
try:
    tile=load_image("Backgrounds/darkPurple.png",(256,256))
    for y in range(0,HEIGHT,256):
        for x in range(0,WIDTH,256): background.blit(tile,(x,y))
except pygame.error:
    background.fill((8,8,20))
# As estrelas "soltas" (pontinhos que se movem) ficam numa lista separada:
# (x, y, tamanho, fase). A fase é só um deslocamento aleatório no tempo pra
# elas não piscarem todas sincronizadas.
stars=[(random.randrange(WIDTH),random.randrange(HEIGHT),random.choice((1,1,1,2)),random.randrange(60)) for _ in range(95)]

def panel(surface, rect, alpha=185, radius=12, border=True):
    # Desenha aquelas caixinhas escuras semi-transparentes do HUD (o painel
    # de vida, o de arma, etc.). Cria uma Surface separada com SRCALPHA só
    # pra esse retângulo, desenha nela, e cola no destino — assim dá pra
    # controlar a transparência (alpha) sem afetar o resto da tela.
    p=pygame.Surface(rect.size,pygame.SRCALPHA)
    pygame.draw.rect(p,(7,10,25,alpha),p.get_rect(),border_radius=radius)
    if border: pygame.draw.rect(p,(100,150,220,80),p.get_rect(),2,border_radius=radius)
    surface.blit(p,rect.topleft)

def make_player():
    return Player((WIDTH/2,HEIGHT/2))

player=make_player()
objects=[player]

def living_hostiles():
    # Quantos inimigos/meteoros estão vivos agora — usado pelo spawner pra
    # decidir se pode soltar mais um ou se já está "lotado".
    return sum(isinstance(o,(Enemy,Meteor)) for o in objects)

def add_obj(o):
    if o not in objects: objects.append(o)
def remove_obj(o):
    if o in objects: objects.remove(o)

def enemy_killed(enemy):
    # Reage ao evento "EnemyKilled", disparado por qualquer inimigo (comum,
    # meteoro ou boss) quando morre. Cada tipo dá uma pontuação diferente.
    global score
    if isinstance(enemy,BossEnemy):
        score += 100
        # O boss sempre solta um item de cura — diferente dos inimigos
        # comuns, que têm só uma chance aleatória de dropar algo.
        bus.notify("SpawnObj",Powerup(enemy.pos,"heal"))
    elif isinstance(enemy,Meteor):
        score += 25
    else:
        score += 10
        if random.random()<.22:
            bus.notify("SpawnObj",Powerup(enemy.pos))

def meteor_destroyed(meteor):
    # Meteoros grandes se partem em dois médios quando destruídos — a
    # criação desses novos meteoros é disparada aqui, reagindo ao evento
    # "MeteorDestroyed" (que é diferente de "EnemyKilled": esse último só
    # dispara quando o JOGADOR mata o meteoro, não quando ele simplesmente
    # sai da tela — ver despawn em meteor.py).
    if meteor.size=="large":
        for side in (-1,1):
            direction=(meteor.player.pos-meteor.pos)
            if direction.length_squared(): direction=direction.normalize().rotate(side*45)
            bus.notify("SpawnObj",Meteor(meteor.pos,meteor.player,"medium",direction))

def boss_killed(_):
    global boss_alive,boss_timer
    boss_alive=False
    boss_timer=1800
def player_died(_):
    global game_over
    game_over=True
def player_burst(info):
    # Reage ao "PlayerBurst" (jogador apertou espaço): mostra o anel de
    # onda de choque e atordoa (stun) todo inimigo/meteoro dentro do raio.
    bus.notify("SpawnObj",BurstEffect(info["pos"],info["radius"]))
    for o in list(objects):
        if isinstance(o,(Enemy,Meteor)) and o.pos.distance_to(info["pos"])<info["radius"]:
            o.stun()

# Aqui é onde tudo se conecta: cada evento (string) é ligado à função que
# deve reagir a ele. É o padrão Observer/Pub-Sub (ver EventHandler em
# util.py) — quem dispara o evento (ex.: o boss ao morrer) não precisa saber
# que é o main.py que vai somar pontos ou tocar som.
for ev,fn in [
    ("SpawnObj",add_obj),("DestroyObj",remove_obj),("EnemyKilled",enemy_killed),
    ("MeteorDestroyed",meteor_destroyed),("BossKilled",boss_killed),
    ("PlayerDied",player_died),("PlayerBurst",player_burst)
]: bus.subscribe(ev,fn)

spawner=EnemySpawner(player,WIDTH,HEIGHT,living_hostiles)

def spawn_boss():
    global boss_alive
    # Escolhe um lado aleatório da tela e posiciona o boss um pouco fora
    # dela (65px), pra ele "entrar em cena" em vez de simplesmente aparecer.
    side=random.choice(("top","bottom","left","right"))
    pos={"top":(WIDTH/2,-65),"bottom":(WIDTH/2,HEIGHT+65),
         "left":(-65,HEIGHT/2),"right":(WIDTH+65,HEIGHT/2)}[side]
    boss=BossEnemy(pos,player)
    bus.notify("SpawnObj",boss)
    bus.notify("BossSpawned",boss)
    boss_alive=True

def reset():
    # Reinicia a partida (chamado quando aperta R na tela de game over).
    global objects,score,game_over,boss_alive,boss_timer,wave,elapsed,player,spawner
    objects=[]
    player=make_player()
    objects.append(player)
    score=0; game_over=False; boss_alive=False; boss_timer=1800; wave=1; elapsed=0
    spawner=EnemySpawner(player,WIDTH,HEIGHT,living_hostiles)

def input_events():
    for e in pygame.event.get():
        if e.type==pygame.QUIT: return False
        if e.type==pygame.KEYDOWN:
            if e.key==pygame.K_r and game_over: reset()
            elif not game_over and e.key==pygame.K_SPACE: player.action_2()
        if e.type==pygame.MOUSEBUTTONDOWN and e.button==1 and not game_over: player.action_1()
    # Segurar o botão do mouse continua atirando (diferente do espaço, que
    # é "apertar" mesmo, tratado no KEYDOWN acima).
    if not game_over and pygame.mouse.get_pressed()[0]: player.action_1()
    return True

def collisions():
    # Checagem de colisão simples: bala de jogador vs. inimigo/meteoro,
    # bala de inimigo vs. jogador, e jogador vs. powerup. Tudo por distância
    # entre círculos (circle_collision, em util.py).
    bullets=[o for o in objects if isinstance(o,Bullet)]
    targets=[o for o in objects if isinstance(o,(Enemy,Meteor))]
    for b in bullets:
        if b.owner=="player":
            for target in targets:
                # "b in objects and target in objects" evita processar de
                # novo algo que já foi destruído nesse mesmo laço (ex.: duas
                # balas acertando o mesmo alvo no mesmo frame).
                if b in objects and target in objects and circle_collision(b.center,b.radius,target.pos,target.radius):
                    target.take_damage(1); b.destroy(); break
        elif b.owner=="enemy" and player in objects and circle_collision(b.center,b.radius,player.pos,player.radius):
            player.take_damage(1); b.destroy()
    for p in [o for o in objects if isinstance(o,Powerup)]:
        if circle_collision(p.pos,p.radius,player.pos,player.radius): p.collect()

def draw_world():
    # Desenha o cenário (fundo + estrelas) e todos os objetos, sempre
    # nessa ordem: fundo primeiro (embaixo de tudo), objetos depois, e o
    # jogador por último — assim ele nunca fica escondido atrás de um
    # inimigo desenhado em cima.
    canvas.blit(background,(0,0))
    t=pygame.time.get_ticks()/1000
    for x,y,s,phase in stars:
        # As estrelas "descem" a tela com velocidade um pouco diferente
        # conforme o tamanho (s) — dá uma sensação leve de profundidade
        # (paralaxe). O `% HEIGHT` faz elas reaparecerem no topo ao sumir
        # embaixo, um loop infinito sem precisar recriar nada.
        yy=(y+t*(5+s*2))%HEIGHT
        a=100+int(60*math.sin(t+phase))
        pygame.draw.circle(canvas,(140,160,210), (x,int(yy)),s)
    for o in objects:
        if o is not player: o.draw(canvas)
    player.draw(canvas)

def draw_hud():
    # HUD = a interface fixa por cima do jogo (placar, vida, arma, boss).
    # left_rect/right_rect guardam o retângulo de cada painel lateral pra
    # dar pra calcular o painel do boss (no meio) em função deles, em vez
    # de usar números fixos que só cabiam "por sorte" numa resolução — isso
    # é o que resolvia o HUD ficando apertado quando o boss aparecia.
    left_rect=pygame.Rect(14,14,235,118)
    right_rect=pygame.Rect(WIDTH-235,14,221,78)

    panel(canvas,left_rect)
    canvas.blit(FONT.render("STARFALL",True,(220,235,255)),(28,24))
    canvas.blit(SMALL.render(f"SCORE  {score:06d}",True,(180,205,235)),(28,57))
    canvas.blit(SMALL.render(f"WAVE   {wave:02d}",True,(180,205,235)),(28,79))
    hpw=150
    pygame.draw.rect(canvas,(40,30,45),(28,101,hpw,8),border_radius=4)      # trilho da barra de vida (vazio)
    pygame.draw.rect(canvas,(90,220,150),(28,101,hpw*max(0,player.hp/player.max_hp),8),border_radius=4)  # preenchimento proporcional ao HP
    hull_label=SMALL.render(f"HULL {player.hp}/{player.max_hp}",True,(210,225,235))
    # Alinha o texto pela direita usando a LARGURA REAL do texto renderizado
    # (get_width()), em vez de uma posição fixa em pixel — assim ele nunca
    # ultrapassa a borda do painel, não importa o valor do HP.
    canvas.blit(hull_label,(left_rect.right-12-hull_label.get_width(),96))

    panel(canvas,right_rect)
    weapon=player.weapon_state.name
    ready="READY" if player.burst_cooldown<=0 else f"{max(1,int(player.burst_cooldown/60))}s"
    canvas.blit(SMALL.render("WEAPON",True,(130,160,200)),(WIDTH-220,28))
    canvas.blit(FONT.render(weapon,True,(235,245,255)),(WIDTH-150,24))
    canvas.blit(SMALL.render(f"BURST [SPACE]  {ready}",True,(180,205,235)),(WIDTH-220,57))

    boss=next((o for o in objects if isinstance(o,BossEnemy)),None)
    if boss:
        # O painel do boss preenche exatamente o espaço entre os dois
        # painéis laterais, com uma margem igual dos dois lados — em vez de
        # um tamanho fixo que ficava quase colado no painel esquerdo.
        margin=16
        outer=pygame.Rect(left_rect.right+margin,12,
                           (right_rect.left-margin)-(left_rect.right+margin),58)
        panel(canvas,outer,alpha=205)
        x,y,w=outer.x+10,outer.y+6,outer.width-20
        pygame.draw.rect(canvas,(55,20,30),(x,y+20,w,10),border_radius=5)
        pygame.draw.rect(canvas,(220,55,70),(x,y+20,w*max(0,boss.hp/boss.max_hp),10),border_radius=5)
        label="BOSS // ENRAGED" if boss.enraged else "BOSS"
        canvas.blit(SMALL.render(label,True,(255,220,220)),(x,y))
    else:
        # Quando não tem boss na tela, mostra a contagem regressiva pro
        # próximo aparecer.
        secs=max(0,int(boss_timer/60))
        canvas.blit(SMALL.render(f"NEXT BOSS  {secs:02d}s",True,(170,190,220)),(WIDTH-130,102))

    if game_over:
        # Escurece a tela toda e mostra o resumo da partida.
        overlay=pygame.Surface((WIDTH,HEIGHT),pygame.SRCALPHA); overlay.fill((3,4,12,175)); canvas.blit(overlay,(0,0))
        panel(canvas,pygame.Rect(WIDTH/2-220,HEIGHT/2-100,440,200),alpha=235,radius=18)
        txt=TITLE.render("MISSION FAILED",True,(255,100,110))
        canvas.blit(txt,txt.get_rect(center=(WIDTH/2,HEIGHT/2-45)))
        sub=FONT.render(f"SCORE  {score:06d}",True,(220,230,245))
        canvas.blit(sub,sub.get_rect(center=(WIDTH/2,HEIGHT/2+5)))
        hint=SMALL.render("PRESS R TO REDEPLOY",True,(170,195,225))
        canvas.blit(hint,hint.get_rect(center=(WIDTH/2,HEIGHT/2+45)))

# math só é usado dentro de draw_world, por isso o import fica aqui embaixo
# em vez de lá no topo com os outros — puramente estilo dos autores originais.
import math
running=True
while running:
    running=input_events()
    if not running: break
    if not game_over:
        elapsed += 1
        wave=1+int(elapsed/1800)          # sobe uma "onda" a cada 1800 frames (30s) — só um número cosmético pro HUD
        for o in objects[:]: o.update(1)  # objects[:] = cópia da lista, pra dar pra remover objetos durante o loop sem quebrar a iteração
        spawner.update(1)
        collisions()
        if not boss_alive:
            boss_timer-=1
            if boss_timer<=0: spawn_boss()
    draw_world()
    draw_hud()
    screen.blit(canvas,(0,0))   # o único blit que toca a tela de verdade — tudo já opaco e pronto
    pygame.display.flip()
    clock.tick(FPS)

pygame.quit()
