struct Temp(Writable):
    var celsius: Float64

    fn __init__(out self, celsius: Float64):
        self.celsius = celsius

    fn write_to[W: Writer](self, mut writer: W):
        writer.write(Int(self.celsius), "C")


def main():
    var t = Temp(21.0)
    print(t)
