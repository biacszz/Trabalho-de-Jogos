import pygame
pygame.init()
pygame.font.init()
from util import EventHandler, load_font, additive, blit_additive, render_spaced
from palette import DEEP_SPACE, DARK_NEBULA, NEBULA_PURPLE, STARLIGHT, COSMIC_PINK, SOLAR_GOLD, STAR_WHITE, mix
from ball import Ball
from flipper import Flipper
from table import build_table, build_background, StarSensor, TABLE_W, TABLE_H
from effects import ScorePopup, FlashRing, StarBurst
from sounds import register_sounds

WIDTH, HEIGHT = 840, 800     # mesa de 560 à esquerda + HUD de 280 à direita
FPS = 60
# sub-passos por frame: a 24 px/frame a bola atravessava parede fina. com 8
# ela anda no máximo 3 px por vez, menos que o raio
SUBSTEPS = 8
BALLS_PER_GAME = 3
MIN_LAUNCH, MAX_LAUNCH = 17, 23   # px/frame do plunger. abaixo de 17 a bola não chega no arco do topo
CHARGE_TIME = 50                  # frames segurando espaço pra carga cheia (≈ 0.8s)
MAX_MULTIPLIER = 5
BALL_START = (526, 766)           # em cima do plunger, dentro da canaleta
DRAIN_Y = TABLE_H + 20            # passou daqui, perdeu a bola

screen = pygame.display.set_mode((WIDTH, HEIGHT))
# desenho tudo num canvas 24-bit e só no fim colo na tela, porque no wayland
# o sprite transparente vira buraco preto
canvas = pygame.Surface((WIDTH, HEIGHT), 0, 24)
pygame.display.set_caption("STARFALL")
clock = pygame.time.Clock()

TITLE = load_font("kenvector_future.ttf", 22)
BIG = load_font("kenvector_future.ttf", 34)
FONT = load_font("kenvector_future.ttf", 18)
POP = load_font("kenvector_future.ttf", 14)
SMALL = load_font("kenvector_future_thin.ttf", 13)
LABEL = load_font("kenvector_future_thin.ttf", 11)
DIM = mix(STAR_WHITE, NEBULA_PURPLE, 0.45)      # cor dos rótulos do HUD

register_sounds()
bus = EventHandler()

# imagens só depois do set_mode, o convert_alpha precisa da tela criada
background = build_background()
hud_star_on = StarSensor.make_image(True, 28)
hud_star_off = StarSensor.make_image(False, 28)

def new_table():
    # recrio tudo a cada partida. antes o reset só zerava pontos e estrelas, e
    # o star core começava a partida seguinte com a carga da anterior
    global table, flippers, plunger, solids, sensors
    table = build_table()
    # pivô logo abaixo da ponta da inlane pra bola rolar direto pro flipper.
    # mais pro lado formava um vale onde a bola ficava presa
    flippers = [Flipper((181, 702), "left"), Flipper((363, 702), "right")]
    plunger = table["plunger"]
    # sólidos refletem a bola (polígono/círculo), sensores só reagem (máscara)
    solids = table["walls"] + table["slings"] + table["bumpers"] + [table["asteroid"], plunger, table["gate"]]
    sensors = table["stars"] + table["boosts"]

new_table()
effects = []

ball = Ball(BALL_START)
score = 0
high_score = 0
balls_left = BALLS_PER_GAME
multiplier = 1
game_over = False
charging = False        # espaço tá sendo segurado?

def panel(surface, rect, alpha=215, radius=12):
    # caixinhas do HUD
    p = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(p, (*DARK_NEBULA, alpha), p.get_rect(), border_radius=radius)
    pygame.draw.rect(p, (*NEBULA_PURPLE, 110), p.get_rect(), 1, border_radius=radius)
    surface.blit(p, rect.topleft)

# ---------------------------------------------------------
# reações aos eventos
# ---------------------------------------------------------

def add_points(info, color=STAR_WHITE):
    # aplica o multiplicador e solta o "+N" onde pontuou
    global score
    points = info["points"] * multiplier
    score += points
    effects.append(ScorePopup(info["pos"], f"+{points}", color, POP))

def bumper_hit(info):
    add_points(info, info["color"])
    effects.append(FlashRing(info["pos"], info["radius"], info["color"]))

def star_collected(info):
    # com as 3 acesas sobe o multiplicador e apaga todas pra recomeçar
    global multiplier
    add_points(info, COSMIC_PINK)
    effects.append(StarBurst(info["pos"], COSMIC_PINK))
    stars = table["stars"]
    if all(s.lit for s in stars):
        for s in stars:
            s.lit = False
        if multiplier < MAX_MULTIPLIER:
            multiplier += 1
            bus.notify("MultiplierUp", multiplier)
            effects.append(ScorePopup((272, 200), "MULTIPLIER UP", SOLAR_GOLD, FONT, life=70))
        else:
            effects.append(ScorePopup((272, 200), "MAX MULTIPLIER", SOLAR_GOLD, FONT, life=70))

def ball_lost(_):
    global balls_left, multiplier, game_over, high_score, ball, charging
    balls_left -= 1
    multiplier = 1          # o multiplicador vale só pra bola atual
    # se o espaço tava apertado quando a bola caiu, a carga ia pra próxima
    charging = False
    plunger.set_charge(0)
    if balls_left <= 0:
        game_over = True
        high_score = max(high_score, score)
        bus.notify("GameOver", score)
    else:
        ball = Ball(BALL_START)

def core_overload(info):
    # bônus do star core
    global score
    points = info["points"] * multiplier
    score += points
    effects.append(ScorePopup(info["pos"] + (0, -40), "CORE OVERLOAD", SOLAR_GOLD, FONT, life=70))
    effects.append(ScorePopup(info["pos"] + (0, -14), f"+{points}", SOLAR_GOLD, FONT, life=70))
    effects.append(FlashRing(info["pos"], 50, SOLAR_GOLD, life=30))
    effects.append(StarBurst(info["pos"], SOLAR_GOLD, life=34))

def remove_effect(e):
    if e in effects: effects.remove(e)

# cada evento ligado à função que reage a ele (observer, ver util.py)
for ev, fn in [
    ("BumperHit", bumper_hit),
    ("SlingshotHit", lambda info: add_points(info, info["color"])),
    ("AsteroidHit", lambda info: add_points(info, COSMIC_PINK)),
    ("CoreOverload", core_overload),
    ("Boost", lambda info: add_points(info, STARLIGHT)),
    ("StarCollected", star_collected),
    ("BallLost", ball_lost),
    ("DestroyEffect", remove_effect),
]: bus.subscribe(ev, fn)

def reset():
    # nova partida (R no game over)
    global ball, score, balls_left, multiplier, game_over, charging
    new_table()
    ball = Ball(BALL_START)
    score = 0; balls_left = BALLS_PER_GAME; multiplier = 1
    game_over = False; charging = False
    effects.clear()

def launch():
    # soltou o espaço: lança com velocidade proporcional à carga
    if plunger.holds(ball):
        ball.vel.y = -(MIN_LAUNCH + (MAX_LAUNCH - MIN_LAUNCH) * plunger.charge)
        bus.notify("BallLaunched", plunger.charge)
    plunger.set_charge(0)

# ---------------------------------------------------------
# loop: entrada, física, desenho
# ---------------------------------------------------------

def input_events():
    global charging
    for e in pygame.event.get():
        if e.type == pygame.QUIT: return False
        if e.type == pygame.KEYDOWN:
            if e.key == pygame.K_r and game_over: reset()
            # só carrega com a bola em cima do plunger
            elif e.key == pygame.K_SPACE and not game_over and plunger.holds(ball): charging = True
        if e.type == pygame.KEYUP and e.key == pygame.K_SPACE and charging:
            charging = False
            launch()
    # get_pressed porque o flipper fica levantado enquanto segura a tecla
    keys = pygame.key.get_pressed()
    flippers[0].pressed = not game_over and (keys[pygame.K_LEFT] or keys[pygame.K_a] or keys[pygame.K_z])
    flippers[1].pressed = not game_over and (keys[pygame.K_RIGHT] or keys[pygame.K_d] or keys[pygame.K_m])
    if charging:
        plunger.set_charge(min(1, plunger.charge + 1 / CHARGE_TIME))
    return True

def collisions():
    # sólidos primeiro (mexem na bola), sensores depois (só olham)
    for s in solids:
        s.resolve(ball)
    for f in flippers:
        f.resolve(ball)
    for s in sensors:
        s.check(ball)

def physics():
    dt = 1 / SUBSTEPS
    for _ in range(SUBSTEPS):
        for f in flippers:
            f.step(dt)
        ball.step(dt)
        collisions()
    ball.update(1)
    for o in solids + sensors + effects[:]:   # cópia porque os efeitos se removem durante o loop
        o.update(1)
    if ball.pos.y > DRAIN_Y:
        bus.notify("BallLost", ball)

def draw_world():
    canvas.blit(background, (0, 0))
    for o in sensors + table["slings"] + [table["asteroid"]] + table["bumpers"] + [plunger, table["gate"]]:
        o.draw(canvas)
    for f in flippers:
        f.draw(canvas)
    if not game_over:
        ball.draw(canvas)
    for e in effects:
        e.draw(canvas)

def draw_hud():
    x, w = TABLE_W + 16, WIDTH - TABLE_W - 32
    pygame.draw.rect(canvas, DEEP_SPACE, (TABLE_W, 0, WIDTH - TABLE_W, HEIGHT))
    pygame.draw.line(canvas, mix(DEEP_SPACE, NEBULA_PURPLE, 0.4), (TABLE_W, 0), (TABLE_W, HEIGHT))

    # placar
    panel(canvas, pygame.Rect(x, 16, w, 150))
    canvas.blit(TITLE.render("STARFALL", True, STAR_WHITE), (x + 16, 30))
    canvas.blit(render_spaced(LABEL, "PINBALL", COSMIC_PINK, 4), (x + 17, 60))
    for label, value, y in (("SCORE", score, 90), ("HIGH", max(high_score, score), 116)):
        canvas.blit(render_spaced(LABEL, label, DIM, 2), (x + 16, y + 5))
        text = FONT.render(f"{value:07d}", True, STAR_WHITE)
        # alinhado pela direita
        canvas.blit(text, (x + w - 16 - text.get_width(), y))
    canvas.blit(render_spaced(LABEL, "BALLS", DIM, 2), (x + 16, 146))
    for i in range(BALLS_PER_GAME):
        cx = x + w - 24 - (BALLS_PER_GAME - 1 - i) * 22
        if i < balls_left:
            blit_additive(canvas, additive("glow.png", 30, STARLIGHT, 0.4), (cx, 150))
            canvas.blit(Ball.sprite, (cx - 9, 141))
        else:
            pygame.draw.circle(canvas, mix(DARK_NEBULA, NEBULA_PURPLE, 0.6), (cx, 150), 8, 1)

    # multiplicador + estrelas acesas
    panel(canvas, pygame.Rect(x, 182, w, 112))
    canvas.blit(render_spaced(LABEL, "MULTIPLIER", DIM, 2), (x + 16, 200))
    mult = BIG.render(f"×{multiplier}", True, SOLAR_GOLD)
    mx = x + w - 16 - mult.get_width()
    blit_additive(canvas, additive("glow.png", 80, SOLAR_GOLD, 0.35), (mx + mult.get_width() // 2, 213))
    canvas.blit(mult, (mx, 196))
    canvas.blit(render_spaced(LABEL, "STARS", DIM, 2), (x + 16, 258))
    for i, s in enumerate(table["stars"]):
        canvas.blit(hud_star_on if s.lit else hud_star_off, (x + w - 100 + i * 30, 248))

    # plunger
    panel(canvas, pygame.Rect(x, 310, w, 92))
    canvas.blit(render_spaced(LABEL, "PLUNGER", DIM, 2), (x + 16, 328))
    pygame.draw.rect(canvas, DEEP_SPACE, (x + 16, 350, w - 32, 10), border_radius=5)
    if plunger.charge > 0:
        bar = pygame.Rect(x + 16, 350, (w - 32) * plunger.charge, 10)
        pygame.draw.rect(canvas, mix(STARLIGHT, COSMIC_PINK, plunger.charge), bar, border_radius=5)
    hint = "HOLD SPACE TO LAUNCH" if plunger.holds(ball) and not game_over else "BALL IN PLAY"
    canvas.blit(SMALL.render(hint, True, mix(STAR_WHITE, STARLIGHT, 0.3)), (x + 16, 374))

    # controles
    panel(canvas, pygame.Rect(x, 418, w, 168))
    canvas.blit(render_spaced(LABEL, "CONTROLS", DIM, 2), (x + 16, 436))
    for i, (key, action) in enumerate((("A / LEFT / Z", "LEFT FLIP"), ("D / RIGHT / M", "RIGHT FLIP"),
                                        ("SPACE", "LAUNCH"), ("R", "RESTART"))):
        y = 464 + i * 28
        canvas.blit(SMALL.render(key, True, STAR_WHITE), (x + 16, y))
        a = SMALL.render(action, True, DIM)
        canvas.blit(a, (x + w - 16 - a.get_width(), y))

    if game_over:
        # escurece só a mesa e mostra o resumo da partida
        overlay = pygame.Surface((TABLE_W, HEIGHT), pygame.SRCALPHA)
        overlay.fill((*DEEP_SPACE, 190))
        canvas.blit(overlay, (0, 0))
        box = pygame.Rect(TABLE_W / 2 - 200, HEIGHT / 2 - 100, 400, 200)
        panel(canvas, box, alpha=240, radius=18)
        txt = BIG.render("GAME OVER", True, COSMIC_PINK)
        canvas.blit(txt, txt.get_rect(center=(box.centerx, box.centery - 45)))
        sub = FONT.render(f"SCORE  {score:07d}", True, STAR_WHITE)
        canvas.blit(sub, sub.get_rect(center=(box.centerx, box.centery + 5)))
        hint = render_spaced(LABEL, "PRESS R TO PLAY AGAIN", DIM, 2)
        canvas.blit(hint, hint.get_rect(center=(box.centerx, box.centery + 45)))

running = True
while running:
    running = input_events()
    if not running: break
    if not game_over:
        physics()
    else:
        for e in effects[:]: e.update(1)
    draw_world()
    draw_hud()
    screen.blit(canvas, (0, 0))   # o único blit que toca a tela de verdade
    pygame.display.flip()
    clock.tick(FPS)

pygame.quit()
