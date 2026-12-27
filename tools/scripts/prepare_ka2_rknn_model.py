"""Prepare the openpilot 1.0 KA2 driving model (driving_supercombo.onnx) for RKNN.
Writes an opset-19, NPU-friendly graph:
  - all Gelu -> x * sigmoid(x * (k + k*c2*x^2))  (tanh approximation, NPU Sigmoid)
  - uint8 image tensors -> float16 (same numeric values)
  - GatherND -> Gather, constant Slice -> Gather
  - 5-frame image history shift + vision input assembly moved out to the C wrapper:
      inputs : vision_in[1,24,128,256], desire, traffic_convention, action_t, state_desire_q, state_feat_q
      outputs: outputs, next_state_desire_q, next_state_feat_q
"""
import math
import sys

import numpy as np
import onnx
from onnx import TensorProto, helper, numpy_helper

src, dst = sys.argv[1], sys.argv[2]
m = onnx.load(src)

mi = onnx.shape_inference.infer_shapes(m)
types = {}
for vi in list(mi.graph.value_info) + list(mi.graph.input) + list(mi.graph.output):
  tt = vi.type.tensor_type
  if tt.elem_type:
    types[vi.name] = tt.elem_type


def make_const(name, val, elem_type):
  dt = np.float16 if elem_type == 10 else np.float32
  return helper.make_node("Constant", [], [name], value=numpy_helper.from_array(np.array(val, dtype=dt), name=name))


def rewrite_gelu(nodes):
  out = []
  cnt = 0
  k = 2.0 * math.sqrt(2.0 / math.pi)
  kc2 = k * 0.044715
  for n in nodes:
    if n.op_type != "Gelu":
      out.append(n)
      continue
    x, y = n.input[0], n.output[0]
    et = types.get(x, 10)
    if et not in (1, 10):
      et = 10
    p = f"gelu{cnt}_"
    cnt += 1
    out += [
      make_const(p + "kc2", kc2, et),
      make_const(p + "k", k, et),
      helper.make_node("Mul", [x, x], [p + "x2"]),
      helper.make_node("Mul", [p + "kc2", p + "x2"], [p + "m"]),
      helper.make_node("Add", [p + "k", p + "m"], [p + "a"]),
      helper.make_node("Mul", [x, p + "a"], [p + "b"]),
      helper.make_node("Sigmoid", [p + "b"], [p + "s"]),
      helper.make_node("Mul", [x, p + "s"], [y]),
    ]
  return out, cnt


nodes, gelu_count = rewrite_gelu(list(m.graph.node))
print("gelu rewritten", gelu_count)
del m.graph.node[:]
m.graph.node.extend(nodes)

# uint8 image tensors -> float16
for i in m.graph.input:
  if i.name in ("new_img", "state_img_q"):
    i.type.tensor_type.elem_type = TensorProto.FLOAT16
for o in m.graph.output:
  if o.name == "next_state_img_q":
    o.type.tensor_type.elem_type = TensorProto.FLOAT16
rewire = {"_to_copy_4": "cat_2"}
nodes = []
for n in m.graph.node:
  if n.op_type == "Cast" and n.input[0] == "cat_2" and n.output[0] == "_to_copy_4":
    continue
  for idx, x in enumerate(n.input):
    if x in rewire:
      n.input[idx] = rewire[x]
  nodes.append(n)
del m.graph.node[:]
m.graph.node.extend(nodes)


def infer_shapes(model):
  mi = onnx.shape_inference.infer_shapes(model)
  sh = {}
  for vi in list(mi.graph.value_info) + list(mi.graph.input) + list(mi.graph.output):
    tt = vi.type.tensor_type
    if tt.elem_type:
      sh[vi.name] = [d.dim_value for d in tt.shape.dim]
  return sh


# GatherND -> Gather
inits = {i.name: numpy_helper.to_array(i) for i in m.graph.initializer}
sh = infer_shapes(m)
nodes = []
for n in m.graph.node:
  if n.op_type == "GatherND":
    data, idx_name = n.input[0], n.input[1]
    idx = np.asarray(inits[idx_name]).squeeze(-1).astype(np.int64)
    idx = np.where(idx < 0, idx + sh[data][0], idx).astype(np.int64)
    cname = "gathernd_const_" + n.name
    m.graph.initializer.append(numpy_helper.from_array(idx, cname))
    nodes.append(helper.make_node("Gather", [data, cname], list(n.output), axis=0, name=n.name))
  else:
    nodes.append(n)
del m.graph.node[:]
m.graph.node.extend(nodes)

# constant Slice -> Gather
inits = {i.name: numpy_helper.to_array(i) for i in m.graph.initializer}
sh = infer_shapes(m)
nodes = []
scnt = 0
for n in m.graph.node:
  if n.op_type != "Slice":
    nodes.append(n)
    continue
  data = n.input[0]
  shape = sh[data]

  def getc(i, default):
    if len(n.input) <= i:
      return default
    v = inits.get(n.input[i])
    return default if v is None else v

  starts = np.asarray(getc(1, None)).astype(np.int64)
  ends = np.asarray(getc(2, None)).astype(np.int64)
  axes = np.asarray(getc(3, np.arange(len(starts)))).astype(np.int64)
  steps = np.asarray(getc(4, np.ones(len(starts)))).astype(np.int64)
  if len(starts) != 1 or len(axes) != 1:
    nodes.append(n)
    continue
  ax = int(axes[0])
  ax = ax + len(shape) if ax < 0 else ax
  dim = shape[ax]
  sd, ed, st = int(starts[0]), int(ends[0]), int(steps[0])
  if ed >= 2**63 - 1 or ed > dim:
    ed = dim
  if sd < 0:
    sd += dim
  if ed < 0:
    ed += dim
  if st <= 0:
    nodes.append(n)
    continue
  idx = np.arange(sd, ed, st, dtype=np.int64)
  cname = f"slice_idx_{n.name or scnt}"
  m.graph.initializer.append(numpy_helper.from_array(idx, cname))
  nodes.append(helper.make_node("Gather", [data, cname], list(n.output), axis=ax, name=n.name or f"slice_gather_{scnt}"))
  scnt += 1
print("slices rewritten", scnt)
del m.graph.node[:]
m.graph.node.extend(nodes)

# Image-history surgery: the C wrapper keeps the 5-frame history and feeds vision_in[1,24,128,256]
# (view0 frames 0,4 then view1 frames 0,4), so the graph no longer carries state_img_q / next_state_img_q.
vision_path_outputs = {"select", "slice_3", "_unsafe_view", "select_1", "slice_4", "_unsafe_view_1", "cat_2",
                       "slice_1", "unsqueeze", "next_state_img_q"}
removed = []
kept = []
for n in m.graph.node:
  if any(o in vision_path_outputs for o in n.output):
    removed.append((n.op_type, n.name, list(n.output)))
    continue
  for idx, x in enumerate(n.input):
    if x == "cat_2":
      n.input[idx] = "vision_in"
  kept.append(n)
print("removed vision/state nodes:", len(removed))
del m.graph.node[:]
m.graph.node.extend(kept)
# add vision input
vision_in = helper.make_tensor_value_info("vision_in", TensorProto.FLOAT16, [1, 24, 128, 256])
ins = [i for i in m.graph.input if i.name not in ("new_img", "state_img_q")]
del m.graph.input[:]
m.graph.input.extend(ins + [vision_in])
outs = [o for o in m.graph.output if o.name != "next_state_img_q"]
del m.graph.output[:]
m.graph.output.extend(outs)

for o in m.opset_import:
  if o.domain in ("", "ai.onnx"):
    o.version = 19
m.ir_version = 8
del m.graph.value_info[:]
onnx.checker.check_model(m, full_check=True)
onnx.save(m, dst)
print("saved", dst)
print("inputs:", [i.name for i in m.graph.input])
print("outputs:", [o.name for o in m.graph.output])
