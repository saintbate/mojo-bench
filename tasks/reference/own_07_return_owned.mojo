struct Box(Movable):
    var label: String

    fn __init__(out self, label: String):
        self.label = label


fn make_box() -> Box:
    return Box("owned")


def main():
    var b = make_box()
    print(b.label)
