
import pygame
from util import EventHandler, load_sound

class SoundBank:
    """Só guarda os sons já carregados, indexados por um nome curto — assim
    o resto do código pede bank.play("hit") em vez de saber o caminho do
    arquivo .ogg de cada efeito."""
    def __init__(self):
        self.sounds = {name: load_sound(path) for name,path in {
            "shoot":"Bonus/sfx_laser1.ogg",
            "hit":"Bonus/sfx_zap.ogg",
            "death":"Bonus/sfx_twoTone.ogg",
            "hurt":"Bonus/sfx_shieldDown.ogg",
            "gameover":"Bonus/sfx_lose.ogg",
            "powerup":"Bonus/sfx_shieldUp.ogg",
            "boss":"Bonus/sfx_twoTone.ogg",
            "burst":"Bonus/sfx_laser2.ogg",
        }.items()}
    def play(self, name):
        sound=self.sounds.get(name)
        # Se o som não carregou (arquivo faltando, mixer sem inicializar,
        # etc.), load_sound já devolve None — então só toca se existir.
        if sound: sound.play()

def register_sounds():
    # Se o mixer de áudio não conseguir inicializar (sem placa de som
    # disponível, por exemplo), desiste silenciosamente em vez de travar o
    # jogo — ele só fica sem som.
    try:
        if not pygame.mixer.get_init():
            pygame.mixer.init()
    except pygame.error:
        return
    bank=SoundBank()
    bus=EventHandler()
    # Aqui é só uma lista de "quando esse evento acontecer, toca esse som" —
    # nenhum outro arquivo do jogo precisa saber que sounds.py existe, eles
    # só disparam os eventos normalmente (EventHandler().notify(...)).
    bus.subscribe("PlayerShot", lambda _: bank.play("shoot"))
    bus.subscribe("EnemyHit", lambda _: bank.play("hit"))
    bus.subscribe("EnemyKilled", lambda _: bank.play("death"))
    bus.subscribe("PlayerDamaged", lambda _: bank.play("hurt"))
    bus.subscribe("PlayerDied", lambda _: bank.play("gameover"))
    bus.subscribe("PowerupCollected", lambda _: bank.play("powerup"))
    bus.subscribe("BossSpawned", lambda _: bank.play("boss"))
    bus.subscribe("BossEnraged", lambda _: bank.play("boss"))
    bus.subscribe("PlayerBurst", lambda _: bank.play("burst"))
