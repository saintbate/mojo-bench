def main():
    var a = SIMD[DType.int32, 4](1, 2, 3, 4)
    var b = SIMD[DType.int32, 4](5, 6, 7, 8)
    var c = a * b
    for i in range(4):
        print(Int(c[i]))
