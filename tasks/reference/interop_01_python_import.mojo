from python import Python


def main() raises:
    var math = Python.import_module("math")
    var builtins = Python.import_module("builtins")
    var result = math.sqrt(1764)
    print(builtins.int(result))
