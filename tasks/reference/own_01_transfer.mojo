struct Holder(Movable):
    var s: String

    fn __init__(out self, s: String):
        self.s = s


fn take(var h: Holder):
    print(h.s)


def main():
    var h = Holder("moved")
    take(h^)
