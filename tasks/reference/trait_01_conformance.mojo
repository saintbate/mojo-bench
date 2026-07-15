trait Describable:
    fn describe(self) -> String:
        ...


struct Dog(Describable):
    fn __init__(out self):
        pass

    fn describe(self) -> String:
        return "woof"


struct Cat(Describable):
    fn __init__(out self):
        pass

    fn describe(self) -> String:
        return "meow"


fn show[T: Describable](x: T):
    print(x.describe())


def main():
    show(Dog())
    show(Cat())
