fn classify(x: Int) raises -> String:
    if x < 0:
        raise Error("negative")
    if x > 100:
        raise Error("too big")
    return "ok"


def main():
    for x in [50, -5, 200]:
        try:
            print(classify(x))
        except e:
            print(e)
