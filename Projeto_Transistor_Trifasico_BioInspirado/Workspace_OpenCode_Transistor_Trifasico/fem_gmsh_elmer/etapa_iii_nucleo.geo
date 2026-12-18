// ============================================================================
// Etapa III (plano TVT-3C/N): Núcleo triangular de Reuleaux como REGIAO
// SEMICONDUCTORA com 3 drenos (arcos de vertice) + 2 eletrodos de controle.
//
// Gerar malha para o DEVSIM:
//   gmsh -2 etapa_iii_nucleo.geo -o malha_etapa_iii.msh -format msh2 -nopopup
//
// Physical Groups (mapeados no DEVSIM via add_gmsh_region/add_gmsh_contact):
//   Si  = superficie do nucleo (regiao de fonte compartilhada)
//   d0  = arco do vertice k=0 (alpha = 0 graus)
//   d1  = arco do vertice k=1 (alpha = 120 graus)
//   d2  = arco do vertice k=2 (alpha = 240 graus)
//   vx  = lado esquerdo (normal -x)      -> eletrodo de controle Vx
//   vy  = lado inferior (normal ~-60)    -> eletrodo de controle Vy
//   lado superior (Line 30): SEM physical -> fronteira isolada (Neumann)
// ============================================================================
SetFactory("OpenCASCADE");

R_tri = 110.0;        // centro -> vertice teorico (um)
r_v   = 25.0;         // raio de arredondamento dos vertices (um)
lc_fine = 2.5;        // malha nos contatos
lc_coarse = 6.0;      // malha no interior

// Vertice arredondado: meio-angulo 30 graus
d_t = r_v * Sqrt(3.0);
f_c = 1.0 - 2.0 * r_v / R_tri;

For k In {0:2}
    ang = k * 2.0 * Pi / 3.0;
    vxp = R_tri * Cos(ang);  vyp = R_tri * Sin(ang);
    angN = (k + 1) * 2.0 * Pi / 3.0;
    vnx = R_tri * Cos(angN); vny = R_tri * Sin(angN);
    angP = (k - 1) * 2.0 * Pi / 3.0;
    vpx = R_tri * Cos(angP); vpy = R_tri * Sin(angP);
    // A_k: tangencia na aresta de SAIDA de Vk
    ux = vnx - vxp; uy = vny - vyp; ul = Sqrt(ux*ux + uy*uy);
    Point(20 + k) = {vxp + d_t * ux/ul, vyp + d_t * uy/ul, 0, lc_fine};
    // B_k: tangencia na aresta de CHEGADA a Vk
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
    Line(30 + k) = {20 + k, 23 + kn};                    // A_k -> B_{k+1} (lados)
    Circle(33 + k) = {23 + k, 26 + k, 20 + k};           // arco B_k -> A_k (vertice k)
EndFor

Curve Loop(40) = {30, 34, 31, 35, 32, 33};
Plane Surface(10) = {40};

// --- Grupos fisicos (DEVSIM) ---
Physical Surface("Si") = {10};
Physical Curve("d0") = {33};   // vertice 0 (alpha = 0 graus)
Physical Curve("d1") = {34};   // vertice 1 (alpha = 120 graus)
Physical Curve("d2") = {35};   // vertice 2 (alpha = 240 graus)
Physical Curve("vx") = {31};   // lado esquerdo  (normal -x)
Physical Curve("vy") = {32};   // lado inferior
// Line 30 (lado superior): isolada por ausencia de Physical Curve

// --- Tamanhos de malha ---
MeshSize{ PointsOf{ Surface{10}; } } = lc_coarse;
MeshSize{ PointsOf{ Curve{33, 34, 35, 31, 32}; } } = lc_fine;
Mesh.MeshSizeMax = lc_coarse;
