fn record_length(var s: String, mut lengths: List[Int]):
    lengths.append(len(s))


def main():
    var lengths = List[Int]()
    record_length(String("hello"), lengths)
    record_length(String("hi"), lengths)
    print(lengths[0])
    print(lengths[1])
