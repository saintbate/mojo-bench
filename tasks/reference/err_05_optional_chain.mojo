fn parse_positive(x: Int) -> Optional[Int]:
    if x > 0:
        return Optional[Int](x)
    return Optional[Int]()


fn double_if_present(opt: Optional[Int]) -> Int:
    if opt:
        return opt.value() * 2
    return 0


def main():
    print(double_if_present(parse_positive(21)))
    print(double_if_present(parse_positive(-5)))
