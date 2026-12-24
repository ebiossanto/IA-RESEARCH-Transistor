// ============================================================================
// Etapa IV (plano TVT-3C/N): OTIMIZACAO GEOMETRICA E PARAMETRICA.
// Mesmo nucleo de Reuleaux + faixas HfO2 da Etapa III-b, porem PARAMETRIZADO
// pelo driver scripts_python/etapa_iv_otimizacao.py, que substitui os tokens
// marcas de parametro antes de invocar o gmsh.
//
// Faixas do plano (pág. 9): dopagem 1e14..1e17 cm^-3 · oxido 5..50 nm ·
// comprimento de canal (R_tri) 0,2..2 um · temperatura 250..400 K.
// (Espessura semicondutora 20..100 nm nao varia em 2D: I_k e por cm de
//  espessura -> escala analitica linear, documentado no NEXT_STEPS 1e.)
//
// UNIDADES: comprimentos em CM (constantes fisicas DEVSIM em CGS-cm).
//
// Tokens substituidos pelo driver:
//   5.000000e-05 5.000000e-07 1.000000e-06 5.000000e-06 1.000000e-06
// Malha de referencia (R_tri=2 um, t_ox=50 nm) e identica a da Etapa III-b
// (lc_fine=4e-6, lc_coarse=2e-5, lc_ox=min(lc_fine,t_ox)=4e-6) -> o driver
// reusa malha_etapa_iiib.msh nesse caso, garantindo comparabilidade direta.
//
// Physical Groups (DEVSIM via add_gmsh_region/contact/interface):
//   Si = nucleo · Ox = faixas HfO2 · d0,d1,d2 = drenos · src = fonte
//   if_ox = interface Si/Ox · gx,gy = faces externas dos portoes
// ============================================================================
SetFactory("OpenCASCADE");

R_tri = 5.000000e-05;      // centro -> vertice teorico (cm)
r_v   = 25.0/110.0 * R_tri;   // mesmo r_v/R_tri da Etapa III
t_ox  = 5.000000e-07;       // HfO2 (cm)
lc_fine = 1.000000e-06;    // contatos/fonte/drenos (cm)
lc_coarse = 5.000000e-06; // interior do Si (cm)
lc_ox = 1.000000e-06;       // faixas de oxido + interface Si/ox (cm)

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

// --- Faixas de oxido ---
// Lado esquerdo (Line 31: A_1(21) -> B_2(25), vertical em x = -R_tri/2)
xL  = -R_tri / 2.0;
yA1 = R_tri * Sin(2.0*Pi/3.0) - d_t;    // A_1 (ponta superior da aresta)
yB2 = -R_tri * Sin(2.0*Pi/3.0) + d_t;   // B_2 (ponta inferior da aresta)
Point(41) = {xL - t_ox, yA1, 0, lc_ox};
Point(42) = {xL - t_ox, yB2, 0, lc_ox};
Line(41) = {21, 41};                    // parede A_1 -> A_1'
Line(42) = {41, 42};                    // face externa = portao gx
Line(43) = {42, 25};                    // parede B_2' -> B_2
Curve Loop(501) = {-31, 41, 42, 43};
Plane Surface(11) = {501};

// Lado inferior (Line 32: A_2(22) -> B_0(23), direcao 30 graus)
v2x = R_tri * Cos(4.0*Pi/3.0); v2y = R_tri * Sin(4.0*Pi/3.0);
v0x = R_tri;                   v0y = 0.0;
A2x = v2x + d_t * Cos(Pi/6.0); A2y = v2y + d_t * Sin(Pi/6.0);
B0x = v0x - d_t * Cos(Pi/6.0); B0y = v0y - d_t * Sin(Pi/6.0);
// normal externa = (sin30, -cos30)
Point(44) = {A2x + t_ox * Sin(Pi/6.0), A2y - t_ox * Cos(Pi/6.0), 0, lc_ox};
Point(45) = {B0x + t_ox * Sin(Pi/6.0), B0y - t_ox * Cos(Pi/6.0), 0, lc_ox};
Line(44) = {22, 44};                    // parede A_2 -> A_2'
Line(45) = {44, 45};                    // face externa = portao gy
Line(46) = {45, 23};                    // parede B_0' -> B_0
Curve Loop(511) = {-32, 44, 45, 46};
Plane Surface(12) = {511};

// --- Grupos fisicos (DEVSIM) ---
Physical Surface("Si") = {10};
Physical Surface("Ox") = {11, 12};
Physical Curve("d0") = {33};   // vertice 0 (alpha = 0 graus)
Physical Curve("d1") = {34};   // vertice 1 (alpha = 120 graus)
Physical Curve("d2") = {35};   // vertice 2 (alpha = 240 graus)
Physical Curve("src") = {30};  // lado superior -> fonte
Physical Curve("if_ox") = {31, 32};  // interface Si/oxido
Physical Curve("gx") = {42};   // portao Vx (face externa da faixa esquerda)
Physical Curve("gy") = {45};   // portao Vy (face externa da faixa inferior)

// --- Tamanhos de malha ---
MeshSize{ PointsOf{ Surface{10}; } } = lc_coarse;
MeshSize{ PointsOf{ Curve{30, 33, 34, 35}; } } = lc_fine;
MeshSize{ PointsOf{ Surface{11, 12}; } } = lc_ox;
MeshSize{ PointsOf{ Curve{31, 32}; } } = lc_ox;
Mesh.MeshSizeMax = lc_coarse;
