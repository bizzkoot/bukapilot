#pragma once
#include "rednose/helpers/ekf.h"
extern "C" {
void pose_update_4(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea);
void pose_update_10(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea);
void pose_update_13(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea);
void pose_update_14(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea);
void pose_err_fun(double *nom_x, double *delta_x, double *out_1971830202166178046);
void pose_inv_err_fun(double *nom_x, double *true_x, double *out_1217412835860209908);
void pose_H_mod_fun(double *state, double *out_1484406846310930653);
void pose_f_fun(double *state, double dt, double *out_545886431131766499);
void pose_F_fun(double *state, double dt, double *out_8320553052157730086);
void pose_h_4(double *state, double *unused, double *out_3098093485318199918);
void pose_H_4(double *state, double *unused, double *out_409104057284845437);
void pose_h_10(double *state, double *unused, double *out_8721256693630682432);
void pose_H_10(double *state, double *unused, double *out_3438776990579545762);
void pose_h_13(double *state, double *unused, double *out_5556396381777165600);
void pose_H_13(double *state, double *unused, double *out_2803169768047487364);
void pose_h_14(double *state, double *unused, double *out_4589126843526226961);
void pose_H_14(double *state, double *unused, double *out_3554136799054639092);
void pose_predict(double *in_x, double *in_P, double *in_Q, double dt);
}