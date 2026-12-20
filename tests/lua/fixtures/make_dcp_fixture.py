import struct, sys
# Writes a DroneCamPro AutoMove v6 record: 4 frames, car driving +z at 20 m/s,
# camera 2 m to the car's LEFT (AC: cross(look, up) = left = -x here), 1 m up, 5 m behind.
out = bytearray()
n = 4
out += struct.pack('<bi', 6, n)
out += struct.pack('<d', 12345.0)
for i in range(n):
    t = i * 0.5
    car = (0.0, 0.3, 20.0 * t)
    cam = (car[0] - 2.0, car[1] + 1.0, car[2] - 5.0)
    look = (0.0, 0.0, 1.0); up = (0.0, 1.0, 0.0); side = (-1.0, 0.0, 0.0)
    out += struct.pack('<dd', t, 0.5)
    rows = [side + (0.0,), up + (0.0,), look + (0.0,), cam + (1.0,)]
    for r in rows: out += struct.pack('<dddd', *r)
    out += struct.pack('<8h', *([0] * 8))
    out += struct.pack('<b', 1)
    out += struct.pack('<ddd', *car)
    out += struct.pack('<bbb', 1, 1, 2)
    out += struct.pack('<10d', 0, 0, 0, 0, 0, 0, 0, 0, 42.0 + i, -1)
    out += struct.pack('<b', 0)
    out += struct.pack('<ddd', *look) + struct.pack('<ddd', *up) + struct.pack('<ddd', *side)
open(sys.argv[1], 'wb').write(out)
print(len(out))
