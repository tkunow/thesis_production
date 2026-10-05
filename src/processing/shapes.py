from math import sqrt

dist_p2p = lambda p1, p2: round(abs(sqrt((p2.x - p1.x)**2 + (p2.y - p1.y)**2)))

class Point:
    def __init__(self, x: int, y: int):
        self.x: int = x
        self.y: int = y

    def __str__(self) -> str:
        return f"({self.x}, {self.y})"

    def __repr__(self) -> str:
        return f"({self.x}, {self.y})"

class Line:
    def __init__(self, point1: Point, point2: Point):
        self.point1: Point = point1
        self.point2: Point = point2

    def get_length(self) -> float:
        return dist_p2p(self.point1, self.point2)

    def __str__(self) -> str:
        return f"({self.point1.x}, {self.point1.y}), {self.point2.x}, {self.point2.y}"

    def __repr__(self) -> str:
        return f"(({self.point1.x}, {self.point1.y}), ({self.point2.x}, {self.point2.y}))"

class Rectangle:
    def __init__(self, up_left: Point, bottom_right: Point):
        self._up_left: Point = up_left
        self._bottom_right: Point = bottom_right

    def get_bottom_left(self) -> Point:
        return Point(self._up_left.x, self._bottom_right.y)

    def get_bottom_right(self) -> Point:
        return self._bottom_right

    def get_up_right(self) -> Point:
        return Point(self._bottom_right.x, self._up_left.y)

    def get_up_left(self) -> Point:
        return self._up_left

    def get_width(self) -> int:
            return dist_p2p(self.get_up_left(), self.get_up_right())

    def get_height(self) -> int:
            return dist_p2p(self.get_up_right(), self.get_bottom_right())

    def __str__(self) -> str:
        return f"({self._up_left.x}, {self._up_left.y}), {self._bottom_right.x}, {self._bottom_right.y}"

    def __repr__(self) -> str:
        return f"(({self._up_left.x}, {self._up_left.y}), ({self._bottom_right.x}, {self._bottom_right.y}))"
