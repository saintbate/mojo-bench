def main():
    var a = SIMD[DType.float32, 4](1, 2, 3, 4)
    var b = SIMD[DType.float32, 4](10, 20, 30, 40)
    var c = a + b
    for i in range(4):
        print(Int(c[i]))
