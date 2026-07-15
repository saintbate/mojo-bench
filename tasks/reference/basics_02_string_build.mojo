def main():
    var s = String("")
    for i in range(3):
        if i > 0:
            s += "-"
        s += "mojo"
    print(s)
    print(len(s))
