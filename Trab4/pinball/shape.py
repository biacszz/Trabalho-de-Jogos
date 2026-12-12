import pygame

# peguei o Polygon do exemplo de polígonos da aula (polygonCollision/shape.py)
# e adaptei pro pinball. a geometria (bounding box, convexidade, decomposição)
# ficou igual e tirei a parte de arrastar vértice com o mouse.

class Polygon:

    def __init__(self, points):
        self.points = [tuple(p) for p in points]
        # o decompose depende do sentido dos vértices, então acerto ele aqui pela
        # área com sinal
        if self.signed_area() < 0:
            self.points.reverse()
        self.update_geometry()

    # ---------------------------------------------------------
    # geometria
    # ---------------------------------------------------------

    def signed_area(self):
        # shoelace: o sinal da área diz o sentido dos vértices
        total = 0
        for i in range(len(self.points)):
            x1, y1 = self.points[i]
            x2, y2 = self.points[(i + 1) % len(self.points)]
            total += x1 * y2 - x2 * y1
        return total / 2

    def update_geometry(self):
        self.bounding_box = self.get_bounding_box()
        self.convex = self.is_convex()

        if self.convex:
            self.convex_shapes = [self]
            self.decomposition_edges = []
        else:
            self.convex_shapes, self.decomposition_edges = \
                self.decompose(self.points)

        # isso não tem no exemplo: cada pedaço guarda quais arestas são diagonais
        # da decomposição, e a colisão ignora elas. antes a bola às vezes
        # escorregava ao longo de uma diagonal
        diagonals = {frozenset(edge) for edge in self.decomposition_edges}
        for shape in self.convex_shapes:
            shape.internal_edges = set()
            for i in range(len(shape.points)):
                edge = frozenset((shape.points[i], shape.points[(i + 1) % len(shape.points)]))
                if edge in diagonals:
                    shape.internal_edges.add(i)

    def get_bounding_box(self):
        xs = [p[0] for p in self.points]
        ys = [p[1] for p in self.points]
        return pygame.Rect(
            min(xs), min(ys),
            max(xs) - min(xs),
            max(ys) - min(ys)
        )

    def center(self):
        # média dos vértices, só pra orientar a normal pra fora
        n = len(self.points)
        return (sum(p[0] for p in self.points) / n,
                sum(p[1] for p in self.points) / n)

    def cross(self, a, b, c):
        return (
            # xAB * yBC - yAB * XBC
            (b[0] - a[0]) * (c[1] - b[1])
            - (b[1] - a[1]) * (c[0] - b[0])
        )

    def is_convex(self, points=None):
        points = self.points if points is None else points

        signs = []

        for i in range(len(points)):
            a = points[i - 1]
            b = points[i]
            c = points[(i + 1) % len(points)]

            cross = self.cross(a, b, c)

            if abs(cross) > 0.0001:
                signs.append(cross > 0)

        return not signs or all(s == signs[0] for s in signs)

    # ---------------------------------------------------------
    # ponto dentro do polígono (ray casting)
    # ---------------------------------------------------------

    def point_inside(self, point, polygon=None):
        polygon = self.points if polygon is None else polygon
        x, y = point
        inside = False

        for i in range(len(polygon)):
            a = polygon[i]
            b = polygon[(i + 1) % len(polygon)]

            if (a[1] > y) != (b[1] > y):
                x_intersection = (
                    (b[0] - a[0]) *
                    (y - a[1]) /
                    (b[1] - a[1]) +
                    a[0]
                )

                if x < x_intersection:
                    inside = not inside

        return inside

    # ---------------------------------------------------------
    # interseção de segmentos
    # ---------------------------------------------------------

    def segments_intersect(self, a, b, c, d):
        def orientation(p, q, r):
            value = self.cross(p, q, r)

            if abs(value) < 0.0001:
                return 0

            return 1 if value > 0 else -1

        o1 = orientation(a, b, c)
        o2 = orientation(a, b, d)
        o3 = orientation(c, d, a)
        o4 = orientation(c, d, b)

        return o1 != o2 and o3 != o4

    # ---------------------------------------------------------
    # diagonal válida
    # ---------------------------------------------------------

    def valid_diagonal(self, a, b, points):
        # a diagonal não pode cruzar nenhuma aresta
        for i in range(len(points)):
            c = points[i]
            d = points[(i + 1) % len(points)]

            if c in (a, b) or d in (a, b):
                continue

            if self.segments_intersect(a, b, c, d):
                return False

        # e o ponto do meio dela tem que cair dentro do polígono
        midpoint = (
            (a[0] + b[0]) / 2,
            (a[1] + b[1]) / 2
        )

        return self.point_inside(midpoint, points)

    # ---------------------------------------------------------
    # decomposição convexa recursiva (igual à do exemplo)
    # ---------------------------------------------------------

    def decompose(self, points):
        # já é convexo
        if self.is_convex(points):
            return [Polygon(points)], []

        n = len(points)

        for i in range(n):

            prev = points[i - 1]
            curr = points[i]
            next = points[(i + 1) % n]

            # só serve vértice convexo
            if self.cross(prev, curr, next) <= 0:
                continue

            # triângulo com os dois vizinhos
            triangle = [prev, curr, next]

            # tira o vértice do meio
            remaining = points[:i] + points[i + 1:]

            # se a diagonal desse triângulo for válida...
            if not self.valid_diagonal(prev, next, points):
                continue

            # ...e o que sobrou já for convexo, acabou
            if self.is_convex(remaining):

                return (
                    [Polygon(triangle), Polygon(remaining)],
                    [(prev, next)]
                )

            # senão decompõe o resto de novo
            shapes, edges = self.decompose(remaining)

            return (
                [Polygon(triangle)] + shapes,
                [(prev, next)] + edges
            )

        # só cai aqui com polígono inválido (que se cruza)
        return [Polygon(points)], []

    # ---------------------------------------------------------
    # desenho
    # ---------------------------------------------------------

    def draw(self, screen, fill, outline=None, width=2):
        # o pygame.draw.polygon desenha côncavo sem problema, a decomposição
        # só importa pra colisão
        pygame.draw.polygon(screen, fill, self.points)
        if outline:
            pygame.draw.polygon(screen, outline, self.points, width)
