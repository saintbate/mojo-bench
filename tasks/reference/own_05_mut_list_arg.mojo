fn append_twice(mut xs: List[Int], value: Int):
    xs.append(value)
    xs.append(value)


def main():
    var xs = List[Int]()
    append_twice(xs, 7)
    print(len(xs))
    print(xs[len(xs) - 1])
