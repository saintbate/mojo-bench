fn inner(x: Int) raises -> Int:
    if x == 0:
        raise Error("zero")
    return 100 // x


fn outer(x: Int) raises -> Int:
    return inner(x) + 1


def main() raises:
    print(outer(4))
    try:
        _ = outer(0)
    except e:
        print(e)
