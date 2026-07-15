def main():
    var s = String("a,b,c,d")
    var parts = s.split(",")
    var joined = String(",").join(parts)
    print(joined.replace(",", " | "))
