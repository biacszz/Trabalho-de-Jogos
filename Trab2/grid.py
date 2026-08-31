import math      
import os        
import random    
import pygame

from abc import ABC, abstractmethod


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
KENNEY_DIR = os.path.join(BASE_DIR, "assets", "kenney_puzzle-pack-2", "PNG")

TILE_PATHS = {
    "vazia":       "Back tiles/BackTile_17.png",
    "fixa":        "Tiles grey/tileGrey_01.png",
    "peer":        "Tiles blue/tileBlue_01.png",
    "igual":       "Tiles blue/tileBlue_01.png",
    "selecionada": "Tiles yellow/tileYellow_01.png",
    "errada":      "Tiles red/tileRed_01.png",
    "completa":    "Tiles green/tileGreen_01.png",
}

# cache global das imagens já carregadas e redimensionadas. Sem isso, toda vez
# que uma célula precisasse do tile "vazia" eu ia ler o PNG do disco de novo e
# redimensionar de novo -- e são 81 células, 7 estados cada, então economiza
# bastante. Na prática cada imagem só é carregada de verdade uma única vez.
_tile_cache = {}


def _carrega_tile(caminho_relativo, size):
    # a chave do cache junta caminho + tamanho, porque em teoria o mesmo PNG
    # poderia ser pedido em tamanhos diferentes
    chave = (caminho_relativo, size)
    if chave not in _tile_cache:
        caminho = os.path.join(KENNEY_DIR, caminho_relativo)
        # convert_alpha() deixa o blit bem mais rápido, porque converte a
        # imagem pro mesmo formato de pixel que a tela usa
        imagem = pygame.image.load(caminho).convert_alpha()
        _tile_cache[chave] = pygame.transform.smoothscale(imagem, (size, size))
    return _tile_cache[chave]


def sprites_celula(size):
    """Carrega os tiles reais para cada estado da célula."""
    sprites = {estado: _carrega_tile(caminho, size) for estado, caminho in TILE_PATHS.items()}

    peer = sprites["peer"].copy()
    peer.set_alpha(140)   
    sprites["peer"] = peer

    igual = sprites["igual"].copy()
    igual.set_alpha(215)  
    sprites["igual"] = igual

    return sprites


def sprite_tabuleiro(largura, altura, cell_size, grid_size):
    """Fundo do tabuleiro, com as linhas grossas dos blocos 3x3."""
    # essa imagem é montada UMA vez só, quando o Grid nasce, e não a cada
    # frame -- desenhar retângulo e linha é barato, mas fazer isso 60 vezes
    # por segundo à toa não tem necessidade nenhuma
    cols, rows = grid_size
    s = pygame.Surface((largura, altura), pygame.SRCALPHA)  # SRCALPHA = essa superfície aceita transparência
    pygame.draw.rect(s, (236, 233, 226), s.get_rect(), border_radius=10)
    pygame.draw.rect(s, (60, 58, 54), s.get_rect(), width=4, border_radius=10)
    for i in range(1, cols):
        if i % 3 == 0:  # só a cada 3 colunas, que é onde o sudoku separa os blocos
            x = i * cell_size
            pygame.draw.line(s, (60, 58, 54), (x, 6), (x, altura - 6), 4)
    for j in range(1, rows):
        if j % 3 == 0:
            y = j * cell_size
            pygame.draw.line(s, (60, 58, 54), (6, y), (largura - 6, y), 4)
    return s


# ---------------------------------------------------------------------------
# Classe base de todo objeto do jogo. É abstrata (ABC) porque não faz sentido
# existir um "obj" solto na tela -- só as classes filhas (Cell, Grid) têm
# significado de verdade. O @abstractmethod lá embaixo obriga qualquer filha
# a escrever o próprio update().
# ---------------------------------------------------------------------------
class obj(ABC):
    def __init__(self, x, y, sprites):
        self.x = x
        self.y = y
        # sprites é sempre uma LISTA, mesmo quando só tem uma imagem dentro
        # (é o caso da Cell, que usa só o índice 0). isso deixa o draw() bem
        # genérico: ele desenha tudo que estiver na lista, sem precisar saber
        # quantos itens tem
        self.sprites = sprites

    def draw(self, screen):
        for s in self.sprites:
            screen.blit(s, (self.x, self.y))

    # abstractmethod = "toda classe filha É OBRIGADA a ter o próprio update".
    # aqui só deixo "pass" porque essa classe base nunca é usada sozinha
    @abstractmethod
    def update(self, dt):
        pass


class Cell(obj):
    """Uma célula do sudoku. self.sprites[0] guarda o frame (tile) atual."""

    def __init__(self, x, y, sprites, grid_size, size=54, row=0, col=0, font=None):
        # "sprites" aqui na verdade é o DICIONÁRIO com os 7 estados possíveis
        # (vazia, fixa, peer, igual, selecionada, errada, completa), e não
        # uma lista de imagens. eu guardo ele em self.frames pra poder trocar
        # de tile depois, e mando pro __init__ do obj só a imagem inicial
        # (vazia), dentro de uma lista de 1 item -- é o formato que o obj espera
        self.frames = sprites
        super().__init__(x, y, [sprites["vazia"]])
        self.grid_size = grid_size
        self.size = size
        self.row = row
        self.col = col
        self.font = font

        self.value = 0                   # 0 = célula vazia
        self.solucao = 0                 # valor certo dessa célula, guardado pra conferir o palpite
        self.fixa = False                # True = veio pronta no puzzle, jogador não pode mudar
        self.selecionada = False         # True = é a célula que o jogador clicou/moveu agora
        self.peer = False                # True = está na mesma linha, coluna ou bloco 3x3 da selecionada
        self.igual = False               # True = tem o mesmo número que a célula selecionada

        # cada uma dessas variáveis funciona como um "cronômetro" de animação:
        # começa com um valor > 0 e vai descendo dt a dt dentro do update(),
        # até chegar a zero e a animação acabar sozinha.
        self.t_erro = 0.0                # tempo restante da tremida + flash vermelho
        self.t_completa = 0.0            # tempo restante do flash verde (linha/coluna/bloco fechado)
        self.t_entrada = 0.0             # tempo restante da animação do número "crescendo"
        self.pulso = 0.0                 # ângulo (radianos) do brilho pulsante quando a célula está selecionada

    # -------------------------------------------------- estado
    def set_value(self, valor):
        """Tenta colocar um número na célula. Devolve True (acertou), False
        (errou) ou None (não fez nada -- célula fixa, ou o jogador só apagou)."""
        if self.fixa:
            return None
        if valor == 0:
            self.value = 0
            self.t_erro = 0.0   # se estava piscando vermelho e o jogador apagou, corta a animação na hora
            return None
        self.value = valor
        self.t_entrada = 0.25   # dispara a animação do número "crescendo" até o tamanho normal
        if valor != self.solucao:
            self.t_erro = 0.6   # dispara a tremida + fica vermelho piscando por 0.6s
            return False
        return True

    def errada(self):
        """Só um atalho de leitura: célula preenchida com número diferente do certo."""
        return self.value != 0 and self.value != self.solucao

    # -------------------------------------------------- update
    def update(self, dt):
        # não chamo o update() do obj porque ele nem faz nada de verdade (é
        # abstrato) -- cada célula cuida sozinha da própria animação aqui

        # esse módulo (%) mantém "pulso" sempre entre 0 e 2*pi. sem o módulo o
        # número só ia crescer pra sempre e, depois de rodar o jogo por muito
        # tempo, começaria a perder precisão (float gigante)
        self.pulso = (self.pulso + dt * 4.0) % (2 * math.pi)

        # os cronômetros só andam pra baixo, nunca ficam negativos (por isso o max)
        self.t_erro = max(0.0, self.t_erro - dt)
        self.t_completa = max(0.0, self.t_completa - dt)
        self.t_entrada = max(0.0, self.t_entrada - dt)

        # aqui é onde decido qual tile essa célula deve mostrar neste frame.
        # a ordem dos "if" é uma PRIORIDADE, do mais importante pro menos
        # importante -- por exemplo, se a célula acabou de errar E está
        # selecionada ao mesmo tempo, o vermelho de erro tem que ganhar,
        # porque é o aviso mais urgente pro jogador perceber
        if self.t_erro > 0 and int(self.t_erro * 12) % 2 == 0:
            # esse "int(...) % 2" alterna entre par e ímpar várias vezes por
            # segundo, e é isso que faz o vermelho PISCAR (liga/desliga) em
            # vez de ficar vermelho fixo os 0.6s inteiros
            frame = "errada"
        elif self.t_completa > 0:
            frame = "completa"
        elif self.selecionada:
            frame = "selecionada"
        elif self.igual:
            frame = "igual"
        elif self.peer:
            frame = "peer"
        elif self.fixa:
            frame = "fixa"
        else:
            frame = "vazia"
        self.sprites[0] = self.frames[frame]

    # -------------------------------------------------- draw
    def draw(self, screen):
        # tremida horizontal: desloco a célula pros lados usando o seno do
        # tempo que falta de erro, desenho nessa posição deslocada, e depois
        # volto ela pro lugar certo. fazer assim (mover, desenhar, desfazer)
        # evita ter que duplicar todo o código de desenho só pra esse efeito
        tremida = 0
        if self.t_erro > 0:
            tremida = int(math.sin(self.t_erro * 40) * 4)

        self.x += tremida
        # chama o desenho já pronto do obj: ele pega self.sprites[0] (o tile
        # escolhido no update) e desenha na posição (x, y) da célula
        super().draw(screen)
        self.x -= tremida

        # brilho pulsando ao redor da célula selecionada: uso seno pra criar
        # um alpha que sobe e desce sozinho, tipo uma respiração. preciso
        # desenhar numa Surface separada com SRCALPHA porque quero um alpha
        # que MUDA a cada frame, e isso só dá pra controlar bem numa
        # superfície própria, não dava pra fazer isso direto no tile
        if self.selecionada:
            alpha = int(60 + 50 * math.sin(self.pulso))
            brilho = pygame.Surface((self.size, self.size), pygame.SRCALPHA)
            pygame.draw.rect(brilho, (255, 214, 80, alpha),
                             brilho.get_rect(), width=3, border_radius=6)
            screen.blit(brilho, (self.x, self.y))

        # por último, o número (se tiver algum) é desenhado por cima de tudo
        if self.value != 0 and self.font is not None:
            if self.fixa:
                cor = (40, 44, 52)      # cinza escuro pros números que já vieram prontos
            elif self.errada():
                cor = (190, 40, 40)     # vermelho pro número que o jogador errou
            else:
                cor = (30, 90, 190)     # azul pro número que o jogador acertou
            txt = self.font.render(str(self.value), True, cor)

            # animação do número "nascendo" maior e encolhendo até o tamanho
            # normal: t_entrada começa em 0.25 e desce até 0, então a escala
            # começa em 1.3 (grande) e termina em 1.0 (tamanho normal)
            if self.t_entrada > 0:
                escala = 1.0 + self.t_entrada * 1.2
                w = max(1, int(txt.get_width() * escala))
                h = max(1, int(txt.get_height() * escala))
                txt = pygame.transform.smoothscale(txt, (w, h))

            # centralizo o texto no meio da célula, senão ele nasce grudado
            # no canto superior esquerdo e fica torto
            screen.blit(txt, txt.get_rect(center=(self.x + self.size // 2,
                                                  self.y + self.size // 2)))


class Grid(obj):
    """Tabuleiro 9x9: gera o puzzle, guarda as células e trata a jogada."""

    # quantas casas cada dificuldade APAGA do tabuleiro resolvido. quanto
    # mais casas vazias sobram, mais difícil fica (menos pistas pra deduzir)
    DIFICULDADES = {"Facil": 38, "Medio": 46, "Dificil": 52}

    def __init__(self, x, y, sprites, grid_size, cell_size=54, font=None,
                 dificuldade="Facil"):
        cols, rows = grid_size
        self.cell_size = cell_size
        self.grid_size = grid_size
        self.largura = cols * cell_size
        self.altura = rows * cell_size
        # só avisa a construtora da mãe o que fazer: o "sprite" do Grid é uma
        # única imagem de fundo (o tabuleiro com as linhas dos blocos já
        # desenhadas), montada uma vez só por sprite_tabuleiro()
        super().__init__(x, y, [sprite_tabuleiro(self.largura, self.altura,
                                                 cell_size, grid_size)])
        self.font = font
        # carrego os 7 tiles (um dicionário) uma única vez aqui, e todas as
        # células vão compartilhar essa MESMA referência -- elas não ficam
        # com uma cópia própria das imagens, só apontam pro mesmo dicionário.
        # economiza bastante memória, já que são 81 células usando os mesmos 7 tiles
        self.frames_celula = sprites_celula(cell_size)

        # bom lugar para criar uma matriz de células: uma list comprehension
        # dupla (linha dentro de coluna) calculando a posição (x, y) de cada
        # célula na tela a partir da posição do grid + linha/coluna * tamanho
        self.cells = [[Cell(x + c * cell_size, y + r * cell_size,
                            self.frames_celula, grid_size,
                            size=cell_size, row=r, col=c, font=font)
                       for c in range(cols)] for r in range(rows)]

        self.sel = (0, 0)
        self.novo_jogo(dificuldade)  # já gera o primeiro puzzle assim que o Grid é criado

    # ------ geração do puzzle
    #
    # A ideia geral pra gerar um sudoku é sempre a mesma
    #   1) resolver um tabuleiro vazio do zero, o que dá um sudoku completo
    #      e 100% válido, sorteado aleatoriamente -- esse vira o "gabarito";
    #   2) ir apagando números desse gabarito, um por um, sempre checando se
    #      ainda existe EXATAMENTE UMA solução pro que sobrou (senão o jogo
    #      teria mais de uma resposta certa possível, o que estraga o sudoku).
    #
    # Os dois passos usam backtracking: tento um número, sigo em frente, e se
    # mais na frente eu travar (nenhum número funciona em alguma casa), eu
    # "volto atrás" (backtrack) e tento outro número na casa anterior.

    def _valido(self, tab, r, c, n):
        """Confere se o número n pode ir na posição (r, c) sem repetir na
        linha, na coluna ou no bloco 3x3 -- as três regras do sudoku."""
        for i in range(9):
            if tab[r][i] == n or tab[i][c] == n:
                return False
        br, bc = 3 * (r // 3), 3 * (c // 3)  # canto superior esquerdo do bloco 3x3 dessa posição
        for i in range(br, br + 3):
            for j in range(bc, bc + 3):
                if tab[i][j] == n:
                    return False
        return True

    def _resolve(self, tab):
        """Preenche 'tab' (uma matriz 9x9 de zeros) com um sudoku completo e
        válido, usando backtracking: tenta um número embaralhado em cada casa
        vazia e, se mais na frente não der pra continuar, desfaz (volta a
        casa pra 0) e tenta o próximo número. Devolve True quando o
        tabuleiro inteiro foi preenchido com sucesso."""
        for pos in range(81):
            r, c = divmod(pos, 9)  # transforma um número de 0 a 80 em (linha, coluna)
            if tab[r][c] == 0:
                nums = list(range(1, 10))
                random.shuffle(nums)  # embaralhar aqui é o que faz cada partida sair diferente
                for n in nums:
                    if self._valido(tab, r, c, n):
                        tab[r][c] = n
                        if self._resolve(tab):
                            return True
                        tab[r][c] = 0  # esse número levou a um beco sem saída mais na frente, desfaz e tenta outro
                return False  # nenhum dos 9 números funcionou nessa casa -> a escolha anterior estava errada
        return True  # não sobrou nenhuma casa vazia, então o tabuleiro está completo

    def _celula_mais_restrita(self, tab):
        """em vez de sempre pegar a primeira casa vazia que encontrar, eu
        procuro a que tem MENOS números possíveis. 
        deixa o backtracking bem mais rápido, porque evita gastar tempo
        testando um monte de combinações em casas fáceis antes de descobrir
        que uma casa difícil, lá na frente, não tem solução nenhuma."""
        melhor = None
        candidatos_melhor = None
        for r in range(9):
            for c in range(9):
                if tab[r][c] != 0:
                    continue
                candidatos = [n for n in range(1, 10) if self._valido(tab, r, c, n)]
                if candidatos_melhor is None or len(candidatos) < len(candidatos_melhor):
                    melhor, candidatos_melhor = (r, c), candidatos
                    if len(candidatos) <= 1:
                        # achei uma casa com 0 ou 1 opção: não tem como achar
                        # nada mais restrito que isso, então já devolvo direto
                        # em vez de continuar varrendo o resto do tabuleiro
                        return melhor, candidatos_melhor
        return melhor, candidatos_melhor

    def _conta_solucoes(self, tab, limite=2):
        """Conta quantas soluções 'tab' tem, mas para assim que chega no
        'limite' (por padrão 2). Eu não preciso saber o número exato de
        soluções -- só preciso responder "é exatamente 1?" -- então parar em
        2 já responde essa pergunta e evita um monte de trabalho à toa."""
        pos, candidatos = self._celula_mais_restrita(tab)
        if pos is None:
            return 1  # não sobrou casa vazia, ou seja, achei uma solução completa
        r, c = pos
        total = 0
        for n in candidatos:
            tab[r][c] = n
            total += self._conta_solucoes(tab, limite - total)
            tab[r][c] = 0
            if total >= limite:
                break
        return total

    def novo_jogo(self, dificuldade=None):
        """Gera um sudoku novo do zero e reinicia pontuação, tempo e erros."""
        if dificuldade is not None:
            self.dificuldade = dificuldade
        alvo = self.DIFICULDADES[self.dificuldade]  # quantas casas eu preciso apagar

        # passo 1: gera um sudoku completo e válido (o "gabarito" da rodada)
        solucao = [[0] * 9 for _ in range(9)]
        self._resolve(solucao)

        # passo 2: vai apagando casas do gabarito até bater o número-alvo,
        # mas só aceita apagar se a solução continuar sendo única
        puzzle = [linha[:] for linha in solucao]
        posicoes = list(range(81))
        random.shuffle(posicoes)  # a ordem de remoção também é sorteada, senão o padrão de buracos seria sempre igual
        removidas = 0
        for pos in posicoes:
            if removidas >= alvo:
                break
            r, c = divmod(pos, 9)
            guardado = puzzle[r][c]
            puzzle[r][c] = 0
            # testo numa CÓPIA do puzzle (linha[:] copia cada linha) porque
            # _conta_solucoes vai mexer na matriz enquanto testa os números, e
            # eu não quero que essa bagunça temporária afete o puzzle "de verdade"
            if self._conta_solucoes([linha[:] for linha in puzzle]) != 1:
                puzzle[r][c] = guardado  # apagar essa casa deixaria mais de uma resposta possível, então devolve o número
            else:
                removidas += 1

        # agora é só espalhar o resultado pras células de verdade na tela
        for r in range(9):
            for c in range(9):
                cel = self.cells[r][c]
                cel.solucao = solucao[r][c]
                cel.value = puzzle[r][c]
                cel.fixa = puzzle[r][c] != 0  # se sobrou número nessa casa, é uma pista fixa do puzzle
                cel.t_erro = cel.t_completa = cel.t_entrada = 0.0  # zera animações que sobraram de um jogo anterior

        self.sel = (0, 0)
        self.erros = 0
        self.pontos = 0
        self.tempo = 0.0
        self.venceu = False
        self.t_vitoria = 0.0
        self._atualiza_destaques()

    # -------------------------------------------------- seleção
    def _atualiza_destaques(self):
        """Toda vez que a seleção muda (clique ou seta do teclado), preciso
        recalcular pra CADA célula do tabuleiro se ela é peer (mesma
        linha/coluna/bloco da selecionada) ou igual (mesmo número da
        selecionada)."""
        sr, sc = self.sel
        valor_sel = self.cells[sr][sc].value
        for r in range(9):
            for c in range(9):
                cel = self.cells[r][c]
                cel.selecionada = (r == sr and c == sc)
                cel.peer = (not cel.selecionada and
                            (r == sr or c == sc or
                             (r // 3 == sr // 3 and c // 3 == sc // 3)))
                cel.igual = (not cel.selecionada and valor_sel != 0 and
                             cel.value == valor_sel)

    def clique(self, pos):
        """Recebe a posição do mouse; retorna True se acertou o tabuleiro."""
        mx, my = pos
        if not (self.x <= mx < self.x + self.largura and
                self.y <= my < self.y + self.altura):
            return False  # clique caiu fora do tabuleiro, então ignora
        # transformo pixel em índice de célula: subtraio a posição do grid
        # (pra virar coordenada relativa ao tabuleiro) e divido pelo tamanho da célula
        c = (mx - self.x) // self.cell_size
        r = (my - self.y) // self.cell_size
        self.sel = (int(r), int(c))
        self._atualiza_destaques()
        return True

    def move(self, dr, dc):
        """Move a seleção com o teclado. O % 9 faz a seleção "dar a volta" no
        tabuleiro: se eu estiver na última coluna e apertar direita, volto
        pra primeira."""
        r, c = self.sel
        self.sel = ((r + dr) % 9, (c + dc) % 9)
        self._atualiza_destaques()

    # -------------------------------------------------- jogada
    def digita(self, valor):
        """Chamado quando o jogador aperta um número (ou apaga a célula).
        Atualiza pontuação e erros conforme o retorno de Cell.set_value."""
        if self.venceu:
            return  # o jogo já acabou, não deixa mexer mais em nada
        r, c = self.sel
        cel = self.cells[r][c]
        if cel.fixa:
            return  # célula fixa (pista do puzzle) não pode ser alterada
        certo = cel.set_value(valor)
        if certo is True:
            self.pontos += 10
            self._checa_unidades(r, c)   # vê se essa jogada fechou alguma linha/coluna/bloco
            self._checa_vitoria()        # vê se essa jogada fechou o jogo inteiro
        elif certo is False:
            self.erros += 1
            self.pontos = max(0, self.pontos - 5)  # tira ponto, mas nunca deixa a pontuação ficar negativa
        # se "certo" for None (o jogador só apagou a célula), não mexo em pontos nem erros
        self._atualiza_destaques()

    def _completa(self, celulas):
        """Confere se TODAS as células de um grupo (uma linha, uma coluna ou
        um bloco 3x3) estão preenchidas com o valor certo."""
        return all(cel.value == cel.solucao for cel in celulas)

    def _checa_unidades(self, r, c):
        """Depois de acertar uma célula, olho as três "unidades" do sudoku
        que passam por ela (a linha, a coluna e o bloco 3x3) e, se alguma
        delas fechou completa e certa, dou um bônus de pontos e disparo o
        flash verde em todas as células dessa unidade."""
        linha = [self.cells[r][j] for j in range(9)]
        coluna = [self.cells[i][c] for i in range(9)]
        br, bc = 3 * (r // 3), 3 * (c // 3)
        bloco = [self.cells[i][j] for i in range(br, br + 3)
                 for j in range(bc, bc + 3)]
        for grupo in (linha, coluna, bloco):
            if self._completa(grupo):
                self.pontos += 50
                for cel in grupo:
                    cel.t_completa = 0.5

    def _checa_vitoria(self):
        """Percorre o tabuleiro inteiro procurando alguma célula errada ou
        ainda vazia; se não achar nenhuma, o jogo acabou e o jogador venceu.
        O bônus final premia quem termina rápido e com poucos erros, mas o
        max(0, ...) garante que a pontuação nunca fique negativa."""
        for r in range(9):
            for c in range(9):
                if self.cells[r][c].value != self.cells[r][c].solucao:
                    return
        self.venceu = True
        self.t_vitoria = 0.0
        self.pontos += max(0, 1000 - int(self.tempo) * 2 - self.erros * 25)

    def vazias(self):
        """Só conta quantas células ainda não têm número -- uso isso no HUD
        pra mostrar quantas faltam pro jogador terminar."""
        return sum(1 for r in range(9) for c in range(9)
                   if self.cells[r][c].value == 0)

    # -------------------------------------------------- update / draw
    def update(self, dt):
        # de novo, não chamo o update() do obj (ele nem faz nada, é abstrato)
        if not self.venceu:
            self.tempo += dt      # o cronômetro do jogo só anda enquanto ninguém venceu ainda
        else:
            self.t_vitoria += dt  # depois de vencer, uso outro cronômetro só pra tocar a animação da onda verde
        for linha in self.cells:
            for cel in linha:
                cel.update(dt)    # cada célula cuida sozinha da própria animação

    def draw(self, screen):
        # chama o desenho já pronto do obj: ele desenha self.sprites[0], que
        # é a imagem de fundo do tabuleiro montada em sprite_tabuleiro()
        super().draw(screen)
        for linha in self.cells:
            for cel in linha:
                cel.draw(screen)
        # redesenho as linhas grossas dos blocos por cima das células porque,
        # senão, os tiles das células (que são quadrados sólidos) iam cobrir
        # por cima as linhas que já estavam desenhadas no fundo do tabuleiro
        for i in range(1, 9):
            if i % 3 == 0:
                x = self.x + i * self.cell_size
                y = self.y + i * self.cell_size
                pygame.draw.line(screen, (60, 58, 54),
                                 (x, self.y + 4), (x, self.y + self.altura - 4), 3)
                pygame.draw.line(screen, (60, 58, 54),
                                 (self.x + 4, y), (self.x + self.largura - 4, y), 3)
        # animação de vitória: uma onda verde "correndo" na diagonal pelo
        # tabuleiro. a "fase" de cada célula depende da distância dela (r+c)
        # até o canto inicial, então células mais longe acendem mais tarde --
        # é isso que dá a sensação de onda se movendo, em vez de tudo piscar junto
        if self.venceu:
            for r in range(9):
                for c in range(9):
                    fase = self.t_vitoria * 6 - (r + c) * 0.35
                    if 0 < fase < math.pi:  # só desenha enquanto a onda está "passando" por essa célula
                        alpha = int(160 * math.sin(fase))  # sobe e desce suavemente (fade in / fade out)
                        s = pygame.Surface((self.cell_size, self.cell_size),
                                           pygame.SRCALPHA)
                        s.fill((90, 200, 130, alpha))
                        screen.blit(s, (self.x + c * self.cell_size,
                                        self.y + r * self.cell_size))
