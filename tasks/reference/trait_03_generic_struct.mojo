struct IntBox:
    var value: Int

    fn __init__(out self, value: Int):
        self.value = value

    fn get(self) -> Int:
        return self.value


struct StrBox:
    var value: String

    fn __init__(out self, value: String):
        self.value = value

    fn get(self) -> String:
        return self.value


def main():
    var a = IntBox(7)
    var b = StrBox("hi")
    print(a.get())
    print(b.get())
