from utils.variant import Variant


def main():
    var items = List[Variant[Int, Float64, String]]()
    items.append(Int(1))
    items.append(Float64(2.5))
    items.append(String("three"))

    print(items[0][Int])
    print(Int(items[1][Float64]))
    print(items[2][String])
