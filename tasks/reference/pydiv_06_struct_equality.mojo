struct Point:
    var x: Int
    var y: Int

    fn __init__(out self, x: Int, y: Int):
        self.x = x
        self.y = y

    fn __eq__(self, other: Self) -> Bool:
        return self.x == other.x and self.y == other.y


def main():
    var p1 = Point(1, 2)
    var p2 = Point(1, 2)
    var p3 = Point(3, 4)
    print(p1 == p2)
    print(p1 == p3)
