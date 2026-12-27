// ============================================================================
// Pos-plano G0 Fase B (TVT-3C/N): FONTE CENTRAL SIMETRICA + 3 PORTOES.
//
// Hipotese (NEXT_STEPS 1m): o piso de ~31% do gate G0 e ESTRUTURAL — na
// geometria III-b a fonte ocupa UM lado do triangulo e o dreno oposto
// (d2) fica estrelado em (0,0). Fase B redesenha:
//   - fonte ohmica CENTRAL (disco r_src) -> simetria C3 exata;
//   - 3 faixas de HfO2, UMA POR LADO, portoes g0, g1, g2;
//   - drenos d0, d1, d2 inalterados (arcos dos vertices, alpha_k).
// O deck (etapa_g0b_geometria.py) polariza gk = Vx*cos(a_k)+Vy*sin(a_k)
// (spec do plano sec. 6). Em Vx=Vy=0 todos os portoes em 0 -> C3 ->
// f = (1/3,1/3,1/3) por construcao.
//
// UNIDADES: comprimentos em CM (constantes fisicas DEVSIM em CGS-cm).
//
// Tokens substituidos pelo driver:
//   2.000000e-04 5.000000e-06 2.000000e-05 4.000000e-06 2.000000e-05 4.000000e-06
// Escala de malha IDENTICA a Etapa III-b (lc_fine=4e-6, lc_coarse=2e-5,
// lc_ox=lc_fine=4e-6): qualquer diferenca de erro vs III-b vem da
// GEOMETRIA, nao da malha.
//
// Physical Groups (DEVSIM via add_gmsh_region/contact/interface):
//   Si = nucleo (menos o disco da fonte) · Ox = 3 faixas HfO2
//   d0,d1,d2 = drenos (vertices) · src = fonte central
//   if_ox = interface Si/ox (3 lados) · g0,g1,g2 = faces externas portoes
// ============================================================================
SetFactory("OpenCASCADE");

R_tri = 2.000000e-04;       // centro -> vertice (cm)
r_v   = 25.0/110.0 * R_tri;   // mesmo r_v/R_tri da Etapa III
t_ox  = 5.000000e-06;        // HfO2 (cm)
r_src = 2.000000e-05;       // raio da fonte central (cm)
lc_fine = 4.000000e-06;    // contatos/fonte/drenos (cm)
lc_coarse = 2.000000e-05; // interior do Si (cm)
lc_ox = 4.000000e-06;        // faixas de oxido + interface Si/ox (cm)

// Vertice arredondado: meio-angulo 30 graus (construct identica a III-b/IV)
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
    Line(30 + k) = {20 + k, 23 + kn};                    // A_k -> B_{k+1}
    Circle(33 + k) = {23 + k, 26 + k, 20 + k};           // arco B_k -> A_k
EndFor

Curve Loop(40) = {30, 34, 31, 35, 32, 33};

// --- Fonte central (disco = furo do Si) ---
Point(60) = {0, 0, 0, lc_fine};
Point(61) = {r_src, 0, 0, lc_fine};
Point(62) = {-r_src/2,  r_src*Sqrt(3.0)/2, 0, lc_fine};
Point(63) = {-r_src/2, -r_src*Sqrt(3.0)/2, 0, lc_fine};
Circle(60) = {61, 60, 62};    // 0 grau -> 120 grau
Circle(61) = {62, 60, 63};    // 120 -> 240
Circle(62) = {63, 60, 61};    // 240 -> 360
Curve Loop(50) = {60, 61, 62};

Plane Surface(10) = {40, 50};

// --- 3 faixas de oxido (uma por lado; simetria C3 exata) ---
// Lado k: aresta V_k -> V_{k+1} (curve 30+k), normal externa n = (uy,-ux)
For k In {0:2}
    kn = k + 1;
    If(kn > 2)
        kn = 0;
    EndIf
    ang  = k * 2.0 * Pi / 3.0;
    angN = (k + 1) * 2.0 * Pi / 3.0;
    ux = R_tri * (Cos(angN) - Cos(ang));
    uy = R_tri * (Sin(angN) - Sin(ang));
    ul = Sqrt(ux*ux + uy*uy);
    Ax = R_tri * Cos(ang)  + d_t * ux/ul;   // A_k  (ponta de saida em Vk)
    Ay = R_tri * Sin(ang)  + d_t * uy/ul;
    Bx = R_tri * Cos(angN) - d_t * ux/ul;   // B_k+1 (ponta de chegada)
    By = R_tri * Sin(angN) - d_t * uy/ul;
    nx =  uy / ul;                          // rotacao -90 grau -> externa
    ny = -ux / ul;
    Point(70 + 3*k)     = {Ax + t_ox*nx, Ay + t_ox*ny, 0, lc_ox};  // A'
    Point(71 + 3*k)     = {Bx + t_ox*nx, By + t_ox*ny, 0, lc_ox};  // B'
    Line(80 + 3*k)      = {20 + k, 70 + 3*k};     // parede A -> A'
    Line(81 + 3*k)      = {70 + 3*k, 71 + 3*k};   // face externa = portao g_k
    Line(82 + 3*k)      = {71 + 3*k, 23 + kn};    // parede B' -> B
    // tags de loop espaadas (+10): no OCC, Plane Surface cria wire com
    // tag = loop+1 no mesmo namespace (mesmo motivo do 501/511 da IV)
    Curve Loop(501 + 10*k) = {-(30 + k), 80 + 3*k, 81 + 3*k, 82 + 3*k};
    Plane Surface(11 + k) = {501 + 10*k};
EndFor

// --- Grupos fisicos (DEVSIM) ---
Physical Surface("Si") = {10};
Physical Surface("Ox") = {11, 12, 13};
Physical Curve("d0") = {33};   // vertice 0 (alpha = 0 graus)
Physical Curve("d1") = {34};   // vertice 1 (alpha = 120 graus)
Physical Curve("d2") = {35};   // vertice 2 (alpha = 240 graus)
Physical Curve("src") = {60, 61, 62};      // fonte central
Physical Curve("if_ox") = {30, 31, 32};    // interfaces Si/ox (3 lados)
Physical Curve("g0") = {81};   // portao lado 0 (normal 60 graus)
Physical Curve("g1") = {84};   // portao lado 1 (normal 180 graus)
Physical Curve("g2") = {87};   // portao lado 2 (normal 300 graus)

// --- Tamanhos de malha (ordem: coarse -> finos; ultimo assign vence) ---
MeshSize{ PointsOf{ Surface{10}; } } = lc_coarse;
MeshSize{ PointsOf{ Curve{30, 31, 32, 33, 34, 35, 60, 61, 62}; } } = lc_fine;
MeshSize{ PointsOf{ Surface{11, 12, 13}; } } = lc_ox;
MeshSize{ PointsOf{ Curve{80, 81, 82, 83, 84, 85, 86, 87, 88}; } } = lc_ox;
Mesh.MeshSizeMax = lc_coarse;
