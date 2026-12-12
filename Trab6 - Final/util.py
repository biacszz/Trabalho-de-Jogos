# apoio: caminho dos assets, fonte, barramento de eventos e clamp

import os
import pygame

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

def asset_path(name):
    # com o BASE_DIR dá pra rodar o main.py de qualquer pasta
    return os.path.join(BASE_DIR, "assets", name)

def load_font(name, size):
    try:
        return pygame.font.Font(asset_path(name), size)
    except (pygame.error, FileNotFoundError, OSError):
        return pygame.font.Font(None, int(size * 1.4))

class EventHandler:
    # barramento de eventos (observer): quem dispara não sabe quem escuta.
    # singleton pelo __new__, então todo arquivo fala no mesmo barramento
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

def clamp(value, minimum, maximum):
    return max(minimum, min(maximum, value))
