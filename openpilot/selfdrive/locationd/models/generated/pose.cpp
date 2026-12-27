#include "pose.h"

namespace {
#define DIM 18
#define EDIM 18
#define MEDIM 18
typedef void (*Hfun)(double *, double *, double *);
const static double MAHA_THRESH_4 = 7.814727903251177;
const static double MAHA_THRESH_10 = 7.814727903251177;
const static double MAHA_THRESH_13 = 7.814727903251177;
const static double MAHA_THRESH_14 = 7.814727903251177;

/******************************************************************************
 *                      Code generated with SymPy 1.14.0                      *
 *                                                                            *
 *              See http://www.sympy.org/ for more information.               *
 *                                                                            *
 *                         This file is part of 'ekf'                         *
 ******************************************************************************/
void err_fun(double *nom_x, double *delta_x, double *out_1971830202166178046) {
   out_1971830202166178046[0] = delta_x[0] + nom_x[0];
   out_1971830202166178046[1] = delta_x[1] + nom_x[1];
   out_1971830202166178046[2] = delta_x[2] + nom_x[2];
   out_1971830202166178046[3] = delta_x[3] + nom_x[3];
   out_1971830202166178046[4] = delta_x[4] + nom_x[4];
   out_1971830202166178046[5] = delta_x[5] + nom_x[5];
   out_1971830202166178046[6] = delta_x[6] + nom_x[6];
   out_1971830202166178046[7] = delta_x[7] + nom_x[7];
   out_1971830202166178046[8] = delta_x[8] + nom_x[8];
   out_1971830202166178046[9] = delta_x[9] + nom_x[9];
   out_1971830202166178046[10] = delta_x[10] + nom_x[10];
   out_1971830202166178046[11] = delta_x[11] + nom_x[11];
   out_1971830202166178046[12] = delta_x[12] + nom_x[12];
   out_1971830202166178046[13] = delta_x[13] + nom_x[13];
   out_1971830202166178046[14] = delta_x[14] + nom_x[14];
   out_1971830202166178046[15] = delta_x[15] + nom_x[15];
   out_1971830202166178046[16] = delta_x[16] + nom_x[16];
   out_1971830202166178046[17] = delta_x[17] + nom_x[17];
}
void inv_err_fun(double *nom_x, double *true_x, double *out_1217412835860209908) {
   out_1217412835860209908[0] = -nom_x[0] + true_x[0];
   out_1217412835860209908[1] = -nom_x[1] + true_x[1];
   out_1217412835860209908[2] = -nom_x[2] + true_x[2];
   out_1217412835860209908[3] = -nom_x[3] + true_x[3];
   out_1217412835860209908[4] = -nom_x[4] + true_x[4];
   out_1217412835860209908[5] = -nom_x[5] + true_x[5];
   out_1217412835860209908[6] = -nom_x[6] + true_x[6];
   out_1217412835860209908[7] = -nom_x[7] + true_x[7];
   out_1217412835860209908[8] = -nom_x[8] + true_x[8];
   out_1217412835860209908[9] = -nom_x[9] + true_x[9];
   out_1217412835860209908[10] = -nom_x[10] + true_x[10];
   out_1217412835860209908[11] = -nom_x[11] + true_x[11];
   out_1217412835860209908[12] = -nom_x[12] + true_x[12];
   out_1217412835860209908[13] = -nom_x[13] + true_x[13];
   out_1217412835860209908[14] = -nom_x[14] + true_x[14];
   out_1217412835860209908[15] = -nom_x[15] + true_x[15];
   out_1217412835860209908[16] = -nom_x[16] + true_x[16];
   out_1217412835860209908[17] = -nom_x[17] + true_x[17];
}
void H_mod_fun(double *state, double *out_1484406846310930653) {
   out_1484406846310930653[0] = 1.0;
   out_1484406846310930653[1] = 0.0;
   out_1484406846310930653[2] = 0.0;
   out_1484406846310930653[3] = 0.0;
   out_1484406846310930653[4] = 0.0;
   out_1484406846310930653[5] = 0.0;
   out_1484406846310930653[6] = 0.0;
   out_1484406846310930653[7] = 0.0;
   out_1484406846310930653[8] = 0.0;
   out_1484406846310930653[9] = 0.0;
   out_1484406846310930653[10] = 0.0;
   out_1484406846310930653[11] = 0.0;
   out_1484406846310930653[12] = 0.0;
   out_1484406846310930653[13] = 0.0;
   out_1484406846310930653[14] = 0.0;
   out_1484406846310930653[15] = 0.0;
   out_1484406846310930653[16] = 0.0;
   out_1484406846310930653[17] = 0.0;
   out_1484406846310930653[18] = 0.0;
   out_1484406846310930653[19] = 1.0;
   out_1484406846310930653[20] = 0.0;
   out_1484406846310930653[21] = 0.0;
   out_1484406846310930653[22] = 0.0;
   out_1484406846310930653[23] = 0.0;
   out_1484406846310930653[24] = 0.0;
   out_1484406846310930653[25] = 0.0;
   out_1484406846310930653[26] = 0.0;
   out_1484406846310930653[27] = 0.0;
   out_1484406846310930653[28] = 0.0;
   out_1484406846310930653[29] = 0.0;
   out_1484406846310930653[30] = 0.0;
   out_1484406846310930653[31] = 0.0;
   out_1484406846310930653[32] = 0.0;
   out_1484406846310930653[33] = 0.0;
   out_1484406846310930653[34] = 0.0;
   out_1484406846310930653[35] = 0.0;
   out_1484406846310930653[36] = 0.0;
   out_1484406846310930653[37] = 0.0;
   out_1484406846310930653[38] = 1.0;
   out_1484406846310930653[39] = 0.0;
   out_1484406846310930653[40] = 0.0;
   out_1484406846310930653[41] = 0.0;
   out_1484406846310930653[42] = 0.0;
   out_1484406846310930653[43] = 0.0;
   out_1484406846310930653[44] = 0.0;
   out_1484406846310930653[45] = 0.0;
   out_1484406846310930653[46] = 0.0;
   out_1484406846310930653[47] = 0.0;
   out_1484406846310930653[48] = 0.0;
   out_1484406846310930653[49] = 0.0;
   out_1484406846310930653[50] = 0.0;
   out_1484406846310930653[51] = 0.0;
   out_1484406846310930653[52] = 0.0;
   out_1484406846310930653[53] = 0.0;
   out_1484406846310930653[54] = 0.0;
   out_1484406846310930653[55] = 0.0;
   out_1484406846310930653[56] = 0.0;
   out_1484406846310930653[57] = 1.0;
   out_1484406846310930653[58] = 0.0;
   out_1484406846310930653[59] = 0.0;
   out_1484406846310930653[60] = 0.0;
   out_1484406846310930653[61] = 0.0;
   out_1484406846310930653[62] = 0.0;
   out_1484406846310930653[63] = 0.0;
   out_1484406846310930653[64] = 0.0;
   out_1484406846310930653[65] = 0.0;
   out_1484406846310930653[66] = 0.0;
   out_1484406846310930653[67] = 0.0;
   out_1484406846310930653[68] = 0.0;
   out_1484406846310930653[69] = 0.0;
   out_1484406846310930653[70] = 0.0;
   out_1484406846310930653[71] = 0.0;
   out_1484406846310930653[72] = 0.0;
   out_1484406846310930653[73] = 0.0;
   out_1484406846310930653[74] = 0.0;
   out_1484406846310930653[75] = 0.0;
   out_1484406846310930653[76] = 1.0;
   out_1484406846310930653[77] = 0.0;
   out_1484406846310930653[78] = 0.0;
   out_1484406846310930653[79] = 0.0;
   out_1484406846310930653[80] = 0.0;
   out_1484406846310930653[81] = 0.0;
   out_1484406846310930653[82] = 0.0;
   out_1484406846310930653[83] = 0.0;
   out_1484406846310930653[84] = 0.0;
   out_1484406846310930653[85] = 0.0;
   out_1484406846310930653[86] = 0.0;
   out_1484406846310930653[87] = 0.0;
   out_1484406846310930653[88] = 0.0;
   out_1484406846310930653[89] = 0.0;
   out_1484406846310930653[90] = 0.0;
   out_1484406846310930653[91] = 0.0;
   out_1484406846310930653[92] = 0.0;
   out_1484406846310930653[93] = 0.0;
   out_1484406846310930653[94] = 0.0;
   out_1484406846310930653[95] = 1.0;
   out_1484406846310930653[96] = 0.0;
   out_1484406846310930653[97] = 0.0;
   out_1484406846310930653[98] = 0.0;
   out_1484406846310930653[99] = 0.0;
   out_1484406846310930653[100] = 0.0;
   out_1484406846310930653[101] = 0.0;
   out_1484406846310930653[102] = 0.0;
   out_1484406846310930653[103] = 0.0;
   out_1484406846310930653[104] = 0.0;
   out_1484406846310930653[105] = 0.0;
   out_1484406846310930653[106] = 0.0;
   out_1484406846310930653[107] = 0.0;
   out_1484406846310930653[108] = 0.0;
   out_1484406846310930653[109] = 0.0;
   out_1484406846310930653[110] = 0.0;
   out_1484406846310930653[111] = 0.0;
   out_1484406846310930653[112] = 0.0;
   out_1484406846310930653[113] = 0.0;
   out_1484406846310930653[114] = 1.0;
   out_1484406846310930653[115] = 0.0;
   out_1484406846310930653[116] = 0.0;
   out_1484406846310930653[117] = 0.0;
   out_1484406846310930653[118] = 0.0;
   out_1484406846310930653[119] = 0.0;
   out_1484406846310930653[120] = 0.0;
   out_1484406846310930653[121] = 0.0;
   out_1484406846310930653[122] = 0.0;
   out_1484406846310930653[123] = 0.0;
   out_1484406846310930653[124] = 0.0;
   out_1484406846310930653[125] = 0.0;
   out_1484406846310930653[126] = 0.0;
   out_1484406846310930653[127] = 0.0;
   out_1484406846310930653[128] = 0.0;
   out_1484406846310930653[129] = 0.0;
   out_1484406846310930653[130] = 0.0;
   out_1484406846310930653[131] = 0.0;
   out_1484406846310930653[132] = 0.0;
   out_1484406846310930653[133] = 1.0;
   out_1484406846310930653[134] = 0.0;
   out_1484406846310930653[135] = 0.0;
   out_1484406846310930653[136] = 0.0;
   out_1484406846310930653[137] = 0.0;
   out_1484406846310930653[138] = 0.0;
   out_1484406846310930653[139] = 0.0;
   out_1484406846310930653[140] = 0.0;
   out_1484406846310930653[141] = 0.0;
   out_1484406846310930653[142] = 0.0;
   out_1484406846310930653[143] = 0.0;
   out_1484406846310930653[144] = 0.0;
   out_1484406846310930653[145] = 0.0;
   out_1484406846310930653[146] = 0.0;
   out_1484406846310930653[147] = 0.0;
   out_1484406846310930653[148] = 0.0;
   out_1484406846310930653[149] = 0.0;
   out_1484406846310930653[150] = 0.0;
   out_1484406846310930653[151] = 0.0;
   out_1484406846310930653[152] = 1.0;
   out_1484406846310930653[153] = 0.0;
   out_1484406846310930653[154] = 0.0;
   out_1484406846310930653[155] = 0.0;
   out_1484406846310930653[156] = 0.0;
   out_1484406846310930653[157] = 0.0;
   out_1484406846310930653[158] = 0.0;
   out_1484406846310930653[159] = 0.0;
   out_1484406846310930653[160] = 0.0;
   out_1484406846310930653[161] = 0.0;
   out_1484406846310930653[162] = 0.0;
   out_1484406846310930653[163] = 0.0;
   out_1484406846310930653[164] = 0.0;
   out_1484406846310930653[165] = 0.0;
   out_1484406846310930653[166] = 0.0;
   out_1484406846310930653[167] = 0.0;
   out_1484406846310930653[168] = 0.0;
   out_1484406846310930653[169] = 0.0;
   out_1484406846310930653[170] = 0.0;
   out_1484406846310930653[171] = 1.0;
   out_1484406846310930653[172] = 0.0;
   out_1484406846310930653[173] = 0.0;
   out_1484406846310930653[174] = 0.0;
   out_1484406846310930653[175] = 0.0;
   out_1484406846310930653[176] = 0.0;
   out_1484406846310930653[177] = 0.0;
   out_1484406846310930653[178] = 0.0;
   out_1484406846310930653[179] = 0.0;
   out_1484406846310930653[180] = 0.0;
   out_1484406846310930653[181] = 0.0;
   out_1484406846310930653[182] = 0.0;
   out_1484406846310930653[183] = 0.0;
   out_1484406846310930653[184] = 0.0;
   out_1484406846310930653[185] = 0.0;
   out_1484406846310930653[186] = 0.0;
   out_1484406846310930653[187] = 0.0;
   out_1484406846310930653[188] = 0.0;
   out_1484406846310930653[189] = 0.0;
   out_1484406846310930653[190] = 1.0;
   out_1484406846310930653[191] = 0.0;
   out_1484406846310930653[192] = 0.0;
   out_1484406846310930653[193] = 0.0;
   out_1484406846310930653[194] = 0.0;
   out_1484406846310930653[195] = 0.0;
   out_1484406846310930653[196] = 0.0;
   out_1484406846310930653[197] = 0.0;
   out_1484406846310930653[198] = 0.0;
   out_1484406846310930653[199] = 0.0;
   out_1484406846310930653[200] = 0.0;
   out_1484406846310930653[201] = 0.0;
   out_1484406846310930653[202] = 0.0;
   out_1484406846310930653[203] = 0.0;
   out_1484406846310930653[204] = 0.0;
   out_1484406846310930653[205] = 0.0;
   out_1484406846310930653[206] = 0.0;
   out_1484406846310930653[207] = 0.0;
   out_1484406846310930653[208] = 0.0;
   out_1484406846310930653[209] = 1.0;
   out_1484406846310930653[210] = 0.0;
   out_1484406846310930653[211] = 0.0;
   out_1484406846310930653[212] = 0.0;
   out_1484406846310930653[213] = 0.0;
   out_1484406846310930653[214] = 0.0;
   out_1484406846310930653[215] = 0.0;
   out_1484406846310930653[216] = 0.0;
   out_1484406846310930653[217] = 0.0;
   out_1484406846310930653[218] = 0.0;
   out_1484406846310930653[219] = 0.0;
   out_1484406846310930653[220] = 0.0;
   out_1484406846310930653[221] = 0.0;
   out_1484406846310930653[222] = 0.0;
   out_1484406846310930653[223] = 0.0;
   out_1484406846310930653[224] = 0.0;
   out_1484406846310930653[225] = 0.0;
   out_1484406846310930653[226] = 0.0;
   out_1484406846310930653[227] = 0.0;
   out_1484406846310930653[228] = 1.0;
   out_1484406846310930653[229] = 0.0;
   out_1484406846310930653[230] = 0.0;
   out_1484406846310930653[231] = 0.0;
   out_1484406846310930653[232] = 0.0;
   out_1484406846310930653[233] = 0.0;
   out_1484406846310930653[234] = 0.0;
   out_1484406846310930653[235] = 0.0;
   out_1484406846310930653[236] = 0.0;
   out_1484406846310930653[237] = 0.0;
   out_1484406846310930653[238] = 0.0;
   out_1484406846310930653[239] = 0.0;
   out_1484406846310930653[240] = 0.0;
   out_1484406846310930653[241] = 0.0;
   out_1484406846310930653[242] = 0.0;
   out_1484406846310930653[243] = 0.0;
   out_1484406846310930653[244] = 0.0;
   out_1484406846310930653[245] = 0.0;
   out_1484406846310930653[246] = 0.0;
   out_1484406846310930653[247] = 1.0;
   out_1484406846310930653[248] = 0.0;
   out_1484406846310930653[249] = 0.0;
   out_1484406846310930653[250] = 0.0;
   out_1484406846310930653[251] = 0.0;
   out_1484406846310930653[252] = 0.0;
   out_1484406846310930653[253] = 0.0;
   out_1484406846310930653[254] = 0.0;
   out_1484406846310930653[255] = 0.0;
   out_1484406846310930653[256] = 0.0;
   out_1484406846310930653[257] = 0.0;
   out_1484406846310930653[258] = 0.0;
   out_1484406846310930653[259] = 0.0;
   out_1484406846310930653[260] = 0.0;
   out_1484406846310930653[261] = 0.0;
   out_1484406846310930653[262] = 0.0;
   out_1484406846310930653[263] = 0.0;
   out_1484406846310930653[264] = 0.0;
   out_1484406846310930653[265] = 0.0;
   out_1484406846310930653[266] = 1.0;
   out_1484406846310930653[267] = 0.0;
   out_1484406846310930653[268] = 0.0;
   out_1484406846310930653[269] = 0.0;
   out_1484406846310930653[270] = 0.0;
   out_1484406846310930653[271] = 0.0;
   out_1484406846310930653[272] = 0.0;
   out_1484406846310930653[273] = 0.0;
   out_1484406846310930653[274] = 0.0;
   out_1484406846310930653[275] = 0.0;
   out_1484406846310930653[276] = 0.0;
   out_1484406846310930653[277] = 0.0;
   out_1484406846310930653[278] = 0.0;
   out_1484406846310930653[279] = 0.0;
   out_1484406846310930653[280] = 0.0;
   out_1484406846310930653[281] = 0.0;
   out_1484406846310930653[282] = 0.0;
   out_1484406846310930653[283] = 0.0;
   out_1484406846310930653[284] = 0.0;
   out_1484406846310930653[285] = 1.0;
   out_1484406846310930653[286] = 0.0;
   out_1484406846310930653[287] = 0.0;
   out_1484406846310930653[288] = 0.0;
   out_1484406846310930653[289] = 0.0;
   out_1484406846310930653[290] = 0.0;
   out_1484406846310930653[291] = 0.0;
   out_1484406846310930653[292] = 0.0;
   out_1484406846310930653[293] = 0.0;
   out_1484406846310930653[294] = 0.0;
   out_1484406846310930653[295] = 0.0;
   out_1484406846310930653[296] = 0.0;
   out_1484406846310930653[297] = 0.0;
   out_1484406846310930653[298] = 0.0;
   out_1484406846310930653[299] = 0.0;
   out_1484406846310930653[300] = 0.0;
   out_1484406846310930653[301] = 0.0;
   out_1484406846310930653[302] = 0.0;
   out_1484406846310930653[303] = 0.0;
   out_1484406846310930653[304] = 1.0;
   out_1484406846310930653[305] = 0.0;
   out_1484406846310930653[306] = 0.0;
   out_1484406846310930653[307] = 0.0;
   out_1484406846310930653[308] = 0.0;
   out_1484406846310930653[309] = 0.0;
   out_1484406846310930653[310] = 0.0;
   out_1484406846310930653[311] = 0.0;
   out_1484406846310930653[312] = 0.0;
   out_1484406846310930653[313] = 0.0;
   out_1484406846310930653[314] = 0.0;
   out_1484406846310930653[315] = 0.0;
   out_1484406846310930653[316] = 0.0;
   out_1484406846310930653[317] = 0.0;
   out_1484406846310930653[318] = 0.0;
   out_1484406846310930653[319] = 0.0;
   out_1484406846310930653[320] = 0.0;
   out_1484406846310930653[321] = 0.0;
   out_1484406846310930653[322] = 0.0;
   out_1484406846310930653[323] = 1.0;
}
void f_fun(double *state, double dt, double *out_545886431131766499) {
   out_545886431131766499[0] = atan2((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), -(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]));
   out_545886431131766499[1] = asin(sin(dt*state[7])*cos(state[0])*cos(state[1]) - sin(dt*state[8])*sin(state[0])*cos(dt*state[7])*cos(state[1]) + sin(state[1])*cos(dt*state[7])*cos(dt*state[8]));
   out_545886431131766499[2] = atan2(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), -(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]));
   out_545886431131766499[3] = dt*state[12] + state[3];
   out_545886431131766499[4] = dt*state[13] + state[4];
   out_545886431131766499[5] = dt*state[14] + state[5];
   out_545886431131766499[6] = state[6];
   out_545886431131766499[7] = state[7];
   out_545886431131766499[8] = state[8];
   out_545886431131766499[9] = state[9];
   out_545886431131766499[10] = state[10];
   out_545886431131766499[11] = state[11];
   out_545886431131766499[12] = state[12];
   out_545886431131766499[13] = state[13];
   out_545886431131766499[14] = state[14];
   out_545886431131766499[15] = state[15];
   out_545886431131766499[16] = state[16];
   out_545886431131766499[17] = state[17];
}
void F_fun(double *state, double dt, double *out_8320553052157730086) {
   out_8320553052157730086[0] = ((-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*cos(state[0])*cos(state[1]) - sin(state[0])*cos(dt*state[6])*cos(dt*state[7])*cos(state[1]))*(-(sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) + (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) - sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2)) + ((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*cos(state[0])*cos(state[1]) - sin(dt*state[6])*sin(state[0])*cos(dt*state[7])*cos(state[1]))*(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2));
   out_8320553052157730086[1] = ((-sin(dt*state[6])*sin(dt*state[8]) - sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*cos(state[1]) - (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*sin(state[1]) - sin(state[1])*cos(dt*state[6])*cos(dt*state[7])*cos(state[0]))*(-(sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) + (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) - sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2)) + (-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))*(-(sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*sin(state[1]) + (-sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) + sin(dt*state[8])*cos(dt*state[6]))*cos(state[1]) - sin(dt*state[6])*sin(state[1])*cos(dt*state[7])*cos(state[0]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2));
   out_8320553052157730086[2] = 0;
   out_8320553052157730086[3] = 0;
   out_8320553052157730086[4] = 0;
   out_8320553052157730086[5] = 0;
   out_8320553052157730086[6] = (-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))*(dt*cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]) + (-dt*sin(dt*state[6])*sin(dt*state[8]) - dt*sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-dt*sin(dt*state[6])*cos(dt*state[8]) + dt*sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2)) + (-(sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) + (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) - sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))*(-dt*sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]) + (-dt*sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) - dt*cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) + (dt*sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - dt*sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2));
   out_8320553052157730086[7] = (-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))*(-dt*sin(dt*state[6])*sin(dt*state[7])*cos(state[0])*cos(state[1]) + dt*sin(dt*state[6])*sin(dt*state[8])*sin(state[0])*cos(dt*state[7])*cos(state[1]) - dt*sin(dt*state[6])*sin(state[1])*cos(dt*state[7])*cos(dt*state[8]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2)) + (-(sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) + (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) - sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))*(-dt*sin(dt*state[7])*cos(dt*state[6])*cos(state[0])*cos(state[1]) + dt*sin(dt*state[8])*sin(state[0])*cos(dt*state[6])*cos(dt*state[7])*cos(state[1]) - dt*sin(state[1])*cos(dt*state[6])*cos(dt*state[7])*cos(dt*state[8]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2));
   out_8320553052157730086[8] = ((dt*sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + dt*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (dt*sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - dt*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]))*(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2)) + ((dt*sin(dt*state[6])*sin(dt*state[8]) + dt*sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) + (-dt*sin(dt*state[6])*cos(dt*state[8]) + dt*sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]))*(-(sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) + (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) - sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]))/(pow(-(sin(dt*state[6])*sin(dt*state[8]) + sin(dt*state[7])*cos(dt*state[6])*cos(dt*state[8]))*sin(state[1]) + (-sin(dt*state[6])*cos(dt*state[8]) + sin(dt*state[7])*sin(dt*state[8])*cos(dt*state[6]))*sin(state[0])*cos(state[1]) + cos(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2) + pow((sin(dt*state[6])*sin(dt*state[7])*sin(dt*state[8]) + cos(dt*state[6])*cos(dt*state[8]))*sin(state[0])*cos(state[1]) - (sin(dt*state[6])*sin(dt*state[7])*cos(dt*state[8]) - sin(dt*state[8])*cos(dt*state[6]))*sin(state[1]) + sin(dt*state[6])*cos(dt*state[7])*cos(state[0])*cos(state[1]), 2));
   out_8320553052157730086[9] = 0;
   out_8320553052157730086[10] = 0;
   out_8320553052157730086[11] = 0;
   out_8320553052157730086[12] = 0;
   out_8320553052157730086[13] = 0;
   out_8320553052157730086[14] = 0;
   out_8320553052157730086[15] = 0;
   out_8320553052157730086[16] = 0;
   out_8320553052157730086[17] = 0;
   out_8320553052157730086[18] = (-sin(dt*state[7])*sin(state[0])*cos(state[1]) - sin(dt*state[8])*cos(dt*state[7])*cos(state[0])*cos(state[1]))/sqrt(1 - pow(sin(dt*state[7])*cos(state[0])*cos(state[1]) - sin(dt*state[8])*sin(state[0])*cos(dt*state[7])*cos(state[1]) + sin(state[1])*cos(dt*state[7])*cos(dt*state[8]), 2));
   out_8320553052157730086[19] = (-sin(dt*state[7])*sin(state[1])*cos(state[0]) + sin(dt*state[8])*sin(state[0])*sin(state[1])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1]))/sqrt(1 - pow(sin(dt*state[7])*cos(state[0])*cos(state[1]) - sin(dt*state[8])*sin(state[0])*cos(dt*state[7])*cos(state[1]) + sin(state[1])*cos(dt*state[7])*cos(dt*state[8]), 2));
   out_8320553052157730086[20] = 0;
   out_8320553052157730086[21] = 0;
   out_8320553052157730086[22] = 0;
   out_8320553052157730086[23] = 0;
   out_8320553052157730086[24] = 0;
   out_8320553052157730086[25] = (dt*sin(dt*state[7])*sin(dt*state[8])*sin(state[0])*cos(state[1]) - dt*sin(dt*state[7])*sin(state[1])*cos(dt*state[8]) + dt*cos(dt*state[7])*cos(state[0])*cos(state[1]))/sqrt(1 - pow(sin(dt*state[7])*cos(state[0])*cos(state[1]) - sin(dt*state[8])*sin(state[0])*cos(dt*state[7])*cos(state[1]) + sin(state[1])*cos(dt*state[7])*cos(dt*state[8]), 2));
   out_8320553052157730086[26] = (-dt*sin(dt*state[8])*sin(state[1])*cos(dt*state[7]) - dt*sin(state[0])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]))/sqrt(1 - pow(sin(dt*state[7])*cos(state[0])*cos(state[1]) - sin(dt*state[8])*sin(state[0])*cos(dt*state[7])*cos(state[1]) + sin(state[1])*cos(dt*state[7])*cos(dt*state[8]), 2));
   out_8320553052157730086[27] = 0;
   out_8320553052157730086[28] = 0;
   out_8320553052157730086[29] = 0;
   out_8320553052157730086[30] = 0;
   out_8320553052157730086[31] = 0;
   out_8320553052157730086[32] = 0;
   out_8320553052157730086[33] = 0;
   out_8320553052157730086[34] = 0;
   out_8320553052157730086[35] = 0;
   out_8320553052157730086[36] = ((sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[7]))*((-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) - (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) - sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2)) + ((-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[7]))*(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2));
   out_8320553052157730086[37] = (-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]))*(-sin(dt*state[7])*sin(state[2])*cos(state[0])*cos(state[1]) + sin(dt*state[8])*sin(state[0])*sin(state[2])*cos(dt*state[7])*cos(state[1]) - sin(state[1])*sin(state[2])*cos(dt*state[7])*cos(dt*state[8]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2)) + ((-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) - (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) - sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]))*(-sin(dt*state[7])*cos(state[0])*cos(state[1])*cos(state[2]) + sin(dt*state[8])*sin(state[0])*cos(dt*state[7])*cos(state[1])*cos(state[2]) - sin(state[1])*cos(dt*state[7])*cos(dt*state[8])*cos(state[2]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2));
   out_8320553052157730086[38] = ((-sin(state[0])*sin(state[2]) - sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]))*(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2)) + ((-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (-sin(state[0])*sin(state[1])*sin(state[2]) - cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) - sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]))*((-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) - (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) - sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2));
   out_8320553052157730086[39] = 0;
   out_8320553052157730086[40] = 0;
   out_8320553052157730086[41] = 0;
   out_8320553052157730086[42] = 0;
   out_8320553052157730086[43] = (-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]))*(dt*(sin(state[0])*cos(state[2]) - sin(state[1])*sin(state[2])*cos(state[0]))*cos(dt*state[7]) - dt*(sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[7])*sin(dt*state[8]) - dt*sin(dt*state[7])*sin(state[2])*cos(dt*state[8])*cos(state[1]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2)) + ((-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) - (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) - sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]))*(dt*(-sin(state[0])*sin(state[2]) - sin(state[1])*cos(state[0])*cos(state[2]))*cos(dt*state[7]) - dt*(sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[7])*sin(dt*state[8]) - dt*sin(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2));
   out_8320553052157730086[44] = (dt*(sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*cos(dt*state[7])*cos(dt*state[8]) - dt*sin(dt*state[8])*sin(state[2])*cos(dt*state[7])*cos(state[1]))*(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2)) + (dt*(sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*cos(dt*state[7])*cos(dt*state[8]) - dt*sin(dt*state[8])*cos(dt*state[7])*cos(state[1])*cos(state[2]))*((-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) - (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) - sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]))/(pow(-(sin(state[0])*sin(state[2]) + sin(state[1])*cos(state[0])*cos(state[2]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*cos(state[2]) - sin(state[2])*cos(state[0]))*sin(dt*state[8])*cos(dt*state[7]) + cos(dt*state[7])*cos(dt*state[8])*cos(state[1])*cos(state[2]), 2) + pow(-(-sin(state[0])*cos(state[2]) + sin(state[1])*sin(state[2])*cos(state[0]))*sin(dt*state[7]) + (sin(state[0])*sin(state[1])*sin(state[2]) + cos(state[0])*cos(state[2]))*sin(dt*state[8])*cos(dt*state[7]) + sin(state[2])*cos(dt*state[7])*cos(dt*state[8])*cos(state[1]), 2));
   out_8320553052157730086[45] = 0;
   out_8320553052157730086[46] = 0;
   out_8320553052157730086[47] = 0;
   out_8320553052157730086[48] = 0;
   out_8320553052157730086[49] = 0;
   out_8320553052157730086[50] = 0;
   out_8320553052157730086[51] = 0;
   out_8320553052157730086[52] = 0;
   out_8320553052157730086[53] = 0;
   out_8320553052157730086[54] = 0;
   out_8320553052157730086[55] = 0;
   out_8320553052157730086[56] = 0;
   out_8320553052157730086[57] = 1;
   out_8320553052157730086[58] = 0;
   out_8320553052157730086[59] = 0;
   out_8320553052157730086[60] = 0;
   out_8320553052157730086[61] = 0;
   out_8320553052157730086[62] = 0;
   out_8320553052157730086[63] = 0;
   out_8320553052157730086[64] = 0;
   out_8320553052157730086[65] = 0;
   out_8320553052157730086[66] = dt;
   out_8320553052157730086[67] = 0;
   out_8320553052157730086[68] = 0;
   out_8320553052157730086[69] = 0;
   out_8320553052157730086[70] = 0;
   out_8320553052157730086[71] = 0;
   out_8320553052157730086[72] = 0;
   out_8320553052157730086[73] = 0;
   out_8320553052157730086[74] = 0;
   out_8320553052157730086[75] = 0;
   out_8320553052157730086[76] = 1;
   out_8320553052157730086[77] = 0;
   out_8320553052157730086[78] = 0;
   out_8320553052157730086[79] = 0;
   out_8320553052157730086[80] = 0;
   out_8320553052157730086[81] = 0;
   out_8320553052157730086[82] = 0;
   out_8320553052157730086[83] = 0;
   out_8320553052157730086[84] = 0;
   out_8320553052157730086[85] = dt;
   out_8320553052157730086[86] = 0;
   out_8320553052157730086[87] = 0;
   out_8320553052157730086[88] = 0;
   out_8320553052157730086[89] = 0;
   out_8320553052157730086[90] = 0;
   out_8320553052157730086[91] = 0;
   out_8320553052157730086[92] = 0;
   out_8320553052157730086[93] = 0;
   out_8320553052157730086[94] = 0;
   out_8320553052157730086[95] = 1;
   out_8320553052157730086[96] = 0;
   out_8320553052157730086[97] = 0;
   out_8320553052157730086[98] = 0;
   out_8320553052157730086[99] = 0;
   out_8320553052157730086[100] = 0;
   out_8320553052157730086[101] = 0;
   out_8320553052157730086[102] = 0;
   out_8320553052157730086[103] = 0;
   out_8320553052157730086[104] = dt;
   out_8320553052157730086[105] = 0;
   out_8320553052157730086[106] = 0;
   out_8320553052157730086[107] = 0;
   out_8320553052157730086[108] = 0;
   out_8320553052157730086[109] = 0;
   out_8320553052157730086[110] = 0;
   out_8320553052157730086[111] = 0;
   out_8320553052157730086[112] = 0;
   out_8320553052157730086[113] = 0;
   out_8320553052157730086[114] = 1;
   out_8320553052157730086[115] = 0;
   out_8320553052157730086[116] = 0;
   out_8320553052157730086[117] = 0;
   out_8320553052157730086[118] = 0;
   out_8320553052157730086[119] = 0;
   out_8320553052157730086[120] = 0;
   out_8320553052157730086[121] = 0;
   out_8320553052157730086[122] = 0;
   out_8320553052157730086[123] = 0;
   out_8320553052157730086[124] = 0;
   out_8320553052157730086[125] = 0;
   out_8320553052157730086[126] = 0;
   out_8320553052157730086[127] = 0;
   out_8320553052157730086[128] = 0;
   out_8320553052157730086[129] = 0;
   out_8320553052157730086[130] = 0;
   out_8320553052157730086[131] = 0;
   out_8320553052157730086[132] = 0;
   out_8320553052157730086[133] = 1;
   out_8320553052157730086[134] = 0;
   out_8320553052157730086[135] = 0;
   out_8320553052157730086[136] = 0;
   out_8320553052157730086[137] = 0;
   out_8320553052157730086[138] = 0;
   out_8320553052157730086[139] = 0;
   out_8320553052157730086[140] = 0;
   out_8320553052157730086[141] = 0;
   out_8320553052157730086[142] = 0;
   out_8320553052157730086[143] = 0;
   out_8320553052157730086[144] = 0;
   out_8320553052157730086[145] = 0;
   out_8320553052157730086[146] = 0;
   out_8320553052157730086[147] = 0;
   out_8320553052157730086[148] = 0;
   out_8320553052157730086[149] = 0;
   out_8320553052157730086[150] = 0;
   out_8320553052157730086[151] = 0;
   out_8320553052157730086[152] = 1;
   out_8320553052157730086[153] = 0;
   out_8320553052157730086[154] = 0;
   out_8320553052157730086[155] = 0;
   out_8320553052157730086[156] = 0;
   out_8320553052157730086[157] = 0;
   out_8320553052157730086[158] = 0;
   out_8320553052157730086[159] = 0;
   out_8320553052157730086[160] = 0;
   out_8320553052157730086[161] = 0;
   out_8320553052157730086[162] = 0;
   out_8320553052157730086[163] = 0;
   out_8320553052157730086[164] = 0;
   out_8320553052157730086[165] = 0;
   out_8320553052157730086[166] = 0;
   out_8320553052157730086[167] = 0;
   out_8320553052157730086[168] = 0;
   out_8320553052157730086[169] = 0;
   out_8320553052157730086[170] = 0;
   out_8320553052157730086[171] = 1;
   out_8320553052157730086[172] = 0;
   out_8320553052157730086[173] = 0;
   out_8320553052157730086[174] = 0;
   out_8320553052157730086[175] = 0;
   out_8320553052157730086[176] = 0;
   out_8320553052157730086[177] = 0;
   out_8320553052157730086[178] = 0;
   out_8320553052157730086[179] = 0;
   out_8320553052157730086[180] = 0;
   out_8320553052157730086[181] = 0;
   out_8320553052157730086[182] = 0;
   out_8320553052157730086[183] = 0;
   out_8320553052157730086[184] = 0;
   out_8320553052157730086[185] = 0;
   out_8320553052157730086[186] = 0;
   out_8320553052157730086[187] = 0;
   out_8320553052157730086[188] = 0;
   out_8320553052157730086[189] = 0;
   out_8320553052157730086[190] = 1;
   out_8320553052157730086[191] = 0;
   out_8320553052157730086[192] = 0;
   out_8320553052157730086[193] = 0;
   out_8320553052157730086[194] = 0;
   out_8320553052157730086[195] = 0;
   out_8320553052157730086[196] = 0;
   out_8320553052157730086[197] = 0;
   out_8320553052157730086[198] = 0;
   out_8320553052157730086[199] = 0;
   out_8320553052157730086[200] = 0;
   out_8320553052157730086[201] = 0;
   out_8320553052157730086[202] = 0;
   out_8320553052157730086[203] = 0;
   out_8320553052157730086[204] = 0;
   out_8320553052157730086[205] = 0;
   out_8320553052157730086[206] = 0;
   out_8320553052157730086[207] = 0;
   out_8320553052157730086[208] = 0;
   out_8320553052157730086[209] = 1;
   out_8320553052157730086[210] = 0;
   out_8320553052157730086[211] = 0;
   out_8320553052157730086[212] = 0;
   out_8320553052157730086[213] = 0;
   out_8320553052157730086[214] = 0;
   out_8320553052157730086[215] = 0;
   out_8320553052157730086[216] = 0;
   out_8320553052157730086[217] = 0;
   out_8320553052157730086[218] = 0;
   out_8320553052157730086[219] = 0;
   out_8320553052157730086[220] = 0;
   out_8320553052157730086[221] = 0;
   out_8320553052157730086[222] = 0;
   out_8320553052157730086[223] = 0;
   out_8320553052157730086[224] = 0;
   out_8320553052157730086[225] = 0;
   out_8320553052157730086[226] = 0;
   out_8320553052157730086[227] = 0;
   out_8320553052157730086[228] = 1;
   out_8320553052157730086[229] = 0;
   out_8320553052157730086[230] = 0;
   out_8320553052157730086[231] = 0;
   out_8320553052157730086[232] = 0;
   out_8320553052157730086[233] = 0;
   out_8320553052157730086[234] = 0;
   out_8320553052157730086[235] = 0;
   out_8320553052157730086[236] = 0;
   out_8320553052157730086[237] = 0;
   out_8320553052157730086[238] = 0;
   out_8320553052157730086[239] = 0;
   out_8320553052157730086[240] = 0;
   out_8320553052157730086[241] = 0;
   out_8320553052157730086[242] = 0;
   out_8320553052157730086[243] = 0;
   out_8320553052157730086[244] = 0;
   out_8320553052157730086[245] = 0;
   out_8320553052157730086[246] = 0;
   out_8320553052157730086[247] = 1;
   out_8320553052157730086[248] = 0;
   out_8320553052157730086[249] = 0;
   out_8320553052157730086[250] = 0;
   out_8320553052157730086[251] = 0;
   out_8320553052157730086[252] = 0;
   out_8320553052157730086[253] = 0;
   out_8320553052157730086[254] = 0;
   out_8320553052157730086[255] = 0;
   out_8320553052157730086[256] = 0;
   out_8320553052157730086[257] = 0;
   out_8320553052157730086[258] = 0;
   out_8320553052157730086[259] = 0;
   out_8320553052157730086[260] = 0;
   out_8320553052157730086[261] = 0;
   out_8320553052157730086[262] = 0;
   out_8320553052157730086[263] = 0;
   out_8320553052157730086[264] = 0;
   out_8320553052157730086[265] = 0;
   out_8320553052157730086[266] = 1;
   out_8320553052157730086[267] = 0;
   out_8320553052157730086[268] = 0;
   out_8320553052157730086[269] = 0;
   out_8320553052157730086[270] = 0;
   out_8320553052157730086[271] = 0;
   out_8320553052157730086[272] = 0;
   out_8320553052157730086[273] = 0;
   out_8320553052157730086[274] = 0;
   out_8320553052157730086[275] = 0;
   out_8320553052157730086[276] = 0;
   out_8320553052157730086[277] = 0;
   out_8320553052157730086[278] = 0;
   out_8320553052157730086[279] = 0;
   out_8320553052157730086[280] = 0;
   out_8320553052157730086[281] = 0;
   out_8320553052157730086[282] = 0;
   out_8320553052157730086[283] = 0;
   out_8320553052157730086[284] = 0;
   out_8320553052157730086[285] = 1;
   out_8320553052157730086[286] = 0;
   out_8320553052157730086[287] = 0;
   out_8320553052157730086[288] = 0;
   out_8320553052157730086[289] = 0;
   out_8320553052157730086[290] = 0;
   out_8320553052157730086[291] = 0;
   out_8320553052157730086[292] = 0;
   out_8320553052157730086[293] = 0;
   out_8320553052157730086[294] = 0;
   out_8320553052157730086[295] = 0;
   out_8320553052157730086[296] = 0;
   out_8320553052157730086[297] = 0;
   out_8320553052157730086[298] = 0;
   out_8320553052157730086[299] = 0;
   out_8320553052157730086[300] = 0;
   out_8320553052157730086[301] = 0;
   out_8320553052157730086[302] = 0;
   out_8320553052157730086[303] = 0;
   out_8320553052157730086[304] = 1;
   out_8320553052157730086[305] = 0;
   out_8320553052157730086[306] = 0;
   out_8320553052157730086[307] = 0;
   out_8320553052157730086[308] = 0;
   out_8320553052157730086[309] = 0;
   out_8320553052157730086[310] = 0;
   out_8320553052157730086[311] = 0;
   out_8320553052157730086[312] = 0;
   out_8320553052157730086[313] = 0;
   out_8320553052157730086[314] = 0;
   out_8320553052157730086[315] = 0;
   out_8320553052157730086[316] = 0;
   out_8320553052157730086[317] = 0;
   out_8320553052157730086[318] = 0;
   out_8320553052157730086[319] = 0;
   out_8320553052157730086[320] = 0;
   out_8320553052157730086[321] = 0;
   out_8320553052157730086[322] = 0;
   out_8320553052157730086[323] = 1;
}
void h_4(double *state, double *unused, double *out_3098093485318199918) {
   out_3098093485318199918[0] = state[6] + state[9];
   out_3098093485318199918[1] = state[7] + state[10];
   out_3098093485318199918[2] = state[8] + state[11];
}
void H_4(double *state, double *unused, double *out_409104057284845437) {
   out_409104057284845437[0] = 0;
   out_409104057284845437[1] = 0;
   out_409104057284845437[2] = 0;
   out_409104057284845437[3] = 0;
   out_409104057284845437[4] = 0;
   out_409104057284845437[5] = 0;
   out_409104057284845437[6] = 1;
   out_409104057284845437[7] = 0;
   out_409104057284845437[8] = 0;
   out_409104057284845437[9] = 1;
   out_409104057284845437[10] = 0;
   out_409104057284845437[11] = 0;
   out_409104057284845437[12] = 0;
   out_409104057284845437[13] = 0;
   out_409104057284845437[14] = 0;
   out_409104057284845437[15] = 0;
   out_409104057284845437[16] = 0;
   out_409104057284845437[17] = 0;
   out_409104057284845437[18] = 0;
   out_409104057284845437[19] = 0;
   out_409104057284845437[20] = 0;
   out_409104057284845437[21] = 0;
   out_409104057284845437[22] = 0;
   out_409104057284845437[23] = 0;
   out_409104057284845437[24] = 0;
   out_409104057284845437[25] = 1;
   out_409104057284845437[26] = 0;
   out_409104057284845437[27] = 0;
   out_409104057284845437[28] = 1;
   out_409104057284845437[29] = 0;
   out_409104057284845437[30] = 0;
   out_409104057284845437[31] = 0;
   out_409104057284845437[32] = 0;
   out_409104057284845437[33] = 0;
   out_409104057284845437[34] = 0;
   out_409104057284845437[35] = 0;
   out_409104057284845437[36] = 0;
   out_409104057284845437[37] = 0;
   out_409104057284845437[38] = 0;
   out_409104057284845437[39] = 0;
   out_409104057284845437[40] = 0;
   out_409104057284845437[41] = 0;
   out_409104057284845437[42] = 0;
   out_409104057284845437[43] = 0;
   out_409104057284845437[44] = 1;
   out_409104057284845437[45] = 0;
   out_409104057284845437[46] = 0;
   out_409104057284845437[47] = 1;
   out_409104057284845437[48] = 0;
   out_409104057284845437[49] = 0;
   out_409104057284845437[50] = 0;
   out_409104057284845437[51] = 0;
   out_409104057284845437[52] = 0;
   out_409104057284845437[53] = 0;
}
void h_10(double *state, double *unused, double *out_8721256693630682432) {
   out_8721256693630682432[0] = 9.8100000000000005*sin(state[1]) - state[4]*state[8] + state[5]*state[7] + state[12] + state[15];
   out_8721256693630682432[1] = -9.8100000000000005*sin(state[0])*cos(state[1]) + state[3]*state[8] - state[5]*state[6] + state[13] + state[16];
   out_8721256693630682432[2] = -9.8100000000000005*cos(state[0])*cos(state[1]) - state[3]*state[7] + state[4]*state[6] + state[14] + state[17];
}
void H_10(double *state, double *unused, double *out_3438776990579545762) {
   out_3438776990579545762[0] = 0;
   out_3438776990579545762[1] = 9.8100000000000005*cos(state[1]);
   out_3438776990579545762[2] = 0;
   out_3438776990579545762[3] = 0;
   out_3438776990579545762[4] = -state[8];
   out_3438776990579545762[5] = state[7];
   out_3438776990579545762[6] = 0;
   out_3438776990579545762[7] = state[5];
   out_3438776990579545762[8] = -state[4];
   out_3438776990579545762[9] = 0;
   out_3438776990579545762[10] = 0;
   out_3438776990579545762[11] = 0;
   out_3438776990579545762[12] = 1;
   out_3438776990579545762[13] = 0;
   out_3438776990579545762[14] = 0;
   out_3438776990579545762[15] = 1;
   out_3438776990579545762[16] = 0;
   out_3438776990579545762[17] = 0;
   out_3438776990579545762[18] = -9.8100000000000005*cos(state[0])*cos(state[1]);
   out_3438776990579545762[19] = 9.8100000000000005*sin(state[0])*sin(state[1]);
   out_3438776990579545762[20] = 0;
   out_3438776990579545762[21] = state[8];
   out_3438776990579545762[22] = 0;
   out_3438776990579545762[23] = -state[6];
   out_3438776990579545762[24] = -state[5];
   out_3438776990579545762[25] = 0;
   out_3438776990579545762[26] = state[3];
   out_3438776990579545762[27] = 0;
   out_3438776990579545762[28] = 0;
   out_3438776990579545762[29] = 0;
   out_3438776990579545762[30] = 0;
   out_3438776990579545762[31] = 1;
   out_3438776990579545762[32] = 0;
   out_3438776990579545762[33] = 0;
   out_3438776990579545762[34] = 1;
   out_3438776990579545762[35] = 0;
   out_3438776990579545762[36] = 9.8100000000000005*sin(state[0])*cos(state[1]);
   out_3438776990579545762[37] = 9.8100000000000005*sin(state[1])*cos(state[0]);
   out_3438776990579545762[38] = 0;
   out_3438776990579545762[39] = -state[7];
   out_3438776990579545762[40] = state[6];
   out_3438776990579545762[41] = 0;
   out_3438776990579545762[42] = state[4];
   out_3438776990579545762[43] = -state[3];
   out_3438776990579545762[44] = 0;
   out_3438776990579545762[45] = 0;
   out_3438776990579545762[46] = 0;
   out_3438776990579545762[47] = 0;
   out_3438776990579545762[48] = 0;
   out_3438776990579545762[49] = 0;
   out_3438776990579545762[50] = 1;
   out_3438776990579545762[51] = 0;
   out_3438776990579545762[52] = 0;
   out_3438776990579545762[53] = 1;
}
void h_13(double *state, double *unused, double *out_5556396381777165600) {
   out_5556396381777165600[0] = state[3];
   out_5556396381777165600[1] = state[4];
   out_5556396381777165600[2] = state[5];
}
void H_13(double *state, double *unused, double *out_2803169768047487364) {
   out_2803169768047487364[0] = 0;
   out_2803169768047487364[1] = 0;
   out_2803169768047487364[2] = 0;
   out_2803169768047487364[3] = 1;
   out_2803169768047487364[4] = 0;
   out_2803169768047487364[5] = 0;
   out_2803169768047487364[6] = 0;
   out_2803169768047487364[7] = 0;
   out_2803169768047487364[8] = 0;
   out_2803169768047487364[9] = 0;
   out_2803169768047487364[10] = 0;
   out_2803169768047487364[11] = 0;
   out_2803169768047487364[12] = 0;
   out_2803169768047487364[13] = 0;
   out_2803169768047487364[14] = 0;
   out_2803169768047487364[15] = 0;
   out_2803169768047487364[16] = 0;
   out_2803169768047487364[17] = 0;
   out_2803169768047487364[18] = 0;
   out_2803169768047487364[19] = 0;
   out_2803169768047487364[20] = 0;
   out_2803169768047487364[21] = 0;
   out_2803169768047487364[22] = 1;
   out_2803169768047487364[23] = 0;
   out_2803169768047487364[24] = 0;
   out_2803169768047487364[25] = 0;
   out_2803169768047487364[26] = 0;
   out_2803169768047487364[27] = 0;
   out_2803169768047487364[28] = 0;
   out_2803169768047487364[29] = 0;
   out_2803169768047487364[30] = 0;
   out_2803169768047487364[31] = 0;
   out_2803169768047487364[32] = 0;
   out_2803169768047487364[33] = 0;
   out_2803169768047487364[34] = 0;
   out_2803169768047487364[35] = 0;
   out_2803169768047487364[36] = 0;
   out_2803169768047487364[37] = 0;
   out_2803169768047487364[38] = 0;
   out_2803169768047487364[39] = 0;
   out_2803169768047487364[40] = 0;
   out_2803169768047487364[41] = 1;
   out_2803169768047487364[42] = 0;
   out_2803169768047487364[43] = 0;
   out_2803169768047487364[44] = 0;
   out_2803169768047487364[45] = 0;
   out_2803169768047487364[46] = 0;
   out_2803169768047487364[47] = 0;
   out_2803169768047487364[48] = 0;
   out_2803169768047487364[49] = 0;
   out_2803169768047487364[50] = 0;
   out_2803169768047487364[51] = 0;
   out_2803169768047487364[52] = 0;
   out_2803169768047487364[53] = 0;
}
void h_14(double *state, double *unused, double *out_4589126843526226961) {
   out_4589126843526226961[0] = state[6];
   out_4589126843526226961[1] = state[7];
   out_4589126843526226961[2] = state[8];
}
void H_14(double *state, double *unused, double *out_3554136799054639092) {
   out_3554136799054639092[0] = 0;
   out_3554136799054639092[1] = 0;
   out_3554136799054639092[2] = 0;
   out_3554136799054639092[3] = 0;
   out_3554136799054639092[4] = 0;
   out_3554136799054639092[5] = 0;
   out_3554136799054639092[6] = 1;
   out_3554136799054639092[7] = 0;
   out_3554136799054639092[8] = 0;
   out_3554136799054639092[9] = 0;
   out_3554136799054639092[10] = 0;
   out_3554136799054639092[11] = 0;
   out_3554136799054639092[12] = 0;
   out_3554136799054639092[13] = 0;
   out_3554136799054639092[14] = 0;
   out_3554136799054639092[15] = 0;
   out_3554136799054639092[16] = 0;
   out_3554136799054639092[17] = 0;
   out_3554136799054639092[18] = 0;
   out_3554136799054639092[19] = 0;
   out_3554136799054639092[20] = 0;
   out_3554136799054639092[21] = 0;
   out_3554136799054639092[22] = 0;
   out_3554136799054639092[23] = 0;
   out_3554136799054639092[24] = 0;
   out_3554136799054639092[25] = 1;
   out_3554136799054639092[26] = 0;
   out_3554136799054639092[27] = 0;
   out_3554136799054639092[28] = 0;
   out_3554136799054639092[29] = 0;
   out_3554136799054639092[30] = 0;
   out_3554136799054639092[31] = 0;
   out_3554136799054639092[32] = 0;
   out_3554136799054639092[33] = 0;
   out_3554136799054639092[34] = 0;
   out_3554136799054639092[35] = 0;
   out_3554136799054639092[36] = 0;
   out_3554136799054639092[37] = 0;
   out_3554136799054639092[38] = 0;
   out_3554136799054639092[39] = 0;
   out_3554136799054639092[40] = 0;
   out_3554136799054639092[41] = 0;
   out_3554136799054639092[42] = 0;
   out_3554136799054639092[43] = 0;
   out_3554136799054639092[44] = 1;
   out_3554136799054639092[45] = 0;
   out_3554136799054639092[46] = 0;
   out_3554136799054639092[47] = 0;
   out_3554136799054639092[48] = 0;
   out_3554136799054639092[49] = 0;
   out_3554136799054639092[50] = 0;
   out_3554136799054639092[51] = 0;
   out_3554136799054639092[52] = 0;
   out_3554136799054639092[53] = 0;
}
#include <eigen3/Eigen/Dense>
#include <iostream>

typedef Eigen::Matrix<double, DIM, DIM, Eigen::RowMajor> DDM;
typedef Eigen::Matrix<double, EDIM, EDIM, Eigen::RowMajor> EEM;
typedef Eigen::Matrix<double, DIM, EDIM, Eigen::RowMajor> DEM;

void predict(double *in_x, double *in_P, double *in_Q, double dt) {
  typedef Eigen::Matrix<double, MEDIM, MEDIM, Eigen::RowMajor> RRM;

  double nx[DIM] = {0};
  double in_F[EDIM*EDIM] = {0};

  // functions from sympy
  f_fun(in_x, dt, nx);
  F_fun(in_x, dt, in_F);


  EEM F(in_F);
  EEM P(in_P);
  EEM Q(in_Q);

  RRM F_main = F.topLeftCorner(MEDIM, MEDIM);
  P.topLeftCorner(MEDIM, MEDIM) = (F_main * P.topLeftCorner(MEDIM, MEDIM)) * F_main.transpose();
  P.topRightCorner(MEDIM, EDIM - MEDIM) = F_main * P.topRightCorner(MEDIM, EDIM - MEDIM);
  P.bottomLeftCorner(EDIM - MEDIM, MEDIM) = P.bottomLeftCorner(EDIM - MEDIM, MEDIM) * F_main.transpose();

  P = P + dt*Q;

  // copy out state
  memcpy(in_x, nx, DIM * sizeof(double));
  memcpy(in_P, P.data(), EDIM * EDIM * sizeof(double));
}

// note: extra_args dim only correct when null space projecting
// otherwise 1
template <int ZDIM, int EADIM, bool MAHA_TEST>
void update(double *in_x, double *in_P, Hfun h_fun, Hfun H_fun, Hfun Hea_fun, double *in_z, double *in_R, double *in_ea, double MAHA_THRESHOLD) {
  typedef Eigen::Matrix<double, ZDIM, ZDIM, Eigen::RowMajor> ZZM;
  typedef Eigen::Matrix<double, ZDIM, DIM, Eigen::RowMajor> ZDM;
  typedef Eigen::Matrix<double, Eigen::Dynamic, EDIM, Eigen::RowMajor> XEM;
  //typedef Eigen::Matrix<double, EDIM, ZDIM, Eigen::RowMajor> EZM;
  typedef Eigen::Matrix<double, Eigen::Dynamic, 1> X1M;
  typedef Eigen::Matrix<double, Eigen::Dynamic, Eigen::Dynamic, Eigen::RowMajor> XXM;

  double in_hx[ZDIM] = {0};
  double in_H[ZDIM * DIM] = {0};
  double in_H_mod[EDIM * DIM] = {0};
  double delta_x[EDIM] = {0};
  double x_new[DIM] = {0};


  // state x, P
  Eigen::Matrix<double, ZDIM, 1> z(in_z);
  EEM P(in_P);
  ZZM pre_R(in_R);

  // functions from sympy
  h_fun(in_x, in_ea, in_hx);
  H_fun(in_x, in_ea, in_H);
  ZDM pre_H(in_H);

  // get y (y = z - hx)
  Eigen::Matrix<double, ZDIM, 1> pre_y(in_hx); pre_y = z - pre_y;
  X1M y; XXM H; XXM R;
  if (Hea_fun){
    typedef Eigen::Matrix<double, ZDIM, EADIM, Eigen::RowMajor> ZAM;
    double in_Hea[ZDIM * EADIM] = {0};
    Hea_fun(in_x, in_ea, in_Hea);
    ZAM Hea(in_Hea);
    XXM A = Hea.transpose().fullPivLu().kernel();


    y = A.transpose() * pre_y;
    H = A.transpose() * pre_H;
    R = A.transpose() * pre_R * A;
  } else {
    y = pre_y;
    H = pre_H;
    R = pre_R;
  }
  // get modified H
  H_mod_fun(in_x, in_H_mod);
  DEM H_mod(in_H_mod);
  XEM H_err = H * H_mod;

  // Do mahalobis distance test
  if (MAHA_TEST){
    XXM a = (H_err * P * H_err.transpose() + R).inverse();
    double maha_dist = y.transpose() * a * y;
    if (maha_dist > MAHA_THRESHOLD){
      R = 1.0e16 * R;
    }
  }

  // Outlier resilient weighting
  double weight = 1;//(1.5)/(1 + y.squaredNorm()/R.sum());

  // kalman gains and I_KH
  XXM S = ((H_err * P) * H_err.transpose()) + R/weight;
  XEM KT = S.fullPivLu().solve(H_err * P.transpose());
  //EZM K = KT.transpose(); TODO: WHY DOES THIS NOT COMPILE?
  //EZM K = S.fullPivLu().solve(H_err * P.transpose()).transpose();
  //std::cout << "Here is the matrix rot:\n" << K << std::endl;
  EEM I_KH = Eigen::Matrix<double, EDIM, EDIM>::Identity() - (KT.transpose() * H_err);

  // update state by injecting dx
  Eigen::Matrix<double, EDIM, 1> dx(delta_x);
  dx  = (KT.transpose() * y);
  memcpy(delta_x, dx.data(), EDIM * sizeof(double));
  err_fun(in_x, delta_x, x_new);
  Eigen::Matrix<double, DIM, 1> x(x_new);

  // update cov
  P = ((I_KH * P) * I_KH.transpose()) + ((KT.transpose() * R) * KT);

  // copy out state
  memcpy(in_x, x.data(), DIM * sizeof(double));
  memcpy(in_P, P.data(), EDIM * EDIM * sizeof(double));
  memcpy(in_z, y.data(), y.rows() * sizeof(double));
}




}
extern "C" {

void pose_update_4(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea) {
  update<3, 3, 0>(in_x, in_P, h_4, H_4, NULL, in_z, in_R, in_ea, MAHA_THRESH_4);
}
void pose_update_10(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea) {
  update<3, 3, 0>(in_x, in_P, h_10, H_10, NULL, in_z, in_R, in_ea, MAHA_THRESH_10);
}
void pose_update_13(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea) {
  update<3, 3, 0>(in_x, in_P, h_13, H_13, NULL, in_z, in_R, in_ea, MAHA_THRESH_13);
}
void pose_update_14(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea) {
  update<3, 3, 0>(in_x, in_P, h_14, H_14, NULL, in_z, in_R, in_ea, MAHA_THRESH_14);
}
void pose_err_fun(double *nom_x, double *delta_x, double *out_1971830202166178046) {
  err_fun(nom_x, delta_x, out_1971830202166178046);
}
void pose_inv_err_fun(double *nom_x, double *true_x, double *out_1217412835860209908) {
  inv_err_fun(nom_x, true_x, out_1217412835860209908);
}
void pose_H_mod_fun(double *state, double *out_1484406846310930653) {
  H_mod_fun(state, out_1484406846310930653);
}
void pose_f_fun(double *state, double dt, double *out_545886431131766499) {
  f_fun(state,  dt, out_545886431131766499);
}
void pose_F_fun(double *state, double dt, double *out_8320553052157730086) {
  F_fun(state,  dt, out_8320553052157730086);
}
void pose_h_4(double *state, double *unused, double *out_3098093485318199918) {
  h_4(state, unused, out_3098093485318199918);
}
void pose_H_4(double *state, double *unused, double *out_409104057284845437) {
  H_4(state, unused, out_409104057284845437);
}
void pose_h_10(double *state, double *unused, double *out_8721256693630682432) {
  h_10(state, unused, out_8721256693630682432);
}
void pose_H_10(double *state, double *unused, double *out_3438776990579545762) {
  H_10(state, unused, out_3438776990579545762);
}
void pose_h_13(double *state, double *unused, double *out_5556396381777165600) {
  h_13(state, unused, out_5556396381777165600);
}
void pose_H_13(double *state, double *unused, double *out_2803169768047487364) {
  H_13(state, unused, out_2803169768047487364);
}
void pose_h_14(double *state, double *unused, double *out_4589126843526226961) {
  h_14(state, unused, out_4589126843526226961);
}
void pose_H_14(double *state, double *unused, double *out_3554136799054639092) {
  H_14(state, unused, out_3554136799054639092);
}
void pose_predict(double *in_x, double *in_P, double *in_Q, double dt) {
  predict(in_x, in_P, in_Q, dt);
}
}

const EKF pose = {
  .name = "pose",
  .kinds = { 4, 10, 13, 14 },
  .feature_kinds = {  },
  .f_fun = pose_f_fun,
  .F_fun = pose_F_fun,
  .err_fun = pose_err_fun,
  .inv_err_fun = pose_inv_err_fun,
  .H_mod_fun = pose_H_mod_fun,
  .predict = pose_predict,
  .hs = {
    { 4, pose_h_4 },
    { 10, pose_h_10 },
    { 13, pose_h_13 },
    { 14, pose_h_14 },
  },
  .Hs = {
    { 4, pose_H_4 },
    { 10, pose_H_10 },
    { 13, pose_H_13 },
    { 14, pose_H_14 },
  },
  .updates = {
    { 4, pose_update_4 },
    { 10, pose_update_10 },
    { 13, pose_update_13 },
    { 14, pose_update_14 },
  },
  .Hes = {
  },
  .sets = {
  },
  .extra_routines = {
  },
};

ekf_lib_init(pose)
