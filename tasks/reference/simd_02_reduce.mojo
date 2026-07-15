def main():
    var v = SIMD[DType.int32, 8](1, 2, 3, 4, 5, 6, 7, 8)
    print(Int(v.reduce_add()))
