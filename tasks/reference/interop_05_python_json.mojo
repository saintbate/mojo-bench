from python import Python


def main() raises:
    var json = Python.import_module("json")
    var parsed = json.loads('{"answer": 42}')
    print(parsed["answer"])
