# o minerador anda, pula, cai e cava. a colisão é contra a grade lógica
# (TileMap.solid), não contra o desenho: o autotile é só visual, quem decide
# onde dá pra andar são os números da grade

import pygame
from util import EventHandler, asset_path
from autotile import TILE, EMPTY, ORES

GRAVITY = 0.45        # px/frame²
MAX_FALL = 11         # px/frame, menor que um tile (32) pra nunca atravessar o chão
WALK_SPEED = 2.4      # px/frame
JUMP_SPEED = 7.8      # px/frame pra cima, sobe uns 64 px: dá pra subir 1 degrau, 2 não
HITBOX = (20, 42)     # px, cabe num túnel de 1 tile de largura e 2 de altura
SWING_TIME = 18       # frames entre uma picaretada e outra (0.3s)
SPRITE_HEIGHT = 48
SPRITESHEET = asset_path("spritesheet_miner.png")

def build_frames():
    sheet = pygame.image.load(SPRITESHEET)
    width, height = sheet.get_width() // 2, sheet.get_height() // 2
    # o pivô de cada quadro marca onde fica o corpo na folha. alinho por ele
    # pra picareta esticada não empurrar o minerador pra fora da hitbox
    poses = ((0, 0, 334), (1, 0, 272), (0, 1, 347), (1, 1, 214))
    scale = SPRITE_HEIGHT / sheet.subsurface((0, 0, width, height)).get_bounding_rect(128).height
    frames = []
    for col, row, pivot in poses:
        pose = sheet.subsurface((col * width, row * height, width, height))
        bounds = pose.get_bounding_rect(128)
        size = (round(bounds.width * scale), round(bounds.height * scale))
        frame = pygame.Surface((80, SPRITE_HEIGHT), pygame.SRCALPHA)
        pixels = pygame.transform.scale(pose.subsurface(bounds), size)
        frame.blit(pixels, (frame.get_width() // 2 + round((bounds.left - pivot) * scale),
                            SPRITE_HEIGHT - size[1]))
        frames.append(frame)
    idle, walk_a, walk_b, strike = frames
    return [idle, walk_a, idle, walk_b, idle, strike, strike, idle]

class Miner:
    frames = None   # carrego uma vez só e todos os mineradores usam

    def __init__(self, spawn):
        if Miner.frames is None:
            Miner.frames = build_frames()
        self.x = spawn[0] - HITBOX[0] / 2      # canto de cima à esquerda da hitbox
        self.y = spawn[1]
        self.vx = self.vy = 0.0
        self.on_ground = False
        self.facing = 1                        # 1 direita, -1 esquerda
        self.swing = 0                         # frames que faltam do golpe
        self.walked = 0.0                      # distância andada, escolhe o quadro de andar

    @property
    def rect(self):
        return pygame.Rect(round(self.x), round(self.y), *HITBOX)

    def cells_touching(self, x, y):
        # células da grade que a hitbox encosta na posição (x, y)
        x0, x1 = int(x // TILE), int((x + HITBOX[0] - 0.001) // TILE)
        y0, y1 = int(y // TILE), int((y + HITBOX[1] - 0.001) // TILE)
        return [(cx, cy) for cy in range(y0, y1 + 1) for cx in range(x0, x1 + 1)]

    def blocked(self, tilemap, x, y):
        return any(tilemap.solid(cx, cy) for cx, cy in self.cells_touching(x, y))

    def update(self, tilemap, move, jump):
        # move é -1, 0 ou 1 (A/D) e jump diz se apertou pra pular neste frame
        if move:
            self.facing = move
        self.vx = move * WALK_SPEED
        if jump and self.on_ground:
            self.vy = -JUMP_SPEED
        self.vy = min(self.vy + GRAVITY, MAX_FALL)

        # resolvo um eixo de cada vez: primeiro x, depois y. assim encostar
        # na parede não trava a queda e cair no chão não empurra pro lado
        self.x += self.vx
        if self.blocked(tilemap, self.x, self.y):
            if self.vx > 0:   # encosta no lado esquerdo do tile da direita
                self.x = (int((self.x + HITBOX[0]) // TILE)) * TILE - HITBOX[0]
            elif self.vx < 0:  # encosta no lado direito do tile da esquerda
                self.x = (int(self.x // TILE) + 1) * TILE
            self.vx = 0
        else:
            self.walked += abs(self.vx)

        self.y += self.vy
        self.on_ground = False
        if self.blocked(tilemap, self.x, self.y):
            if self.vy > 0:   # pousou em cima do tile de baixo
                self.y = (int((self.y + HITBOX[1]) // TILE)) * TILE - HITBOX[1]
                self.on_ground = True
            elif self.vy < 0:  # bateu a cabeça
                self.y = (int(self.y // TILE) + 1) * TILE
            self.vy = 0

        if self.swing > 0:
            self.swing -= 1

    def dig_targets(self, aim):
        # a picareta acerta a fileira logo depois das células que a hitbox
        # ocupa: a coluna da frente (aim 0), a linha de baixo (1) ou a de cima
        # (-1), do tamanho do corpo. antes eu mirava o pixel colado na borda e,
        # sem encostar, ele caía na célula vazia do próprio minerador. o
        # alcance vai até 31 px e não atravessa bloco
        r = self.rect
        if aim == 0:
            col = (r.right - 1) // TILE + 1 if self.facing > 0 else r.left // TILE - 1
            return [(col, cy) for cy in range(r.top // TILE, (r.bottom - 1) // TILE + 1)]
        row = (r.bottom - 1) // TILE + 1 if aim > 0 else r.top // TILE - 1
        return [(cx, row) for cx in range(r.left // TILE, (r.right - 1) // TILE + 1)]

    def dig(self, tilemap, aim):
        # devolve quantos blocos quebrou. a rocha-mãe e o que fica fora do
        # mapa o set_cell já recusa
        if self.swing > 0:
            return 0
        self.swing = SWING_TIME
        broken = 0
        for cx, cy in self.dig_targets(aim):
            value = tilemap.get(cx, cy)
            if value != EMPTY and tilemap.set_cell(cx, cy, EMPTY):
                broken += 1
                center = (cx * TILE + TILE // 2, cy * TILE + TILE // 2)
                info = {"pos": center, "cell": (cx, cy), "value": value}
                EventHandler().notify("Dig", info)
                if value in ORES:
                    EventHandler().notify("OreCollected", info)
        return broken

    def current_frame(self):
        if self.swing > 0:
            # golpe nos 2 primeiros terços do swing e idle no último, que é a volta
            progress = 1 - self.swing / SWING_TIME
            return self.frames[5 + min(2, int(progress * 3))]
        if self.on_ground and self.vx != 0:
            return self.frames[1 + int(self.walked / 8) % 4]
        if not self.on_ground:
            return self.frames[2]
        return self.frames[0]

    def draw(self, screen, camera):
        img = self.current_frame()
        if self.facing < 0:
            img = pygame.transform.flip(img, True, False)
        r = self.rect
        screen.blit(img, img.get_rect(midbottom=(r.centerx - camera[0], r.bottom - camera[1])))

    def draw_debug(self, screen, camera, aim):
        # hitbox em verde e, em amarelo, as células que a próxima picaretada acerta
        r = self.rect.move(-camera[0], -camera[1])
        pygame.draw.rect(screen, (125, 255, 154), r, 1)
        for cx, cy in self.dig_targets(aim):
            pygame.draw.rect(screen, (255, 210, 94), (cx * TILE - camera[0], cy * TILE - camera[1], TILE, TILE), 2)
