trait Animal:
    fn name(self) -> String:
        ...
    fn sound(self) -> String:
        ...


struct Dog2(Animal):
    fn __init__(out self):
        pass

    fn name(self) -> String:
        return "Dog"

    fn sound(self) -> String:
        return "woof"


struct Cat2(Animal):
    fn __init__(out self):
        pass

    fn name(self) -> String:
        return "Cat"

    fn sound(self) -> String:
        return "meow"


fn announce[T: Animal](x: T):
    print(x.name() + " says " + x.sound())


def main():
    announce(Dog2())
    announce(Cat2())
