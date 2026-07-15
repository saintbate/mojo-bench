fn power[exp: Int](base: Int) -> Int:
    var result = 1
    for _ in range(exp):
        result *= base
    return result


def main():
    print(power[10](2))
