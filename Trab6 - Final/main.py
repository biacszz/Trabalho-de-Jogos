import sys
import random
import pygame

from util import EventHandler, load_font
from world import generate, RESOURCES
from pathfinding import plan, Replay, Route
from explorer import Explorer
from renderer import TerrainArt, Pieces, CELL, INK, ALERT, PAPER, IDLE, resource_icon
from ui import (Fonts, Sidebar, BG, INTRO, draw_dijkstra, noise_surface, draw_grid, draw_card,
                draw_keybar, draw_intro, pixel_icon)
from effects import FloatText, Dust, Sparkle
from sounds import register_sounds

WIDTH, HEIGHT = 1280, 744                 # a faixa de comandos fica nos 48 px de baixo
FPS = 60
MAP = pygame.Rect(16, 24, 960, 672)       # 30 x 21 células de 32 px
REPLAY_SPEED = 6                          # fechamentos do dijkstra por frame

pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Expedição")
# como nos outros trabalhos, só o blit final toca a janela
canvas = pygame.Surface((WIDTH, HEIGHT), 0, 24)
clock = pygame.time.Clock()

fonts = Fonts(load_font)
COST_FONT = load_font("JosefinSans-SemiBold.ttf", 13)
FLOAT_FONT = load_font("JosefinSans-SemiBold.ttf", 17)
BASE_LABEL = fonts.key.render("base", True, INK)
sidebar = Sidebar(fonts)
pieces = Pieces()
INTRO_ART = {
    "resources": {k: pygame.transform.scale(resource_icon(k), (36, 36)) for k in RESOURCES},
    "sprite": pieces.sheet[IDLE],
    "tent": pixel_icon("tent", 5),
    "energy": pixel_icon("energy", 3),
}
register_sounds()
bus = EventHandler()

# ---------------------------------------------------------
# estado do jogo
# ---------------------------------------------------------

world = art = explorer = None
route = short = search = replay = None
goal = None
route_state = None        # "safe", "risky", "short" ou "blocked"
state = "play"            # "intro", "play", "over" ou "complete"
intro_page = 0
over_reason = None
show_dijkstra = False     # F1
noise_field = None        # F2: None, 0 altitude, 1 umidade, 2 classificação
show_grid = False         # G
effects = []
total = 0

def new_map(seed=None):
    global world, art, total
    if seed is None:
        seed = random.randrange(1_000_000)
    world = generate(seed)
    art = TerrainArt(world)
    total = len(world.resources)
    start_expedition()

def restart():
    # mesma seed, então o mapa e os recursos voltam iguais
    new_map(world.seed)

def start_expedition():
    global explorer, state, over_reason, effects
    explorer = Explorer(world)
    state, over_reason = "play", None
    effects = []
    clear_plan()

def clear_plan():
    global route, short, search, replay, goal, route_state
    route = short = search = replay = goal = route_state = None

def plan_to(cell):
    global route, short, search, replay, goal, route_state
    clear_plan()
    goal = cell
    if cell == explorer.cell:
        goal = None
        return
    route, search = plan(world, explorer.cell, cell)
    # a mesma busca com peso 1 dá a rota de menos passos, para comparar. no
    # empate de passos fica a mais barata
    short, _ = plan(world, explorer.cell, cell, weight=lambda c: 1, tie=world.cost)
    if show_dijkstra:
        replay = Replay(search)
    if route is None:
        route_state = "blocked"
        return
    back = world.return_cost(cell)
    if route.runs_out_at(explorer.energy) is not None:
        route_state = "short"
    elif route.arrival(explorer.energy) < back and cell != world.base:
        route_state = "risky"
    else:
        route_state = "safe"
    bus.notify("Planned", {"safe": route_state == "safe"})

def confirm():
    # a busca saiu da célula antiga, então o replay do F1 sai junto com a rota
    if state == "play" and route and explorer.follow(route):
        clear_plan()

# ---------------------------------------------------------
# reações aos eventos
# ---------------------------------------------------------

def cell_pixel(cell):
    return pieces.cell_center(MAP.topleft, cell)

def on_step(info):
    x, y = cell_pixel(info["cell"])
    effects.append(Dust((x - 4, y + 10), (120, 104, 80)))

def on_collected(info):
    x, y = cell_pixel(info["cell"])
    effects.append(Sparkle((x, y - 6), PAPER))
    effects.append(FloatText((x, y - 40), RESOURCES[info["kind"]], FLOAT_FONT, (86, 122, 70), 1.2))

def on_deposited(info):
    x, y = cell_pixel(info["cell"])
    effects.append(Sparkle((x, y - 10), (232, 176, 75), 0.9))
    effects.append(FloatText((x, y - 46), "+%d na base" % info["count"], FLOAT_FONT, INK, 1.4))

def on_exhausted(info):
    global state, over_reason
    state, over_reason = "over", info["reason"]

def remove_effect(effect):
    if effect in effects:
        effects.remove(effect)

for event, callback in (("Step", on_step), ("Collected", on_collected), ("Deposited", on_deposited),
                        ("Exhausted", on_exhausted), ("DestroyEffect", remove_effect)):
    bus.subscribe(event, callback)

# ---------------------------------------------------------
# entrada e atualização
# ---------------------------------------------------------

def mouse_cell():
    mx, my = pygame.mouse.get_pos()
    if not MAP.collidepoint(mx, my):
        return None
    return (mx - MAP.x) // CELL, (my - MAP.y) // CELL

def intro_input(e):
    # →, enter ou clique avançam a aba, ← volta e esc pula o tutorial
    global intro_page, state
    forward = (e.type == pygame.MOUSEBUTTONDOWN and e.button == 1) or (
        e.type == pygame.KEYDOWN and e.key in (pygame.K_RIGHT, pygame.K_RETURN, pygame.K_KP_ENTER))
    if forward:
        intro_page += 1
    elif e.type == pygame.KEYDOWN and e.key == pygame.K_LEFT:
        intro_page = max(0, intro_page - 1)
    if (e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE) or intro_page >= len(INTRO):
        state, intro_page = "play", 0

def input_events():
    global show_dijkstra, noise_field, show_grid, replay
    for e in pygame.event.get():
        if e.type == pygame.QUIT:
            return False
        if state == "intro":
            intro_input(e)
            continue
        # com o F2 o jogo fica parado: é só para olhar o ruído
        inspecting = noise_field is not None
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1 and state == "play" and not explorer.walking and not inspecting:
            cell = mouse_cell()
            if cell is not None:
                if cell == goal and route:
                    confirm()
                else:
                    plan_to(cell)
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 3:
            clear_plan()
        if e.type != pygame.KEYDOWN:
            continue
        if e.key == pygame.K_r:
            new_map()
        elif e.key == pygame.K_F1:
            show_dijkstra = not show_dijkstra
            if show_dijkstra:
                noise_field = None
                if search:
                    replay = Replay(search)
        elif e.key == pygame.K_F2:
            noise_field = None if inspecting else 0
            if noise_field is not None:
                show_dijkstra, replay = False, None
        elif e.key == pygame.K_TAB and noise_field is not None:
            noise_field = (noise_field + 1) % 3
        elif e.key == pygame.K_g:
            show_grid = not show_grid
        elif e.key == pygame.K_SPACE and replay:
            replay.finish()
        elif state != "play":
            if e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                restart()
        elif inspecting:
            continue
        elif e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            confirm()
        elif e.key == pygame.K_ESCAPE:
            if explorer.walking:
                explorer.stop()
            clear_plan()
        elif e.key == pygame.K_b and not explorer.walking:
            plan_to(world.base)
    return True

def update(dt):
    global state
    if state == "intro":
        return
    if noise_field is None:
        explorer.update(dt)
    if replay and show_dijkstra:
        replay.advance(REPLAY_SPEED)
    for effect in effects[:]:
        effect.update(dt)
    if state == "play" and not world.resources and not explorer.bag and explorer.cell == world.base and not explorer.walking:
        state = "complete"

# ---------------------------------------------------------
# desenho
# ---------------------------------------------------------

def draw_world(t):
    canvas.fill(BG)
    frame = MAP.inflate(8, 8)
    pygame.draw.rect(canvas, PAPER, frame)
    pygame.draw.rect(canvas, INK, frame, 2)
    canvas.set_clip(MAP)
    if noise_field is None:
        art.draw(canvas, MAP.topleft, t)
    else:
        canvas.blit(noise_surface(world, noise_field), MAP.topleft)
    if show_grid:
        draw_grid(canvas, MAP.topleft, world)
    hover = mouse_cell()
    if noise_field in (0, 1):
        # campo puro: só o ruído e o cursor, nada de jogo por cima
        if hover:
            pieces.draw_hover(canvas, MAP.topleft, hover, (232, 96, 70))
        canvas.set_clip(None)
        return
    if show_dijkstra and replay:
        draw_dijkstra(canvas, MAP.topleft, world, replay, COST_FONT, route, short)
    pieces.draw_resources(canvas, MAP.topleft, world.resources, t)
    pieces.draw_label(canvas, MAP.topleft, world.base, BASE_LABEL)
    if hover and state == "play" and not explorer.walking:
        pieces.draw_hover(canvas, MAP.topleft, hover)
    if explorer.walking:
        # o trecho que falta continua no mapa enquanto ele anda
        rest = Route(world, explorer.route.cells[explorer.index:])
        if rest.steps:
            pieces.draw_route(canvas, MAP.topleft, rest, INK, None, t)
    elif route and not (show_dijkstra and replay and not replay.done):
        color = INK if route_state == "safe" else ALERT
        stop = route.runs_out_at(explorer.energy) if route_state == "short" else None
        pieces.draw_route(canvas, MAP.topleft, route, color, stop, t)
    elif route_state == "blocked" and goal:
        x, y = cell_pixel(goal)
        pygame.draw.line(canvas, ALERT, (x - 6, y - 6), (x + 6, y + 6), 3)
        pygame.draw.line(canvas, ALERT, (x - 6, y + 6), (x + 6, y - 6), 3)
    pieces.draw_explorer(canvas, MAP.topleft, explorer)
    for effect in effects:
        effect.draw(canvas)
    canvas.set_clip(None)

def hud_info():
    hover = mouse_cell()
    info = {
        "seed": world.seed, "energy": explorer.energy, "bag": explorer.bag,
        "deposited": explorer.deposited, "total": total,
        "walked": explorer.walked, "spent": explorer.spent, "remaining": explorer.remaining(),
        "walking": explorer.walking, "route": route, "short": short, "route_state": route_state,
        "back": world.return_cost(goal) if route and goal else None,
        "hover": hover, "replay": replay if show_dijkstra else None, "grid": show_grid,
        "noise_field": noise_field or 0,
        "mode_panel": "perlin" if noise_field is not None else "dijkstra" if show_dijkstra else None,
    }
    if hover:
        info["hover_terrain"] = world.at(hover)
        info["hover_noise"] = (world.altitude[hover[1]][hover[0]], world.moisture[hover[1]][hover[0]])
    return info

def keybar_keys():
    keys = [("Clique", "destino", False), ("Enter", "ir", False), ("Esc", "cancelar", False),
            ("B", "base", False), ("R", "novo mapa", False), ("G", "grade", show_grid),
            ("F1", "dijkstra", show_dijkstra), ("F2", "perlin", noise_field is not None)]
    if noise_field is not None:
        keys.append(("Tab", "campo", False))
    elif show_dijkstra and replay and not replay.done:
        keys.append(("Espaço", "pular busca", False))
    return keys

def draw_hud():
    sidebar.draw(canvas, hud_info())
    draw_keybar(canvas, fonts, keybar_keys(), WIDTH // 2, MAP.bottom + 25)
    if state == "over":
        why = ("a energia acabou no caminho" if over_reason == "energy"
               else "não sobrou energia para voltar à base")
        # o enter refaz o mapa pela seed, então os achados guardados não ficam
        draw_card(canvas, fonts, MAP.center, "A expedição terminou",
                  [why, "os achados da mochila se perderam",
                   "chegaram %d de %d achados à base" % (explorer.deposited, total)],
                  (("Enter", "recomeçar do zero"), ("R", "novo mapa")))
    elif state == "complete":
        draw_card(canvas, fonts, MAP.center, "Mapa explorado",
                  ["todos os %d achados estão na base" % total,
                   "%d passos, %d de energia gasta" % (explorer.walked, explorer.spent)],
                  (("Enter", "recomeçar do zero"), ("R", "novo mapa")))
    elif state == "intro":
        draw_intro(canvas, fonts, MAP.center, intro_page, total, INTRO_ART)

if __name__ == "__main__":
    new_map(int(sys.argv[1]) if len(sys.argv) > 1 else None)
    state = "intro"
    t = 0.0
    while input_events():
        dt = clock.tick(FPS) / 1000
        t += dt
        update(dt)
        draw_world(t)
        draw_hud()
        screen.blit(canvas, (0, 0))
        pygame.display.flip()
    pygame.quit()
