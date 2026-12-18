// ============================================================================
// T-03: Geometria Paramétrica 2D — Núcleo Triangular de Reuleaux Arredondado
// Ferramenta: Gmsh (gmsh -2 nucleo_triangular_reuleaux.geo -o malha.msh)
// Vértices arredondados construídos com arcos Circle (o comando Fillet do
// gmsh só aceita volumes, não superfícies — por isso a construção manual).
// ============================================================================
SetFactory("OpenCASCADE");

// Parâmetros Geométricos (unidades em micrômetros - um)
R_ext = 250.0;        // Raio externo do invólucro dielétrico
R_tri = 110.0;        // Distância do centro ao vértice teórico do triângulo
r_v   = 25.0;         // Raio de arredondamento dos vértices (alívio de campo)
lc_fine = 1.5;        // Refinamento de malha nos vértices (efeito de ponta)
lc_coarse = 12.0;     // Tamanho de malha na periferia

// Construção do vértice arredondado:
//   ângulo interno do triângulo = 60°, meio-ângulo = 30°
//   distância de tangência  d_t = r_v / tan(30°) = r_v*sqrt(3)
//   centro do arco          C   = Vk*(1 - 2*r_v/R_tri)  (bisetriz → origem)
d_t = r_v * Sqrt(3.0);
f_c = 1.0 - 2.0 * r_v / R_tri;

// 1. Invólucro Externo Circular (Referência de Terra / Canais)
Disk(1) = {0, 0, 0, R_ext};

// 2. Núcleo Triangular Equilátero com Vértices Arredondados (Simetria C3)
For k In {0:2}
    ang = k * 2.0 * Pi / 3.0;
    vxp = R_tri * Cos(ang);  vyp = R_tri * Sin(ang);
    angN = (k + 1) * 2.0 * Pi / 3.0;
    vnx = R_tri * Cos(angN); vny = R_tri * Sin(angN);
    angP = (k - 1) * 2.0 * Pi / 3.0;
    vpx = R_tri * Cos(angP); vpy = R_tri * Sin(angP);
    // A_k: ponto de tangência na aresta de SAÍDA de Vk
    ux = vnx - vxp; uy = vny - vyp; ul = Sqrt(ux*ux + uy*uy);
    Point(20 + k) = {vxp + d_t * ux/ul, vyp + d_t * uy/ul, 0, lc_fine};
    // B_k: ponto de tangência na aresta de CHEGADA a Vk
    wx = vxp - vpx; wy = vyp - vpy; wl = Sqrt(wx*wx + wy*wy);
    Point(23 + k) = {vxp - d_t * wx/wl, vyp - d_t * wy/wl, 0, lc_fine};
    // Centro do arco de arredondamento
    Point(26 + k) = {vxp * f_c, vyp * f_c, 0, lc_fine};
EndFor

For k In {0:2}
    kn = k + 1;
    If(kn > 2)
        kn = 0;
    EndIf
    Line(30 + k) = {20 + k, 23 + kn};                    // A_k -> B_{k+1}
    Circle(33 + k) = {23 + k, 26 + k, 20 + k};           // arco B_k -> A_k
EndFor

Curve Loop(40) = {30, 34, 31, 35, 32, 33};
Plane Surface(10) = {40};

// Curvas do eletrodo (fronteira do núcleo) — capturadas antes da diferença
gate[] = Boundary{ Surface{10}; };

// 3. Subtrair o núcleo triangular do domínio dielétrico externo
BooleanDifference(20) = { Surface{1}; Delete; }{ Surface{10}; };

// 4. Definição de Grupos Físicos para o Elmer FEM
// Canais = apenas as curvas EXTERNAS de Surface{20} (exclui as do furo)
b20[] = Boundary{ Surface{20}; };
ext_c[] = {};
For i In {0:#b20()-1}
    inner = 0;
    For j In {0:#gate()-1}
        If(b20(i) == gate(j))
            inner = 1;
        EndIf
    EndFor
    If(inner == 0)
        ext_c[] += {b20(i)};
    EndIf
EndFor

Physical Curve("Eletrodo_Gate_Triangular", 101) = gate[];
Physical Curve("Canais_Estator_Externo", 102)   = ext_c[];
Physical Surface("Dominio_Dieletrico", 201)     = {20};

// 5. Tamanhos de malha: primeiro o grosseiro (domínio), depois o fino (gate)
MeshSize{ PointsOf{ Surface{20}; } } = lc_coarse;
MeshSize{ PointsOf{ Curve{ gate[] }; } } = lc_fine;
Mesh.MeshSizeMax = lc_coarse;
