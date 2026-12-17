// ============================================================================
// T-04: Geometria 3D Coaxial — Ponte Triangular Dupla (Empilhamento Térmico)
// Ferramenta: Gmsh (gmsh -3 ponte_dupla_3d_termica.geo -o malha_3d.msh)
// Camadas (de baixo para cima):
//   1. Substrato Dissipador Cerâmico AlN (Nitreto de Alumínio)
//   2. Núcleo Inferior (Low-Side SiC)      — rotacionado 180°
//   3. Camada Isolante Inter-Núcleos (h-BN)
//   4. Núcleo Superior (High-Side SiC)
// Vértices arredondados via arcos Circle (Fillet do gmsh só aceita volumes).
// BooleanFragments gera interfaces conformais para o fluxo de calor do Elmer.
// ============================================================================
SetFactory("OpenCASCADE");

// Dimensões em milímetros (mm) para análise térmica de potência
R_sub   = 5.0;      // Raio do substrato cerâmico dissipador (mm)
R_tri   = 2.2;      // Raio dos vértices do prisma triangular (mm)
r_v     = 0.45;     // Raio de arredondamento dos vértices (mm)

h_aln   = 0.60;     // Espessura do substrato AlN (mm)
h_low   = 0.25;     // Espessura do núcleo inferior Low-Side (mm)
h_iso   = 0.05;     // Espessura do dielétrico inter-núcleos (mm)
h_high  = 0.25;     // Espessura do núcleo superior High-Side (mm)

lc_core = 0.15;     // Malha refinada nos núcleos ativos
lc_sub  = 0.45;     // Malha no substrato AlN

// Geometria do vértice arredondado (mesmo modelo do T-03, escala mm)
d_t = r_v * Sqrt(3.0);            // distância de tangência (meio-ângulo 30°)
f_c = 1.0 - 2.0 * r_v / R_tri;    // centro do arco = Vk * f_c

// 1. Substrato Cerâmico Inferior (AlN) — disco extrudado
//    A superfície de origem (tag 900) fica como FACE INFERIOR (base dissipador)
Disk(900) = {0, 0, 0, R_sub};
out_s[] = Extrude {0, 0, h_aln} { Surface{900}; };
vol_sub = out_s[1];   // out_s[0]=topo, out_s[1]=volume, out_s[2]=lateral

// Macro auxiliar: cria prisma triangular arredondado em z0 com altura dz
Function CriarPrismaTriangular
    For k In {0:2}
        ang = k * 2.0 * Pi / 3.0 + rot_offset;
        vxp = R_tri * Cos(ang);  vyp = R_tri * Sin(ang);
        angN = (k + 1) * 2.0 * Pi / 3.0 + rot_offset;
        vnx = R_tri * Cos(angN); vny = R_tri * Sin(angN);
        angP = (k - 1) * 2.0 * Pi / 3.0 + rot_offset;
        vpx = R_tri * Cos(angP); vpy = R_tri * Sin(angP);
        // A_k: tangência na aresta de SAÍDA de Vk
        ux = vnx - vxp; uy = vny - vyp; ul = Sqrt(ux*ux + uy*uy);
        Point(base_id + k) = {vxp + d_t * ux/ul, vyp + d_t * uy/ul, z0, lc_core};
        // B_k: tangência na aresta de CHEGADA a Vk
        wx = vxp - vpx; wy = vyp - vpy; wl = Sqrt(wx*wx + wy*wy);
        Point(base_id + 3 + k) = {vxp - d_t * wx/wl, vyp - d_t * wy/wl, z0, lc_core};
        // Centro do arco de arredondamento
        Point(base_id + 6 + k) = {vxp * f_c, vyp * f_c, z0, lc_core};
    EndFor
    For k In {0:2}
        kn = k + 1;
        If(kn > 2)
            kn = 0;
        EndIf
        Line(base_id + 10 + k) = {base_id + k, base_id + 3 + kn};   // A_k -> B_{k+1}
        Circle(base_id + 13 + k) = {base_id + 3 + k, base_id + 6 + k, base_id + k};
    EndFor
    Curve Loop(base_id + 16) = {base_id+10, base_id+14, base_id+11,
                                base_id+15, base_id+12, base_id+13};
    Plane Surface(base_id + 17) = {base_id + 16};
    out_p[] = Extrude {0, 0, dz} { Surface{base_id + 17}; };
    vol_criado = out_p[1];   // out_p[0]=topo, out_p[1]=volume, laterais a partir de [2]
Return

// 2. Núcleo Inferior (Low-Side — rotacionado 180° = Pi rad)
z0 = h_aln; dz = h_low; rot_offset = Pi; base_id = 100;
Call CriarPrismaTriangular;
vol_low = vol_criado;

// 3. Camada Isolante Inter-Núcleos (h-BN)
z0 = h_aln + h_low; dz = h_iso; rot_offset = 0.0; base_id = 200;
Call CriarPrismaTriangular;
vol_iso = vol_criado;

// 4. Núcleo Superior (High-Side — 0°)
z0 = h_aln + h_low + h_iso; dz = h_high; rot_offset = 0.0; base_id = 300;
Call CriarPrismaTriangular;
vol_high = vol_criado;

// Grupos Físicos de Volume ANTES da fragmentação (o gmsh propaga para os
// fragmentos resultantes — validado empiricamente)
Physical Volume("Substrato_AlN", 1)         = {vol_sub};
Physical Volume("Nucleo_LowSide_SiC", 2)    = {vol_low};
Physical Volume("Isolante_InterNucleo", 3)  = {vol_iso};
Physical Volume("Nucleo_HighSide_SiC", 4)   = {vol_high};

// Unir interfaces conformalmente (BooleanFragments) para continuidade do
// fluxo de calor entre as camadas empilhadas
BooleanFragments{ Volume{vol_sub, vol_low, vol_iso, vol_high}; Delete; }{}

// Superfícies de Contorno DEPOIS da fragmentação:
//  - Base do dissipador: disco z≈0 (tag original 900 é renumerada pela
//    fragmentação → seleção geométrica por bounding box)
//  - Convecção = fronteira EXTERNA do conjunto, menos a base
eps_bb = 1.0e-4;
base_s[] = Surface In BoundingBox{-R_sub-eps_bb, -R_sub-eps_bb, -eps_bb,
                                  R_sub+eps_bb,  R_sub+eps_bb,  eps_bb};
Physical Surface("Base_Dissipador_AlN", 101) = base_s[];
vols[] = Volume{:};
ext[] = CombinedBoundary{ Volume{vols[]}; };
convec[] = {};
For i In {0:#ext()-1}
    dentro = 0;
    For b In {0:#base_s()-1}
        If(ext(i) == base_s(b))
            dentro = 1;
        EndIf
    EndFor
    If(dentro == 0)
        convec[] += {ext(i)};
    EndIf
EndFor
Physical Surface("Superficies_Conveccao", 102) = convec[];

// Campo de tamanho de malha: refinado nos núcleos (z >= h_aln), grosseiro
// no substrato — independente de tags alteradas pela fragmentação
Field[1] = Box;
Field[1].VIn = lc_core;
Field[1].VOut = lc_sub;
Field[1].XMin = -6.0; Field[1].XMax = 6.0;
Field[1].YMin = -6.0; Field[1].YMax = 6.0;
Field[1].ZMin = h_aln - 0.02; Field[1].ZMax = 3.0;
Field[1].Thickness = 0.05;
Background Field = 1;
