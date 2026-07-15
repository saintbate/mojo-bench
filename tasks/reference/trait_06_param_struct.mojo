struct Multiplier[factor: Int]:
    fn __init__(out self):
        pass

    fn apply(self, x: Int) -> Int:
        return x * Self.factor


def main():
    var m = Multiplier[3]()
    print(m.apply(14))
