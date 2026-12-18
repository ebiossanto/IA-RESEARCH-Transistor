"""Etapa II-B — Varredura do raio de arredondamento r_v no Elmer FEM.

Para cada r_v in {5, 15, 30, 50} um:
  1. gera o .geo parametrico (mesma geometria, so r_v muda);
  2. Gmsh -> malha 2D;
  3. ElmerSolver -> campo eletrostatico (15 V no gate, 0 V nos canais);
  4. extrai do VTU: E_max global e E_face (media |E| na face plana do gate,
     distante dos vertices) -> K_e = E_max / E_face.

Criterios (roteiro T-03): K_e <= 1.45 e E_max < 3.5 MV/cm (HfO2).
Saida: resultados/etapa_06/varredura_rv_ke.csv
"""
import csv
import math
import re
import struct
import subprocess
from pathlib import Path

WS = Path(__file__).resolve().parent.parent
GEO_TMPL = WS / "fem_gmsh_elmer" / "nucleo_triangular_reuleaux.geo"
SIF_TMPL = WS / "fem_gmsh_elmer" / "eletrostatica_vertices.sif"
TRAB = WS / "fem_gmsh_elmer" / "varredura_rv"
OUT = WS / "resultados" / "etapa_06"
RV_LISTA = [5.0, 15.0, 30.0, 50.0]
R_TRI = 110.0                      # centro -> vertice teorico (um)
FACE_X = -R_TRI * math.cos(math.pi / 3.0)   # x da face plana = -55 um
X_EXT = 250.0                      # raio do disco externo (um)


def rodar(cmd, cwd):
    r = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True,
                       timeout=300)
    if r.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd)} falhou:\n{r.stderr[-1500:]}")
    return r


def _offset_array(header, bloco_tag, nome=None):
    """Retorna (offset, type) do DataArray pedido dentro de <bloco_tag>."""
    m = re.search(rf"<{bloco_tag}[^>]*>(.*?)</{bloco_tag}>", header, re.S)
    if not m:
        raise ValueError(f"bloco <{bloco_tag}> ausente")
    corpo = m.group(1)
    if nome:
        m2 = re.search(rf'<DataArray[^>]*Name="{nome}"[^>]*>', corpo)
    else:
        m2 = re.search(r"<DataArray[^>]*>", corpo)
    if not m2:
        raise ValueError(f"DataArray {nome} ausente em <{bloco_tag}>")
    tag = m2.group(0)
    off = int(re.search(r'offset="(\d+)"', tag).group(1))
    typ = re.search(r'type="(\w+)"', tag).group(1)
    return off, typ


def _ler_blob(data, m, offset, typ):
    inicio = m.end()
    fim = data.index(b"</AppendedData>", inicio)
    blob = data[inicio:fim]
    nbytes = struct.unpack_from("<i", blob, offset)[0]
    corpo = blob[offset + 4: offset + 4 + nbytes]
    if typ == "Float64":
        return list(struct.unpack(f"<{nbytes // 8}d", corpo))
    if typ == "Int32":
        return list(struct.unpack(f"<{nbytes // 4}i", corpo))
    raise ValueError(f"tipo {typ}")


def ler_vtu_completo(caminho):
    """Retorna (coords Nx3, campo Nx3, triangulos [t0,t1,t2...])."""
    data = caminho.read_bytes()
    m = re.search(rb'<AppendedData[^>]*encoding="raw"[^>]*>\s*_', data)
    header = data[:m.start()].decode("utf-8", errors="ignore")
    off_pts, t_pts = _offset_array(header, "Points")
    off_conn, t_conn = _offset_array(header, "Cells", "connectivity")
    off_off, t_off = _offset_array(header, "Cells", "offsets")
    off_typ, t_typ = _offset_array(header, "Cells", "types")
    # campo eletrico: procurar DataArray Name="electric field"
    m_ef = re.search(r'<DataArray[^>]*Name="electric field"[^>]*>', header)
    off_ef = int(re.search(r'offset="(\d+)"', m_ef.group(0)).group(1))
    t_ef = re.search(r'type="(\w+)"', m_ef.group(0)).group(1)
    pts = _ler_blob(data, m, off_pts, t_pts)
    conn = _ler_blob(data, m, off_conn, t_conn)
    offs = _ler_blob(data, m, off_off, t_off)
    tipos = _ler_blob(data, m, off_typ, t_typ)
    ef = _ler_blob(data, m, off_ef, t_ef)
    coords = [(pts[i], pts[i + 1]) for i in range(0, len(pts), 3)]
    campo = [(ef[i], ef[i + 1], ef[i + 2]) for i in range(0, len(ef), 3)]
    # separar triangulos (VTK_TRIANGLE=5) das linhas (VTK_LINE=3)
    triangulos = []
    base = 0
    for k, t in enumerate(tipos):
        fim = offs[k]
        if t == 5:
            triangulos.extend(conn[base:fim])
        base = fim
    return coords, campo, triangulos


def extrair_ke(vtu):
    coords, campo, triangulos = ler_vtu_completo(vtu)
    # escala: detectar um vs m
    xmax = max(abs(x) for x, _ in coords)
    escala = 1.0 if xmax > 1.0 else 1e-6
    # fronteira: nos usados por poucos triangulos (interior usa ~6)
    uso = [0] * len(coords)
    for i in range(0, len(triangulos), 3):
        for k in range(3):
            uso[triangulos[i + k]] += 1
    front = [u <= 3 for u in uso]
    # face plana do gate: x = -55 um, |y| < 100 um (exclui disco: |y| ~ 244)
    tol_x = 1e-3 * escala
    alvo = [i for i, (x, y) in enumerate(coords)
            if front[i]
            and abs(x - FACE_X * escala) < tol_x
            and abs(y) < 100.0 * escala]
    if not alvo:
        raise RuntimeError("nenhum no da face plana encontrado")
    e_face = sum(math.sqrt(sum(c ** 2 for c in campo[i])) for i in alvo) / len(alvo)
    e_max = max(math.sqrt(sum(c ** 2 for c in v)) for v in campo)
    return e_max, e_face, len(alvo), escala


def processar(rv):
    d = TRAB / f"rv_{rv:g}"
    d.mkdir(parents=True, exist_ok=True)
    # 1. geo parametrico
    geo_txt = GEO_TMPL.read_text(encoding="utf-8")
    geo_txt = re.sub(r"r_v\s*=\s*[\d.]+;", f"r_v   = {rv};", geo_txt, count=1)
    (d / "geometria.geo").write_text(geo_txt, encoding="utf-8")
    # 2. malha
    rodar(["gmsh", "-2", "geometria.geo", "-o", "malha.msh", "-nopopup"], d)
    rodar(["ElmerGrid", "14", "2", "malha.msh", "-autoclean"], d)
    # 3. caso Elmer
    sif = SIF_TMPL.read_text(encoding="utf-8")
    sif = sif.replace('Mesh DB "." "malha"', 'Mesh DB "." "malha"')
    sif = sif.replace('../resultados/etapa_03', './results')
    (d / "caso.sif").write_text(sif, encoding="utf-8")
    (d / "results").mkdir(exist_ok=True)
    rodar(["ElmerSolver", "caso.sif"], d)
    # 4. extracao
    vtu = d / "results" / "eletrostatica_vertices_t0001.vtu"
    if not vtu.exists():
        candidatos = sorted((d / "results").glob("*.vtu"))
        if not candidatos:
            raise RuntimeError("VTU nao gerado")
        vtu = candidatos[-1]
    return extrair_ke(vtu)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    linhas = []
    for rv in RV_LISTA:
        e_max, e_face, n_face, escala = processar(rv)
        ke = e_max / e_face
        ke_ok = "PASS" if ke <= 1.45 else "FAIL"
        campo_ok = "PASS" if e_max / 1e8 <= 3.5 else "FAIL"
        linhas.append({
            "r_v_um": rv,
            "E_max_Vm": f"{e_max:.6e}",
            "E_face_Vm": f"{e_face:.6e}",
            "K_e": f"{ke:.4f}",
            "K_criterio_le_1_45": ke_ok,
            "E_max_MVcm": f"{e_max / 1e8:.6f}",
            "E_criterio_le_3_5": campo_ok,
            "nos_face": n_face,
        })
        print(f"r_v={rv:>4} um | E_max={e_max:.4e} V/m | E_face={e_face:.4e} "
              f"| K_e={ke:.3f} [{ke_ok}] | E_max={e_max / 1e8:.4f} MV/cm "
              f"[{campo_ok}]")
    caminho = OUT / "varredura_rv_ke.csv"
    with open(caminho, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(linhas[0]))
        w.writeheader()
        w.writerows(linhas)
    print(f"gravado: {caminho}")
    ok = all(l["K_criterio_le_1_45"] == "PASS" for l in linhas)
    print("KPI Etapa II-B (K_e <= 1.45 em todos os r_v):",
          "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
