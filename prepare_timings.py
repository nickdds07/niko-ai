"""Expose the existing Kokoro duration output in a separate local model."""
import sys
from pathlib import Path
tools = Path('.voice-tools')
sys.path[:0] = [str(tools/'graph-tools'), str(tools)]
import onnx
model = onnx.load(tools/'model.onnx')
timing = next(v for v in model.graph.value_info if v.name=='/encoder/CumSum_output_0')
model.graph.output.append(timing)
onnx.save(model,tools/'timed.onnx')
