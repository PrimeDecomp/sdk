#include <SDKVersion.h>
#include "dolphin/mtx.h"

#if SDK_VERSION >= SDK_VERSION_DOLPHIN_2003_04 && SDK_VERSION <= SDK_VERSION_DOLPHIN_2004_04
void PSQUATMultiply(const register Quaternion *p, const register Quaternion *q,
                    register Quaternion *pq) {
  register f32 pxy, pzw;
  register f32 qxy, qzw;
  register f32 pnxy, pnzw, pnxny, pnznw;
  register f32 rxy, rzw;
  register f32 sxy, szw;

  // clang-format off
  asm {
    psq_l       pxy, 0(p), 0, 0
    psq_l       pzw, 8(p), 0, 0
    psq_l       qxy, 0(q), 0, 0
    ps_neg      pnxny, pxy
    psq_l       qzw, 8(q), 0, 0
    ps_neg      pnznw, pzw
    ps_merge01  pnxy, pnxny, pxy
    ps_muls0    rxy, pzw, qxy
    ps_muls0    rzw, pnxny, qxy
    ps_merge01  pnzw, pnznw, pzw
    ps_muls1    szw, pnxy, qxy
    ps_madds0   rxy, pnxy, qzw, rxy
    ps_muls1    sxy, pnzw, qxy
    ps_madds0   rzw, pnzw, qzw, rzw
    ps_madds1   szw, pnznw, qzw, szw
    ps_merge10  rxy, rxy, rxy
    ps_madds1   sxy, pxy, qzw, sxy
    ps_merge10  rzw, rzw, rzw
    ps_add      rxy, rxy, sxy
    psq_st      rxy, 0(pq), 0, 0
    ps_sub      rzw, rzw, szw
    psq_st      rzw, 8(pq), 0, 0
  }
  // clang-format on
}

void PSQUATNormalize(const register Quaternion *src, register Quaternion *unit) {
  register f32 sxy, szw;
  register f32 mag, rsqmag;
  register f32 diff;
  register f32 c_zero;
  register f32 nwork0, nwork1;
  register f32 epsilon = 0.00001f;
  register f32 c_half = 0.5f;
  register f32 c_three = 3.0f;

  // clang-format off
  asm {
    psq_l       sxy, 0(src), 0, 0
    ps_mul      mag, sxy, sxy
    psq_l       szw, 8(src), 0, 0
    ps_sub      c_zero, epsilon, epsilon
    ps_madd     mag, szw, szw, mag
    ps_sum0     mag, mag, mag, mag
    frsqrte     rsqmag, mag
    ps_sub      diff, mag, epsilon
    fmul        nwork0, rsqmag, rsqmag
    fmul        nwork1, rsqmag, c_half
    fnmsub      nwork0, nwork0, mag, c_three
    fmul        rsqmag, nwork0, nwork1
    ps_sel      rsqmag, diff, rsqmag, c_zero
    ps_muls0    sxy, sxy, rsqmag
    ps_muls0    szw, szw, rsqmag
    psq_st      sxy, 0(unit), 0, 0
    psq_st      szw, 8(unit), 0, 0
  }
  // clang-format on
}
#endif
