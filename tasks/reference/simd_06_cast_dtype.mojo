def main():
    var v = SIMD[DType.int32, 4](10, 20, 30, 40)
    var f = v.cast[DType.float32]()
    var halved = f / 2.0
    var back = halved.cast[DType.int32]()
    for i in range(4):
        print(Int(back[i]))
