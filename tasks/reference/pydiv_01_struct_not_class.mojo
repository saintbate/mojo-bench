struct Point:
    var x: Int
    var y: Int

    fn __init__(out self, x: Int, y: Int):
        self.x = x
        self.y = y

    fn manhattan(self) -> Int:
        return abs(self.x) + abs(self.y)


def main():
    var p = Point(-3, 4)
    print(p.manhattan())
