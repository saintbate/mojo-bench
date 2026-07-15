fn maybe(flag: Bool) -> Optional[Int]:
    if flag:
        return Optional[Int](42)
    return Optional[Int]()


def main():
    var a = maybe(True)
    if a:
        print(a.value())
    var b = maybe(False)
    if not b:
        print("none")
