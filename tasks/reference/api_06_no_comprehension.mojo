def main():
    var squares = List[Int]()
    for i in range(1, 6):
        squares.append(i * i)
    for i in range(len(squares)):
        print(squares[i])
