import pygame

# axes e project são do exemplo de polígonos da aula. em cima deles fiz:
#   circle_convex / circle_polygon: SAT com a bola, devolvendo normal e profundidade
#   circle_circle: bola x bumper redondo
#   mask_overlap: colisão por máscara, como no exemplo do pato

class Collide:

    @staticmethod
    def axes(points):
        axes = []

        for i in range(len(points)):
            x1, y1 = points[i]
            x2, y2 = points[(i + 1) % len(points)]

            dx = x2 - x1
            dy = y2 - y1

            axis = (-dy, dx)

            length = (axis[0] ** 2 + axis[1] ** 2) ** 0.5

            if length:
                axes.append((
                    axis[0] / length,
                    axis[1] / length
                ))

        return axes

    @staticmethod
    def project(points, axis):
        values = [
            p[0] * axis[0] + p[1] * axis[1]
            for p in points
        ]

        return min(values), max(values)

    # ---------------------------------------------------------
    # círculo x polígono
    # ---------------------------------------------------------

    @staticmethod
    def circle_polygon(center, radius, polygon):
        # bounding box primeiro, depois pedaço por pedaço. devolvo uma lista
        # porque perto de quina a bola encosta em dois pedaços
        box = polygon.bounding_box.inflate(radius * 2, radius * 2)
        if not box.collidepoint(center):
            return []
        contacts = []
        for shape in polygon.convex_shapes:
            hit = Collide.circle_convex(center, radius, shape)
            if hit:
                contacts.append(hit)
        return contacts

    @staticmethod
    def circle_convex(center, radius, shape):
        # eixos: normais das arestas + o do vértice mais próximo até a bola.
        # o círculo projeta em [c - r, c + r]
        cx, cy = center
        points = shape.points

        closest = min(points, key=lambda p: (p[0] - cx) ** 2 + (p[1] - cy) ** 2)
        extra = (cx - closest[0], cy - closest[1])
        length = (extra[0] ** 2 + extra[1] ** 2) ** 0.5
        axes = Collide.axes(points)
        if length:
            axes.append((extra[0] / length, extra[1] / length))

        for axis in axes:
            min_p, max_p = Collide.project(points, axis)
            c = cx * axis[0] + cy * axis[1]
            if max_p < c - radius or c + radius < min_p:
                return None

        # colidiu: agora acho o ponto da borda mais perto da bola, pulando
        # as diagonais internas (ver shape.py), e a normal sai dele
        best = None
        best_d2 = float("inf")
        best_edge = None
        internal = getattr(shape, "internal_edges", set())
        for i in range(len(points)):
            if i in internal:
                continue
            q = Collide.closest_on_segment(center, points[i], points[(i + 1) % len(points)])
            d2 = (q[0] - cx) ** 2 + (q[1] - cy) ** 2
            if d2 < best_d2:
                best, best_d2, best_edge = q, d2, i
        if best is None:
            return None

        dist = best_d2 ** 0.5
        if dist < 1e-6:
            # centro em cima da borda: não dá pra tirar direção da distância,
            # então uso a normal de fora da aresta
            normal = Collide.edge_normal(shape, best_edge)
            depth = radius
        elif shape.point_inside(center):
            # o centro já entrou no pedaço (o plunger empurra forte, por exemplo).
            # antes eu usava o centro do polígono e a bola saía torta, agora ela
            # vai direto pro ponto da borda mais perto
            normal = pygame.Vector2(best[0] - cx, best[1] - cy)
            depth = radius + dist
        else:
            normal = pygame.Vector2(cx - best[0], cy - best[1])
            if dist >= radius:
                # o SAT acusou só por causa de uma diagonal interna, a borda
                # de verdade tá longe. não conta
                return None
            depth = radius - dist
        return normal.normalize(), depth, pygame.Vector2(best)

    @staticmethod
    def edge_normal(shape, i):
        # perpendicular da aresta i, virada pro lado oposto ao centro do pedaço
        # (o pedaço é convexo, então o centro sempre fica do lado de dentro)
        a = pygame.Vector2(shape.points[i])
        b = pygame.Vector2(shape.points[(i + 1) % len(shape.points)])
        n = (b - a).rotate(90)
        if n.dot((a + b) / 2 - pygame.Vector2(shape.center())) < 0:
            n = -n
        return n

    @staticmethod
    def contacts(ball, polygon, max_iter=4):
        # resolvo um contato por vez, o mais fundo, e recalculo. antes eu
        # aplicava a lista toda de uma vez e na quina a bola era empurrada
        # duas vezes. quem chama faz o bounce entre uma volta e outra
        for _ in range(max_iter):
            hits = Collide.circle_polygon(ball.pos, ball.radius, polygon)
            if not hits:
                return
            yield max(hits, key=lambda h: h[1])

    @staticmethod
    def closest_on_segment(p, a, b):
        # projeta p na reta ab e prende t em [0, 1] pra ficar no segmento
        ax, ay = a
        bx, by = b
        dx, dy = bx - ax, by - ay
        length2 = dx * dx + dy * dy
        if length2 == 0:
            return a
        t = ((p[0] - ax) * dx + (p[1] - ay) * dy) / length2
        t = max(0, min(1, t))
        return (ax + t * dx, ay + t * dy)

    # ---------------------------------------------------------
    # círculo x círculo
    # ---------------------------------------------------------

    @staticmethod
    def circle_circle(c1, r1, c2, r2):
        # devolve (normal de c2 pra c1, profundidade) ou None
        d = pygame.Vector2(c1) - pygame.Vector2(c2)
        dist = d.length()
        if dist >= r1 + r2:
            return None
        if dist == 0:
            return pygame.Vector2(0, -1), r1 + r2
        return d / dist, r1 + r2 - dist

    # ---------------------------------------------------------
    # máscara (igual ao exemplo do pato)
    # ---------------------------------------------------------

    @staticmethod
    def mask_overlap(mask_a, pos_a, mask_b, pos_b):
        # pos_a e pos_b são os cantos superiores esquerdos, igual no exemplo
        offset = (int(pos_b[0] - pos_a[0]), int(pos_b[1] - pos_a[1]))
        return mask_a.overlap(mask_b, offset) is not None
