fn total(read xs: List[Int]) -> Int:
    var s = 0
    for i in range(len(xs)):
        s += xs[i]
    return s


def main():
    var xs = List[Int]()
    xs.append(10)
    xs.append(20)
    xs.append(12)
    print(total(xs))
