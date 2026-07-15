def main():
    var v = SIMD[DType.int32, 8](3, 1, 4, 1, 5, 9, 2, 6)
    print(Int(v.reduce_max()))
    print(Int(v.reduce_min()))
