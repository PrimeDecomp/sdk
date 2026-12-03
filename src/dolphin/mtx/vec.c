#include <SDKVersion.h>
#include "dolphin/mtx.h"

#if SDK_VERSION >= SDK_VERSION_DOLPHIN_2003_04 && SDK_VERSION <= SDK_VERSION_DOLPHIN_2004_04
asm void PSVECAdd(const register Vec *a, const register Vec *b, register Vec *ab) {
  // clang-format off
  nofralloc
  psq_l          f2, 0(a), 0, 0
  psq_l          f4, 0(b), 0, 0
  ps_add         f6, f2, f4
  psq_st         f6, 0(ab), 0, 0
  psq_l          f3, 8(a), 1, 0
  psq_l          f5, 8(b), 1, 0
  ps_add         f7, f3, f5
  psq_st         f7, 8(ab), 1, 0
  blr
  // clang-format on
}

asm void PSVECSubtract(const register Vec *a, const register Vec *b, register Vec *a_b) {
  // clang-format off
  nofralloc
  psq_l          f2, 0(a), 0, 0
  psq_l          f4, 0(b), 0, 0
  ps_sub         f6, f2, f4
  psq_st         f6, 0(a_b), 0, 0
  psq_l          f3, 8(a), 1, 0
  psq_l          f5, 8(b), 1, 0
  ps_sub         f7, f3, f5
  psq_st         f7, 8(a_b), 1, 0
  blr
  // clang-format on
}

void PSVECScale(const register Vec *src, register Vec *dst, register f32 scale) {
  register f32 vxy, vz, rxy, rz;

  // clang-format off
  asm {
    psq_l       vxy, 0(src), 0, 0
    psq_l       vz, 8(src), 1, 0
    ps_muls0    rxy, vxy, scale
    psq_st      rxy, 0(dst), 0, 0
    ps_muls0    rz, vz, scale
    psq_st      rz, 8(dst), 1, 0
  }
  // clang-format on
}
#endif

void PSVECNormalize(const register Vec *vec1, register Vec *ret) {
  register f32 half = 0.5f;
  register f32 three = 3.0f;
  register f32 xx_zz, xx_yy;
  register f32 square_sum;
  register f32 ret_sqrt;
  register f32 n_0, n_1;

  // clang-format off
  asm {
    psq_l       f2, 0(vec1), 0, 0;
    ps_mul      xx_yy, f2, f2;
    psq_l       f3, 8(vec1), 1, 0;
    ps_madd     xx_zz, f3, f3, xx_yy;
    ps_sum0     square_sum, xx_zz, f3, xx_yy;
    frsqrte     ret_sqrt, square_sum;
    fmuls       n_0, ret_sqrt, ret_sqrt;
    fmuls       n_1, ret_sqrt, half;
    fnmsubs     n_0, n_0, square_sum, three;
    fmuls       ret_sqrt, n_0, n_1;
    ps_muls0    f2, f2, ret_sqrt;
    psq_st      f2, 0(ret), 0, 0;
    ps_muls0    f3, f3, ret_sqrt;
    psq_st      f3, 8(ret), 1, 0;
  }
  // clang-format on
}

#if SDK_VERSION >= SDK_VERSION_DOLPHIN_2003_04 && SDK_VERSION <= SDK_VERSION_DOLPHIN_2004_04
f32 PSVECMag(const register Vec *v) {
  register f32 v_xy, v_zz, square_mag;
  register f32 ret_mag, n_0, n_1;
  register f32 three, half, zero;

  half = 0.5f;
  // clang-format off
  asm {
    psq_l       v_xy, 0(v), 0, 0
    ps_mul      v_xy, v_xy, v_xy
    lfs         v_zz, 8(v)
    fsubs       zero, half, half
    ps_madd     square_mag, v_zz, v_zz, v_xy
    ps_sum0     square_mag, square_mag, v_xy, v_xy
    fcmpu       cr0, square_mag, zero
    beq         _end
    frsqrte     ret_mag, square_mag
  }

  three = 3.0f;
  asm {
    fmuls       n_0, ret_mag, ret_mag
    fmuls       n_1, ret_mag, half
    fnmsubs     n_0, n_0, square_mag, three
    fmuls       ret_mag, n_0, n_1
    fmuls       square_mag, square_mag, ret_mag
_end:
  }
  // clang-format on
  return square_mag;
}

asm f32 PSVECDotProduct(const register Vec *a, const register Vec *b) {
  // clang-format off
  nofralloc
  psq_l          f2, 4(a), 0, 0
  psq_l          f3, 4(b), 0, 0
  ps_mul         f2, f2, f3
  psq_l          f5, 0(a), 0, 0
  psq_l          f4, 0(b), 0, 0
  ps_madd        f3, f5, f4, f2
  ps_sum0        f1, f3, f2, f2
  blr
  // clang-format on
}
#endif

asm void PSVECCrossProduct(register const Vec *a, register const Vec *b, register Vec *axb) {
  // clang-format off
  nofralloc
  psq_l          f1, 0(b), 0, 0
  lfs            f2, 8(a)
  psq_l          f0, 0(a), 0, 0
  ps_merge10     f6, f1, f1
  lfs            f3, 8(b)
  ps_mul         f4, f1, f2
  ps_muls0       f7, f1, f0
  ps_msub        f5, f0, f3, f4
  ps_msub        f8, f0, f6, f7
  ps_merge11     f9, f5, f5
  ps_merge01     f10, f5, f8
  psq_st         f9, 0(axb), 1, 0
  ps_neg         f10, f10
  psq_st         f10, 4(axb), 0, 0
  blr
  // clang-format on
}
