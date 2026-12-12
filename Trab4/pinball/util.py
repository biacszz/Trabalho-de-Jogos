# apoio: carregar imagem, som e fonte, caminho dos assets e eventos

import os
import pygame

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

def asset_path(name):
    # com o BASE_DIR dá pra rodar o main.py de qualquer pasta
    return os.path.join(BASE_DIR, "assets", name)

def load_image(name, size=None):
    # copio pra uma Surface 32-bit SRCALPHA por causa do bug de alpha no wayland
    raw = pygame.image.load(asset_path(name)).convert_alpha()
    img = pygame.Surface(raw.get_size(), pygame.SRCALPHA, 32)
    img.blit(raw, (0, 0))
    if size:
        img = pygame.transform.smoothscale(img, size)
    return img

def load_sound(name):
    # sem mixer ou sem arquivo devolve None e o jogo fica mudo
    if not pygame.mixer.get_init():
        return None
    try:
        return pygame.mixer.Sound(asset_path(name))
    except (pygame.error, FileNotFoundError):
        return None

def load_font(name, size):
    # se a fonte da kenney não carregar uso a padrão do pygame
    try:
        return pygame.font.Font(asset_path(name), size)
    except (pygame.error, FileNotFoundError, OSError):
        return pygame.font.Font(None, int(size * 1.3))

_additive_cache = {}

def additive(name, size, color, strength=1.0):
    # partícula branca tingida: passo o alpha pro rgb sobre preto e multiplico
    # pela cor, pra colar com BLEND_RGB_ADD. fica em cache
    key = (name, size, color, strength)
    if key not in _additive_cache:
        img = load_image(name, (size, size))
        surf = pygame.Surface((size, size))
        surf.fill((0, 0, 0))
        surf.blit(img, (0, 0))
        surf.fill(tuple(min(255, int(c * strength)) for c in color), special_flags=pygame.BLEND_RGB_MULT)
        _additive_cache[key] = surf
    return _additive_cache[key]

def blit_additive(screen, surf, center):
    screen.blit(surf, surf.get_rect(center=(int(center[0]), int(center[1]))), special_flags=pygame.BLEND_RGB_ADD)

SUPERSAMPLE = 3
_neon_cache = {}

def smooth_surface(size, draw, color=(0, 0, 0)):
    # desenha em 3x e reduz com smoothscale, que dá antialiasing. o fundo
    # transparente já tem a cor certa pra não escurecer as bordas
    w, h = size
    big = pygame.Surface((w * SUPERSAMPLE, h * SUPERSAMPLE), pygame.SRCALPHA)
    big.fill((*color, 0))
    draw(big, SUPERSAMPLE)
    return pygame.transform.smoothscale(big, (w, h))

def blur(surf, factor=4):
    # borrão barato: reduz e amplia de volta
    w, h = surf.get_size()
    small = pygame.transform.smoothscale(surf, (max(1, w // factor), max(1, h // factor)))
    return pygame.transform.smoothscale(small, (w, h))

def neon_surface(points, color, width=3, glow=10, closed=False, glow_alpha=90, core=True):
    # neon em duas camadas: brilho borrado (degradê, não degrau) e linha-base
    # desenhada em 3x pra ficar lisa
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    margin = width + glow * 2 + 4
    left, top = int(min(xs)) - margin, int(min(ys)) - margin
    size = (int(max(xs)) - left + margin + 1, int(max(ys)) - top + margin + 1)
    pts = [(x - left, y - top) for x, y in points]
    surf = pygame.Surface(size, pygame.SRCALPHA)
    surf.fill((*color, 0))
    if glow > 0 and glow_alpha > 0:
        g = pygame.Surface(size, pygame.SRCALPHA)
        g.fill((*color, 0))
        pygame.draw.lines(g, (*color, glow_alpha), closed, pts, width + glow)
        for p in pts:
            pygame.draw.circle(g, (*color, glow_alpha), p, (width + glow) / 2)
        surf.blit(blur(g), (0, 0))

    def base(s, k):
        big_pts = [(x * k, y * k) for x, y in pts]
        pygame.draw.lines(s, (*color, 255), closed, big_pts, width * k)
        # os círculos nos vértices deixam a espessura igual nas quinas
        for p in big_pts:
            pygame.draw.circle(s, (*color, 255), p, width * k / 2)
        if core:
            # um fio mais claro no meio, que é o que dá cara de tubo de neon
            light = tuple(min(255, c + (255 - c) * 2 // 3) for c in color)
            pygame.draw.lines(s, (*light, 255), closed, big_pts, max(1, width * k // 3))
    surf.blit(smooth_surface(size, base, color), (0, 0))
    return surf, (left, top)

def neon_lines(screen, color, points, closed=False, width=3, glow=10, core=True, glow_alpha=90, cache=False):
    # cache=True pras peças paradas: a mesma linha não é refeita todo frame
    if cache:
        key = (tuple((round(x, 1), round(y, 1)) for x, y in points), color, width, glow, closed, glow_alpha, core)
        if key not in _neon_cache:
            _neon_cache[key] = neon_surface(points, color, width, glow, closed, glow_alpha, core)
        surf, pos = _neon_cache[key]
    else:
        surf, pos = neon_surface(points, color, width, glow, closed, glow_alpha, core)
    screen.blit(surf, pos)

def render_spaced(font, text, color, spacing=3):
    # o pygame não tem espaçamento entre letras, então renderizo letra por letra
    letters = [font.render(ch, True, color) for ch in text]
    width = sum(l.get_width() for l in letters) + spacing * (len(letters) - 1)
    surf = pygame.Surface((max(1, width), font.get_height()), pygame.SRCALPHA)
    x = 0
    for l in letters:
        surf.blit(l, (x, 0))
        x += l.get_width() + spacing
    return surf

class EventHandler:
    # barramento de eventos (observer): quem dispara não sabe quem escuta.
    # singleton pelo __new__
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance.observers = {}
        return cls._instance

    def subscribe(self, event_type, callback):
        self.observers.setdefault(event_type, [])
        if callback not in self.observers[event_type]:
            self.observers[event_type].append(callback)

    def unsubscribe(self, event_type, callback):
        if event_type in self.observers and callback in self.observers[event_type]:
            self.observers[event_type].remove(callback)

    def notify(self, event_type, data=None):
        # itero numa cópia porque um callback pode se desinscrever no meio
        for callback in list(self.observers.get(event_type, [])):
            callback(data)
