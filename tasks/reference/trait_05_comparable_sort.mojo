struct Person(Copyable, Movable, Comparable):
    var age: Int

    fn __init__(out self, age: Int):
        self.age = age

    fn __lt__(self, other: Self) -> Bool:
        return self.age < other.age

    fn __le__(self, other: Self) -> Bool:
        return self.age <= other.age

    fn __gt__(self, other: Self) -> Bool:
        return self.age > other.age

    fn __ge__(self, other: Self) -> Bool:
        return self.age >= other.age

    fn __eq__(self, other: Self) -> Bool:
        return self.age == other.age

    fn __ne__(self, other: Self) -> Bool:
        return self.age != other.age


def main():
    var people = List[Person]()
    people.append(Person(30))
    people.append(Person(10))
    people.append(Person(20))
    sort(people)
    for i in range(len(people)):
        print(people[i].age)
