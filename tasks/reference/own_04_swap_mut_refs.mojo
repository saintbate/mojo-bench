fn swap_ints(mut a: Int, mut b: Int):
    var tmp = a
    a = b
    b = tmp


def main():
    var x = 5
    var y = 9
    swap_ints(x, y)
    print(x)
    print(y)
