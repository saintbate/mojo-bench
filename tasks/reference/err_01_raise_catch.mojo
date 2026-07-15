fn check(x: Int) raises -> Int:
    if x > 100:
        raise Error("too big")
    return x * 2


def main() raises:
    print(check(30))
    try:
        _ = check(200)
    except e:
        print(e)
