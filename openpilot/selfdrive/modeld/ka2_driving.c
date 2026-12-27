// KA2 full-graph driving model on RKNN NPU.
// The ONNX graph is prepared with the 5-frame image history and vision input assembly moved
// out to this wrapper:
//   inputs : vision_in (native NC1HWC2 [1,3,128,256,8]) fp16, desire, traffic_convention,
//            action_t, state_desire_q, state_feat_q
//   outputs: outputs, next_state_desire_q, next_state_feat_q
// vision_in is the temporal pair (history slots 0 and 4) of both camera views, 6 channels each.
// All inputs use zero-copy native RKNN memory (pass-through); new_img arrives as uint8 NV12-warped
// [2,6,128,256] and is converted to fp16 via a 256-entry LUT while packing vision_in.
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "rknn_api.h"

#define MAX_IO 8
#define FRAME_ELEMS (6u * 128u * 256u)
#define HW (128u * 256u)
#define HISTORY_SLOTS 5u
#define VIEWS 2u
#define VISION_IN_ELEMS (24u * HW)
#define VISION_IN_BYTES (VISION_IN_ELEMS * 2u)
#define STATE_IMG_BYTES (VIEWS * HISTORY_SLOTS * FRAME_ELEMS)
#define STATE_DESIRE_BYTES (132u * 1u * 8u * 2u)
#define STATE_FEAT_BYTES (128u * 1u * 512u * 2u)
#define NEW_IMG_BYTES (VIEWS * FRAME_ELEMS)
#define OUT_OUTPUTS_ELEMS 2580u

typedef struct {
  rknn_context ctx;
  rknn_input_output_num io;
  rknn_tensor_attr in_attr[MAX_IO];
  rknn_tensor_attr out_attr[MAX_IO];
  rknn_tensor_mem *in_mem[MAX_IO];
  uint16_t *out_buf[MAX_IO];
  uint32_t out_size[MAX_IO];
  uint8_t *state_img;
  uint16_t half_lut[256];
  int idx_vision_in, idx_desire, idx_traffic, idx_action, idx_state_desire, idx_state_feat;
  int idx_out_outputs, idx_next_desire, idx_next_feat;
} Driving;

static int find_attr(rknn_tensor_attr *attrs, uint32_t n, const char *name) {
  for (uint32_t i = 0; i < n; ++i) {
    if (!strcmp(attrs[i].name, name)) return (int)i;
  }
  return -1;
}

static void build_half_lut(uint16_t *lut) {
  lut[0] = 0;
  for (int v = 1; v < 256; v++) {
    int e = 31 - __builtin_clz((unsigned)v);
    int mant = (v << (10 - e)) & 0x3FF;
    lut[v] = (uint16_t)(((e + 15) << 10) | mant);
  }
}

static void *read_file(const char *path, long *size_out) {
  FILE *f = fopen(path, "rb");
  if (!f) return NULL;
  fseek(f, 0, SEEK_END);
  long sz = ftell(f);
  fseek(f, 0, SEEK_SET);
  if (sz <= 0) { fclose(f); return NULL; }
  void *buf = malloc((size_t)sz);
  if (!buf || fread(buf, 1, (size_t)sz, f) != (size_t)sz) {
    free(buf);
    fclose(f);
    return NULL;
  }
  fclose(f);
  *size_out = sz;
  return buf;
}

Driving *drv_open_buf(const void *model_buf, uint32_t model_size, int core_mask, int *rc_out) {
  *rc_out = 0;
  Driving *d = calloc(1, sizeof(Driving));
  if (!d) { *rc_out = -1; return NULL; }
  build_half_lut(d->half_lut);

  int rc = rknn_init(&d->ctx, (void *)model_buf, model_size, RKNN_FLAG_EXECUTE_FALLBACK_PRIOR_DEVICE_GPU, NULL);
  if (rc) { *rc_out = rc; goto fail; }

  rknn_core_mask cm = RKNN_NPU_CORE_0_1_2;
  if (core_mask == 0) cm = RKNN_NPU_CORE_0;
  else if (core_mask == 1) cm = RKNN_NPU_CORE_1;
  else if (core_mask == 2) cm = RKNN_NPU_CORE_2;
  else if (core_mask == 3) cm = RKNN_NPU_CORE_0_1;
  rc = rknn_set_core_mask(d->ctx, cm);
  if (rc) { *rc_out = rc; goto fail; }

  rc = rknn_query(d->ctx, RKNN_QUERY_IN_OUT_NUM, &d->io, sizeof(d->io));
  if (rc || d->io.n_input != 6 || d->io.n_output != 3) { *rc_out = rc ? rc : -3; goto fail; }
  for (uint32_t i = 0; i < d->io.n_input; i++) {
    d->in_attr[i].index = i;
    rc = rknn_query(d->ctx, RKNN_QUERY_NATIVE_INPUT_ATTR, &d->in_attr[i], sizeof(d->in_attr[i]));
    if (rc) { *rc_out = rc; goto fail; }
  }
  for (uint32_t i = 0; i < d->io.n_output; i++) {
    d->out_attr[i].index = i;
    rc = rknn_query(d->ctx, RKNN_QUERY_OUTPUT_ATTR, &d->out_attr[i], sizeof(d->out_attr[i]));
    if (rc) { *rc_out = rc; goto fail; }
  }

  d->idx_vision_in = find_attr(d->in_attr, d->io.n_input, "vision_in");
  d->idx_desire = find_attr(d->in_attr, d->io.n_input, "desire");
  d->idx_traffic = find_attr(d->in_attr, d->io.n_input, "traffic_convention");
  d->idx_action = find_attr(d->in_attr, d->io.n_input, "action_t");
  d->idx_state_desire = find_attr(d->in_attr, d->io.n_input, "state_desire_q");
  d->idx_state_feat = find_attr(d->in_attr, d->io.n_input, "state_feat_q");
  d->idx_out_outputs = find_attr(d->out_attr, d->io.n_output, "outputs");
  d->idx_next_desire = find_attr(d->out_attr, d->io.n_output, "next_state_desire_q");
  d->idx_next_feat = find_attr(d->out_attr, d->io.n_output, "next_state_feat_q");
  if (d->idx_vision_in < 0 || d->idx_desire < 0 || d->idx_traffic < 0 || d->idx_action < 0 ||
      d->idx_state_desire < 0 || d->idx_state_feat < 0 ||
      d->idx_out_outputs < 0 || d->idx_next_desire < 0 || d->idx_next_feat < 0) {
    *rc_out = -4;
    goto fail;
  }
  if (d->in_attr[d->idx_vision_in].size != VISION_IN_BYTES ||
      d->in_attr[d->idx_vision_in].fmt != RKNN_TENSOR_NC1HWC2 ||
      d->in_attr[d->idx_desire].size != 8u * 2u ||
      d->in_attr[d->idx_traffic].size != 2u * 2u ||
      d->in_attr[d->idx_action].size != 2u * 2u ||
      d->in_attr[d->idx_state_desire].size != STATE_DESIRE_BYTES ||
      d->in_attr[d->idx_state_feat].size != STATE_FEAT_BYTES ||
      d->out_attr[d->idx_out_outputs].n_elems != OUT_OUTPUTS_ELEMS ||
      d->out_attr[d->idx_next_desire].n_elems * 2u != STATE_DESIRE_BYTES ||
      d->out_attr[d->idx_next_feat].n_elems * 2u != STATE_FEAT_BYTES) {
    *rc_out = -5;
    goto fail;
  }
  for (uint32_t i = 0; i < d->io.n_input; i++) {
    if (d->in_attr[i].type != RKNN_TENSOR_FLOAT16) { *rc_out = -6; goto fail; }
    d->in_attr[i].pass_through = 1;
    d->in_mem[i] = rknn_create_mem(d->ctx, d->in_attr[i].size);
    if (!d->in_mem[i] || !d->in_mem[i]->virt_addr) { *rc_out = -8; goto fail; }
    memset(d->in_mem[i]->virt_addr, 0, d->in_mem[i]->size);
    rc = rknn_set_io_mem(d->ctx, d->in_mem[i], &d->in_attr[i]);
    if (rc) { *rc_out = rc; goto fail; }
  }
  for (uint32_t i = 0; i < d->io.n_output; i++) {
    if (d->out_attr[i].type != RKNN_TENSOR_FLOAT16) { *rc_out = -7; goto fail; }
    d->out_size[i] = d->out_attr[i].n_elems * 2u;
    d->out_buf[i] = (uint16_t *)calloc(1, d->out_size[i]);
    if (!d->out_buf[i]) { *rc_out = -8; goto fail; }
  }
  d->state_img = (uint8_t *)calloc(1, STATE_IMG_BYTES);
  if (!d->state_img) { *rc_out = -8; goto fail; }
  return d;

fail:
  if (d->ctx) {
    for (int i = 0; i < MAX_IO; i++) if (d->in_mem[i]) rknn_destroy_mem(d->ctx, d->in_mem[i]);
    rknn_destroy(d->ctx);
  }
  for (int i = 0; i < MAX_IO; i++) free(d->out_buf[i]);
  free(d->state_img);
  free(d);
  return NULL;
}

Driving *drv_open(const char *path, int core_mask, int *rc_out) {
  long sz = 0;
  void *buf = read_file(path, &sz);
  if (!buf) { if (rc_out) *rc_out = -2; return NULL; }
  Driving *d = drv_open_buf(buf, (uint32_t)sz, core_mask, rc_out);
  free(buf);
  return d;
}

void drv_close(Driving *d) {
  if (!d) return;
  if (d->ctx) {
    for (int i = 0; i < MAX_IO; i++) if (d->in_mem[i]) rknn_destroy_mem(d->ctx, d->in_mem[i]);
    rknn_destroy(d->ctx);
  }
  for (int i = 0; i < MAX_IO; i++) free(d->out_buf[i]);
  free(d->state_img);
  free(d);
}

void drv_reset_state(Driving *d) {
  if (!d) return;
  memset(d->state_img, 0, STATE_IMG_BYTES);
  memset(d->in_mem[d->idx_state_desire]->virt_addr, 0, STATE_DESIRE_BYTES);
  memset(d->in_mem[d->idx_state_feat]->virt_addr, 0, STATE_FEAT_BYTES);
}

int drv_run(Driving *d, const uint8_t *new_img_u8, const void *desire,
            const void *traffic_convention, const void *action_t) {
  if (!d) return -1;
  // Shift the 5-frame history per view: slots 0..3 <- 1..4, slot 4 <- current frame.
  for (uint32_t v = 0; v < VIEWS; v++) {
    uint8_t *hist = d->state_img + v * HISTORY_SLOTS * FRAME_ELEMS;
    memmove(hist, hist + FRAME_ELEMS, (HISTORY_SLOTS - 1u) * FRAME_ELEMS);
    memcpy(hist + (HISTORY_SLOTS - 1u) * FRAME_ELEMS, new_img_u8 + v * FRAME_ELEMS, FRAME_ELEMS);
  }
  // Pack vision_in native NC1HWC2 [1,3,128,256,8] from history slots 0 and 4 of both views.
  const uint8_t *chunks[4] = {
    d->state_img + 0u * HISTORY_SLOTS * FRAME_ELEMS,
    d->state_img + 0u * HISTORY_SLOTS * FRAME_ELEMS + (HISTORY_SLOTS - 1u) * FRAME_ELEMS,
    d->state_img + 1u * HISTORY_SLOTS * FRAME_ELEMS,
    d->state_img + 1u * HISTORY_SLOTS * FRAME_ELEMS + (HISTORY_SLOTS - 1u) * FRAME_ELEMS,
  };
  uint16_t *vi = (uint16_t *)d->in_mem[d->idx_vision_in]->virt_addr;
  const uint16_t *lut = d->half_lut;
  for (uint32_t c1 = 0; c1 < 3u; c1++) {
    uint16_t *blk = vi + (size_t)c1 * HW * 8u;
    for (uint32_t c0 = 0; c0 < 8u; c0++) {
      uint32_t c = c1 * 8u + c0;
      const uint8_t *src = chunks[c / 6u] + (c % 6u) * HW;
      uint16_t *dstp = blk + c0;
      for (uint32_t p = 0; p < HW; p++) dstp[p * 8u] = lut[src[p]];
    }
  }
  memcpy(d->in_mem[d->idx_desire]->virt_addr, desire, 8u * 2u);
  memcpy(d->in_mem[d->idx_traffic]->virt_addr, traffic_convention, 2u * 2u);
  memcpy(d->in_mem[d->idx_action]->virt_addr, action_t, 2u * 2u);

  for (uint32_t i = 0; i < d->io.n_input; i++) {
    int rc = rknn_mem_sync(d->ctx, d->in_mem[i], RKNN_MEMORY_SYNC_TO_DEVICE);
    if (rc) return rc;
  }
  int rc = rknn_run(d->ctx, NULL);
  if (rc) return rc;

  rknn_output out[MAX_IO];
  memset(out, 0, sizeof(out));
  for (uint32_t i = 0; i < d->io.n_output; i++) {
    out[i].index = i;
    out[i].want_float = 0;
    out[i].is_prealloc = 1;
    out[i].buf = d->out_buf[i];
    out[i].size = d->out_size[i];
  }
  rc = rknn_outputs_get(d->ctx, d->io.n_output, out, NULL);
  if (rc) return rc;
  rc = rknn_outputs_release(d->ctx, d->io.n_output, out);
  if (rc) return rc;

  memcpy(d->in_mem[d->idx_state_desire]->virt_addr, d->out_buf[d->idx_next_desire], STATE_DESIRE_BYTES);
  memcpy(d->in_mem[d->idx_state_feat]->virt_addr, d->out_buf[d->idx_next_feat], STATE_FEAT_BYTES);
  return 0;
}

const void *drv_outputs(Driving *d) {
  if (!d) return NULL;
  return d->out_buf[d->idx_out_outputs];
}
