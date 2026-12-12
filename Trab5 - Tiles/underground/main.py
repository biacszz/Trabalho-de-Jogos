import pygame

from util import EventHandler, load_font, clamp
from autotile import BEDROCK, CASE_COLORS, DIRT, EMPTY, ORES, STRATA, TILE, TileMap, stratum_for_row
from art import tone
from background import Background, build_sky
from props import Props
from world import MAP_H, MAP_W, SHAFT_X, SKY_ROWS, generate
from miner import Miner
from effects import DirtBurst, Sparkle
from sounds import register_sounds

WIDTH, HEIGHT = 960, 640
WORLD_VIEW = pygame.Rect(0, 0, WIDTH, HEIGHT)
FPS = 60
CAMERA_EASE = 0.15
INK = (244, 239, 255)
MUTED = (189, 181, 218)
ACCENT = (186, 165, 240)

pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Underground")
# desenho tudo num canvas de 24 bits e só no fim colo na janela, porque em
# alguns drivers o sprite transparente vira buraco preto
canvas = pygame.Surface((WIDTH, HEIGHT), 0, 24)
scene = canvas.subsurface(WORLD_VIEW)
clock = pygame.time.Clock()

DEPTH = load_font("Rajdhani-Bold.ttf", 25)
INSPECTOR_TITLE = load_font("Rajdhani-Bold.ttf", 21)
SECTION_TITLE = load_font("Rajdhani-Bold.ttf", 18)
COUNT = load_font("Rajdhani-SemiBold.ttf", 18)
LEGEND = load_font("Rajdhani-SemiBold.ttf", 16)
DEBUG_FONT = load_font("Rajdhani-SemiBold.ttf", 14)
SECONDARY = load_font("Rajdhani-Medium.ttf", 15)

register_sounds()
bus = EventHandler()

# ---------------------------------------------------------
# cenário de fundo, gerado uma vez só
# ---------------------------------------------------------

def build_light(radius):
    # máscara da lanterna: opaca fora do círculo e cada vez mais
    # transparente pro centro, pra luz sumir aos poucos na sombra
    light = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
    light.fill((0, 0, 0, 255))
    for r in range(radius, 0, -2):
        alpha = round(60 * (r / radius) ** 2)
        pygame.draw.circle(light, (0, 0, 0, alpha), (radius, radius), r)
    return light

background = Background((MAP_W * TILE, MAP_H * TILE), WORLD_VIEW.size, seed=7)
sky = build_sky(WIDTH, SKY_ROWS * TILE + 8)
light = build_light(220)
darkness = pygame.Surface(WORLD_VIEW.size, pygame.SRCALPHA)

# ---------------------------------------------------------
# estado do jogo
# ---------------------------------------------------------

tilemap = miner = props = None
camera = pygame.Vector2()
effects = []
inventory = {}
debug = False            # F1 mostra a grade, as colisões e libera a edição manual
aim = 0                  # pra onde a picareta mira: 0 frente, 1 baixo, -1 cima

def reset():
    global tilemap, miner, props, effects, inventory, aim
    cells, spawn = generate()
    tilemap = TileMap(cells)
    miner = Miner(spawn)
    props = Props(tilemap, SKY_ROWS, SHAFT_X, seed=7)
    camera.update(camera_target())
    effects = []
    inventory = dict.fromkeys(ORES, 0)
    aim = 0

def camera_target():
    # centro no minerador sem deixar a câmera sair do mapa
    r = miner.rect
    view_w, view_h = WORLD_VIEW.size
    return pygame.Vector2(clamp(r.centerx - view_w / 2, 0, tilemap.w * TILE - view_w),
                          clamp(r.centery - view_h / 2, 0, tilemap.h * TILE - view_h))

# ---------------------------------------------------------
# reações aos eventos
# ---------------------------------------------------------

def on_dig(info):
    pal = STRATA[stratum_for_row(info["cell"][1])][1]
    base = pal["base"]
    colors = [base, tone(base, -14), tone(base, 22)]
    if info["value"] in ORES:
        colors.append(ORES[info["value"]][1])
    effects.append(DirtBurst(info["pos"], colors))

def on_ore_collected(info):
    ore = info["value"]
    inventory[ore] += 1
    effects.append(Sparkle(info["pos"], ORES[ore][1]))

def remove_effect(effect):
    if effect in effects:
        effects.remove(effect)

for event, callback in (("Dig", on_dig), ("OreCollected", on_ore_collected), ("DestroyEffect", remove_effect)):
    bus.subscribe(event, callback)

# ---------------------------------------------------------
# entrada e atualização
# ---------------------------------------------------------

def mouse_cell(pos):
    # célula sob o mouse, ou None se ele estiver em cima de algum painel
    if not WORLD_VIEW.collidepoint(pos) or any(rect.collidepoint(pos) for rect in HUD_PANELS):
        return None
    if debug and INSPECTOR.collidepoint(pos):
        return None
    mx, my = pos
    return (mx - WORLD_VIEW.x + int(camera.x)) // TILE, (my - WORLD_VIEW.y + int(camera.y)) // TILE

def edit_terrain(pos, button):
    cell = mouse_cell(pos)
    if cell is None:
        return
    if button == 1:
        tilemap.set_cell(*cell, EMPTY)
    elif button == 3 and not tilemap.solid(*cell) and cell not in miner.cells_touching(miner.x, miner.y):
        tilemap.set_cell(*cell, DIRT)

def input_events():
    global debug, aim
    jump = False
    dig = False
    for e in pygame.event.get():
        if e.type == pygame.QUIT:
            return None
        if e.type == pygame.KEYDOWN:
            if e.key == pygame.K_F1:
                debug = not debug
            elif e.key == pygame.K_r:
                reset()
            elif e.key == pygame.K_SPACE:
                jump = True
            elif e.key == pygame.K_e:
                dig = True
        elif e.type == pygame.MOUSEBUTTONDOWN and debug:
            edit_terrain(e.pos, e.button)
    keys = pygame.key.get_pressed()
    move = keys[pygame.K_d] - keys[pygame.K_a]
    aim = 1 if keys[pygame.K_s] else -1 if keys[pygame.K_w] else 0
    # segurando E a picareta bate no ritmo do SWING_TIME
    if dig or keys[pygame.K_e]:
        miner.dig(tilemap, aim)
    return move, jump

def update(move, jump):
    miner.update(tilemap, move, jump)
    camera.update(camera.lerp(camera_target(), CAMERA_EASE))
    for effect in effects[:]:     # cópia, porque o efeito se remove da lista quando acaba
        effect.update(1)

# ---------------------------------------------------------
# desenho
# ---------------------------------------------------------

def draw_world():
    cam = (int(camera.x), int(camera.y))
    background.draw(scene, cam)
    if cam[1] < sky.get_height():
        scene.blit(sky, (0, -cam[1]))

    props.draw(scene, cam, pygame.time.get_ticks() / 1000)
    tilemap.draw(scene, cam)
    props.draw_glow(scene, cam)
    miner.draw(scene, cam)
    for effect in effects:
        effect.draw(scene, cam)

    # escurece com a profundidade e a lanterna abre um círculo na cabeça.
    # o BLEND_RGBA_MIN fica com o menor alpha entre a sombra e a máscara
    depth = miner.rect.centery // TILE - SKY_ROWS
    alpha = int(clamp(depth * 2, 0, 48))
    if alpha > 0 and not debug:
        darkness.fill((0, 0, 0, alpha))
        r = miner.rect
        darkness.blit(light, light.get_rect(center=(r.centerx - cam[0], r.top + 8 - cam[1])),
                      special_flags=pygame.BLEND_RGBA_MIN)
        scene.blit(darkness, (0, 0))

    if debug:
        tilemap.draw_debug(scene, cam, DEBUG_FONT, HUD_PANELS + (INSPECTOR,))
        miner.draw_debug(scene, cam, aim)
        cell = mouse_cell(pygame.mouse.get_pos())
        if cell is not None:
            cx, cy = cell
            color = MUTED if tilemap.get(cx, cy) == BEDROCK else ACCENT
            pygame.draw.rect(scene, color, (cx * TILE - cam[0], cy * TILE - cam[1], TILE, TILE), 2)

# ---------------------------------------------------------
# interface sobre o cenário
# ---------------------------------------------------------

HUD_MARGIN = 16
PANEL_COLOR = (11, 16, 32)
KEY_HEIGHT = 22
ORE_STEP = 52

DEPTH_PANEL = pygame.Rect(WIDTH - HUD_MARGIN - 96, HUD_MARGIN, 96, 56)
INVENTORY_PANEL = pygame.Rect(0, 0, len(ORES) * ORE_STEP + 20, 38)
INVENTORY_PANEL.midbottom = (WIDTH // 2, HEIGHT - HUD_MARGIN - KEY_HEIGHT - 10)
INSPECTOR = pygame.Rect(HUD_MARGIN, HUD_MARGIN, 256, 318)

CONTROLS = (
    ("A/D", "andar"),
    ("Espaço", "pular"),
    ("E", "cavar"),
    ("W+E", "cima"),
    ("S+E", "baixo"),
    ("R", "novo mapa"),
    ("F1", "debug"),
)
CASE_LABELS = (("C", "Cheio"), ("H", "Borda horizontal"), ("V", "Borda vertical"),
               ("E", "Canto externo"), ("I", "Canto interno"))


def panel(rect, alpha=210):
    art = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(art, (*PANEL_COLOR, alpha), art.get_rect(), border_radius=7)
    return art


def text(surface, font, msg, color, pos, anchor="topleft"):
    img = font.render(msg, True, color)
    surface.blit(img, img.get_rect(**{anchor: pos}))


def key_width(label):
    return max(20, SECONDARY.size(label)[0] + 10)


def keycap(surface, label, pos, active=False):
    rect = pygame.Rect(pos, (key_width(label), KEY_HEIGHT))
    color = (66, 58, 111) if active else (32, 39, 59)
    pygame.draw.rect(surface, color, rect, border_radius=4)
    text(surface, SECONDARY, label, INK, rect.center, "center")
    return rect.right


def build_controls(active):
    gap = 14
    label_gap = 5
    widths = [key_width(key) + label_gap + SECONDARY.size(label)[0] for key, label in CONTROLS]
    art = pygame.Surface((sum(widths) + gap * (len(widths) - 1) + 1, KEY_HEIGHT), pygame.SRCALPHA)
    x = 0
    y = KEY_HEIGHT // 2
    for (key, label), width in zip(CONTROLS, widths):
        label_x = keycap(art, key, (x, 0), active and key == "F1") + label_gap
        text(art, SECONDARY, label, PANEL_COLOR, (label_x + 1, y + 1), "midleft")
        text(art, SECONDARY, label, INK, (label_x, y), "midleft")
        x += width + gap
    return art


depth_panel = panel(DEPTH_PANEL)
inventory_panel = panel(INVENTORY_PANEL)
inspector_panel = panel(INSPECTOR, alpha=220)
controls = (build_controls(False), build_controls(True))
CONTROLS_RECT = controls[0].get_rect(midbottom=(WIDTH // 2, HEIGHT - HUD_MARGIN))
HUD_PANELS = (DEPTH_PANEL, INVENTORY_PANEL, CONTROLS_RECT)


def draw_status():
    canvas.blit(depth_panel, DEPTH_PANEL)
    row = miner.rect.bottom // TILE
    depth = max(0, row - SKY_ROWS)
    stratum = STRATA[stratum_for_row(row)][1]["name"]
    x, y = DEPTH_PANEL.midtop
    text(canvas, DEPTH, f"{depth} m", INK, (x, y + 19), "center")
    text(canvas, SECONDARY, stratum, MUTED, (x, y + 42), "center")


def draw_inventory():
    art = inventory_panel.copy()
    y = art.get_height() // 2
    for i, ore in enumerate(ORES):
        x = 10 + i * ORE_STEP
        icon = tilemap.ore_icons[ore]
        art.blit(icon, icon.get_rect(midleft=(x, y)))
        text(art, COUNT, str(inventory[ore]), INK, (x + icon.get_width() + 2, y), "midleft")

    # fica transparente quando o minerador passa por trás
    miner_on_screen = miner.rect.move(-int(camera.x), -int(camera.y))
    if INVENTORY_PANEL.colliderect(miner_on_screen):
        art.set_alpha(96)
    canvas.blit(art, INVENTORY_PANEL)


def draw_inspector():
    canvas.blit(inspector_panel, INSPECTOR)
    x, y = INSPECTOR.x + 16, INSPECTOR.y
    right = INSPECTOR.right - 16
    text(canvas, INSPECTOR_TITLE, "Inspetor de autotile", INK, (x, y + 24), "midleft")
    text(canvas, SECONDARY, "Quadrantes 8-4-4", MUTED, (x, y + 47), "midleft")
    for i, (case, name) in enumerate(CASE_LABELS):
        row = y + 74 + i * 23
        text(canvas, LEGEND, case, CASE_COLORS[case], (x + 6, row), "center")
        text(canvas, LEGEND, name, INK, (x + 26, row), "midleft")
    text(canvas, SECONDARY, "Célula vazia · sem letras", MUTED, (x, y + 192), "midleft")
    text(canvas, SECTION_TITLE, "Edição do terreno", INK, (x, y + 223), "midleft")
    for row, label, action in ((249, "Clique esquerdo", "Remover"), (272, "Clique direito", "Preencher")):
        text(canvas, SECONDARY, label, INK, (x, y + row), "midleft")
        text(canvas, LEGEND, action, ACCENT, (right, y + row), "midright")
    text(canvas, SECONDARY, "Até 9 tiles recalculados por edição", MUTED, (x, y + 298), "midleft")


def draw_hud():
    draw_status()
    draw_inventory()
    canvas.blit(controls[debug], CONTROLS_RECT)
    if debug:
        draw_inspector()


if __name__ == "__main__":
    reset()
    while (inputs := input_events()) is not None:
        update(*inputs)
        draw_world()
        draw_hud()
        screen.blit(canvas, (0, 0))
        pygame.display.flip()
        clock.tick(FPS)
    pygame.quit()
