struct Counter:
    var count: Int

    fn __init__(out self):
        self.count = 0

    fn add(mut self, amount: Int):
        self.count += amount


def main():
    var c = Counter()
    c.add(1)
    c.add(2)
    c.add(3)
    print(c.count)
