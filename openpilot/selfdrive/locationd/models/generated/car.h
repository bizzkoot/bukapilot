#pragma once
#include "rednose/helpers/ekf.h"
extern "C" {
void car_update_25(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea);
void car_update_24(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea);
void car_update_30(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea);
void car_update_26(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea);
void car_update_27(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea);
void car_update_29(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea);
void car_update_28(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea);
void car_update_31(double *in_x, double *in_P, double *in_z, double *in_R, double *in_ea);
void car_err_fun(double *nom_x, double *delta_x, double *out_6078715092777063852);
void car_inv_err_fun(double *nom_x, double *true_x, double *out_9583805767631893);
void car_H_mod_fun(double *state, double *out_3003469079784543218);
void car_f_fun(double *state, double dt, double *out_8576633837171381082);
void car_F_fun(double *state, double dt, double *out_7963561559566764948);
void car_h_25(double *state, double *unused, double *out_656892769882056593);
void car_H_25(double *state, double *unused, double *out_366912154769117024);
void car_h_24(double *state, double *unused, double *out_3474920010327381460);
void car_H_24(double *state, double *unused, double *out_8362368745133193585);
void car_h_30(double *state, double *unused, double *out_4253776636159275713);
void car_H_30(double *state, double *unused, double *out_4160784175358491174);
void car_h_26(double *state, double *unused, double *out_8311106529228456919);
void car_H_26(double *state, double *unused, double *out_3374591164104939200);
void car_h_27(double *state, double *unused, double *out_53576885205579076);
void car_H_27(double *state, double *unused, double *out_6335547487158916085);
void car_h_29(double *state, double *unused, double *out_7946516380090102435);
void car_H_29(double *state, double *unused, double *out_3650552831044098990);
void car_h_28(double *state, double *unused, double *out_7620628310526245641);
void car_H_28(double *state, double *unused, double *out_1686922559478772739);
void car_h_31(double *state, double *unused, double *out_5971500818571041800);
void car_H_31(double *state, double *unused, double *out_4000799266338290676);
void car_predict(double *in_x, double *in_P, double *in_Q, double dt);
void car_set_rotational_inertia(double x);
void car_set_center_to_front(double x);
void car_set_center_to_rear(double x);
void car_set_stiffness_front(double x);
void car_set_stiffness_rear(double x);
}