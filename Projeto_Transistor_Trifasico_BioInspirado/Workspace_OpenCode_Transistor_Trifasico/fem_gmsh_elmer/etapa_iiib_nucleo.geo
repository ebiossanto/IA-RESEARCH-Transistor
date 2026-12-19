// ============================================================================
// Etapa III-b (plano TVT-3C/N): PORTAS ISOLADAS — mesmo nucleo de Reuleaux da
// Etapa III, mas com pilha HfO2 (50 nm, Etapa II-A) entre metal e Si nos
// eletrodos de controle. Mecanismo teste: barreira eletrostatica MOS ->
// resposta NAO-linear de I_k(Vx,Vy) (teste da especificacao softmax).
//
// Escala: R_tri = 2 um (faixa L = 0,2-2 um da Etapa IV do plano) — em 110 um
// a depletacao do gate (~0,3 um) seria ~0,2% do dispositivo, abaixo do ruido
// do solver. N_D = 1e15 cm^-3 (mesmo da Etapa III).
//
// UNIDADES: comprimentos em CM (constantes fisicas do DEVSIM em CGS-cm:
// eps0=8,85e-14 F/cm, q=1,6e-19 C, V_t=0,0259 V). Malha anteriormente em
// numeros-um (R=2,0) fazia o DEVSIM tratar o nucleo como 2 cm -> C_ox 1e4x
// pequeno e lambda_D=1,3e-5 cm nao resolvido (lc=4e-6 apos correcao) ->
// superficie do Si prendida, porta sem efeito (Etapa III-b KPI FAIL).
//
// Gerar malha para o DEVSIM:
//   gmsh -2 etapa_iiib_nucleo.geo -o malha_etapa_iiib.msh -format msh2 -nopopup
//
// Physical Groups (mapeados no DEVSIM via add_gmsh_region/contact/interface):
//   Si    = superficie do nucleo (semicondutor)
//   Ox    = faixas de HfO2 nas laterais dos portões (superficies 11, 12)
//   d0,d1,d2 = arcos dos vertices (drenos)                 [regiao si]
//   src   = lado superior (Line 30) -> FONTE ohmica        [regiao si]
//   if_ox = interface Si/Ox (Lines 31, 32) -> interface DEVSIM
//   gx    = face externa da faixa esquerda (portao Vx)     [regiao ox]
//   gy    = face externa da faixa inferior (portao Vy)     [regiao ox]
//   paredes das faixas (41,43,44,46): SEM physical -> Neumann
// ============================================================================
SetFactory("OpenCASCADE");

R_tri = 2.0e-4;      // 2 um (centro -> vertice teorico), em cm
r_v   = 25.0/110.0 * R_tri;   // mesmo r_v/R_tri da Etapa III (0,4545 um)
t_ox  = 5.0e-6;      // HfO2 50 nm (mesma pilha do II-A), em cm
lc_fine = 4.0e-6;    // malha nos contatos/interface/faixas: 40 nm (cm)
lc_coarse = 2.0e-5;  // malha no interior do Si: 200 nm (cm)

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
Point(41) = {xL - t_ox, yA1, 0, lc_fine};
Point(42) = {xL - t_ox, yB2, 0, lc_fine};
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
Point(44) = {A2x + t_ox * Sin(Pi/6.0), A2y - t_ox * Cos(Pi/6.0), 0, lc_fine};
Point(45) = {B0x + t_ox * Sin(Pi/6.0), B0y - t_ox * Cos(Pi/6.0), 0, lc_fine};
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
MeshSize{ PointsOf{ Surface{11, 12}; } } = lc_fine;
MeshSize{ PointsOf{ Curve{30, 31, 32, 33, 34, 35}; } } = lc_fine;
Mesh.MeshSizeMax = lc_coarse;
