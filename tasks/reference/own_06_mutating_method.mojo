struct Rectangle:
    var width: Int
    var height: Int

    fn __init__(out self, width: Int, height: Int):
        self.width = width
        self.height = height

    fn scale(mut self, factor: Int):
        self.width *= factor
        self.height *= factor

    fn area(self) -> Int:
        return self.width * self.height


def main():
    var r = Rectangle(3, 7)
    r.scale(2)
    print(r.area())
