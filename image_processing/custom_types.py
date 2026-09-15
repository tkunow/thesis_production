class Point:
    def __init__(self, x: int, y: int):
        self.x: int = x
        self.y: int = y

class Line:
    def __init__(self, point1: Point, point2: Point):
        self.point1: Point = point1
        self.point2: Point = point2
