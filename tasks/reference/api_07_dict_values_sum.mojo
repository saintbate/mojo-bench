def main():
    var d = Dict[String, Int]()
    d["a"] = 10
    d["b"] = 20
    d["c"] = 30
    var total = 0
    for v in d.values():
        total += v
    print(total)
