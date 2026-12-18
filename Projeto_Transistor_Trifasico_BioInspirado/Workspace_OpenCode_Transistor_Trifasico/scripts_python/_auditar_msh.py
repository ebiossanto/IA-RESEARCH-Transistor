import sys

path = sys.argv[1] if len(sys.argv) > 1 else "malha.msh"
lines = open(path, encoding="utf-8", errors="ignore").read().splitlines()

i = lines.index("$Elements")
print("elements header:", lines[i + 1])
n = int(lines[i + 1].split()[0])
j = i + 2
for b in range(n):
    hdr = lines[j].split()
    dim, tag, typ, cnt = int(hdr[0]), int(hdr[1]), int(hdr[2]), int(hdr[3])
    print(f"  block: dim={dim} entity={tag} type={typ} count={cnt}")
    j += 1 + cnt

i = lines.index("$Entities")
hdr = lines[i + 1].split()
np_, nc, ns = int(hdr[0]), int(hdr[1]), int(hdr[2])
j = i + 2
j += np_
for k in range(nc):
    p = lines[j].split()
    nphys = int(p[7])
    if nphys:
        print("curve", p[0], "phys", p[8:8 + nphys])
    j += 1
for k in range(ns):
    p = lines[j].split()
    nphys = int(p[7])
    print("surface", p[0], "phys", p[8:8 + nphys] if nphys else "NENHUM")
    j += 1
