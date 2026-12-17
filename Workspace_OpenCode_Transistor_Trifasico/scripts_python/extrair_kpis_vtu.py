"""Extrai KPIs dos .vtu (formato appended/raw) gerados pelo Elmer FEM.

Uso:
    python extrair_kpis_vtu.py            # T-03 + T-04
    python extrair_kpis_vtu.py <arquivo.vtu> <nome_do_array>
"""
import math
import re
import struct
import sys
from pathlib import Path

BASE = Path(r"D:\Transistor\Workspace_OpenCode_Transistor_Trifasico\resultados")
VTU4 = BASE / "etapa_04" / "termica_ponte_dupla_t0001.vtu"
VTU3 = BASE / "etapa_03" / "eletrostatica_vertices_t0001.vtu"


def ler_vtu(caminho: Path):
    """Retorna {nome_array: lista de floats} de um VTK XML com AppendedData raw."""
    data = caminho.read_bytes()
    m = re.search(rb'<AppendedData[^>]*encoding="raw"[^>]*>\s*_', data)
    if not m:
        raise ValueError("AppendedData raw nao encontrado")
    inicio = m.end()
    fim = data.index(b"</AppendedData>", inicio)
    blob = data[inicio:fim]

    header = data[:m.start()].decode("utf-8", errors="ignore")
    arrays = {}
    for tag in re.findall(r"<DataArray[^>]*>", header):
        nome = re.search(r'Name="([^"]+)"', tag)
        nome = nome.group(1) if nome else "_anon_" + str(len(arrays))
        offset = int(re.search(r'offset="(\d+)"', tag).group(1))
        ncomp = re.search(r'NumberOfComponents="(\d+)"', tag)
        ncomp = int(ncomp.group(1)) if ncomp else 1
        tipo = re.search(r'type="(\w+)"', tag).group(1)
        fmt = re.search(r'format="(\w+)"', tag).group(1)
        if fmt != "appended":
            continue
        # cada bloco appended comeca com um Int32 (tamanho em bytes) seguido dos dados
        nbytes = struct.unpack_from("<i", blob, offset)[0]
        dados = blob[offset + 4: offset + 4 + nbytes]
        if tipo == "Float64":
            vals = list(struct.unpack(f"<{nbytes // 8}d", dados))
        elif tipo == "Int32":
            vals = list(struct.unpack(f"<{nbytes // 4}i", dados))
        else:
            vals = []
        arrays[nome] = (vals, ncomp)
    return arrays


def main():
    if len(sys.argv) >= 3:
        alvos = [(Path(sys.argv[1]), sys.argv[2])]
    else:
        alvos = [(VTU4, "temperature"), (VTU3, "electric field")]

    for caminho, nome in alvos:
        arrays = ler_vtu(caminho)
        if nome not in arrays:
            print(f"[{caminho.name}] '{nome}' nao encontrado; disponiveis: {list(arrays)}")
            continue
        vals, ncomp = arrays[nome]
        if nome == "temperature":
            print(f"[T-04] Temperature: min={min(vals):.2f} K ({min(vals)-273.15:.2f} C) | "
                  f"max={max(vals):.2f} K ({max(vals)-273.15:.2f} C) | "
                  f"mean={sum(vals)/len(vals):.2f} K ({sum(vals)/len(vals)-273.15:.2f} C)")
        elif ncomp == 3:
            mags = [math.sqrt(vals[i]**2 + vals[i+1]**2 + vals[i+2]**2)
                    for i in range(0, len(vals), 3)]
            emax = max(mags)
            print(f"[T-03] |E|max = {emax:.4e} V/m = {emax/1e6:.4f} MV/m = {emax/1e8:.4f} MV/cm "
                  f"(limite HfO2 3.5 MV/cm)")
        else:
            print(f"[{caminho.name}] {nome}: max={max(vals):.6e}")


if __name__ == "__main__":
    main()
