def main():
    var splat = SIMD[DType.float32, 4](3.0)
    var v = SIMD[DType.float32, 4](1, 2, 3, 4)
    var result = splat * v
    for i in range(4):
        print(Int(result[i]))
