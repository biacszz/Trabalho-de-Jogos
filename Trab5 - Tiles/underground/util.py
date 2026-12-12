# apoio pro jogo inteiro: caminho dos assets, fontes, o barramento de
# eventos e o clamp.

import os
import pygame

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

def asset_path(name):
    # parto da pasta deste arquivo pra o main.py rodar de qualquer lugar
    return os.path.join(BASE_DIR, "assets", name)

def load_font(name, size):
    # se a fonte não carregar, uso a padrão do pygame
    try:
        return pygame.font.Font(asset_path(name), size)
    except (pygame.error, FileNotFoundError, OSError):
        return pygame.font.Font(None, int(size * 1.6))

class EventHandler:
    # barramento de eventos (observer). quem dispara só chama notify e não
    # precisa saber quem reage: quando o minerador acha um minério, o main.py
    # conta no inventário e o sounds.py toca o som. é singleton (o __new__
    # devolve sempre a mesma instância), então todo arquivo fala no mesmo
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
        # percorro uma cópia pra um callback poder se desinscrever no meio
        for callback in list(self.observers.get(event_type, [])):
            callback(data)

def clamp(value, minimum, maximum):
    return max(minimum, min(maximum, value))
