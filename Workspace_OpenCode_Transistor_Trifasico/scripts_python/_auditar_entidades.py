import sys

path = sys.argv[1] if len(sys.argv) > 1 else "fem_gmsh_elmer/malha_3d.msh"
lines = open(path, encoding="utf-8", errors="ignore").read().splitlines()

i = lines.index("$Entities")
hdr = lines[i + 1].split()
np_, nc, ns, nv = map(int, hdr[:4])
j = i + 2
j += np_
for k in range(nc):
    p = lines[j].split()
    n = int(p[7])
    if n:
        print("curve", p[0], "phys", p[8:8 + n])
    j += 1
for k in range(ns):
    p = lines[j].split()
    n = int(p[7])
    if n:
        print("surface", p[0], "phys", p[8:8 + n], "bbox", p[1:7])
    j += 1
for k in range(nv):
    p = lines[j].split()
    n = int(p[7])
    print("vol", p[0], "phys", p[8:8 + n] if n else "NENHUM",
          "zmin", p[3], "zmax", p[6])
    j += 1
