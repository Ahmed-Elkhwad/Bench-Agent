"""The agent's tool contract and dispatch through the supplied bench."""

import json
import math
from dataclasses import dataclass

from benchagent.instruments.base import Bench
from benchagent.instruments.sim import UnknownElementError, UnknownNodeError
from benchagent.instruments.waveform import resample
from benchagent.llm.base import ToolCall

FAULT_TYPES = ["short", "open", "wrong_value", "swapped", "none"]


def _schema(name: str, description: str, properties: dict) -> dict:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": properties,
                "required": list(properties),
                "additionalProperties": False,
            },
        },
    }


TOOLS = [
    _schema("get_netlist", "Read the reference netlist (the intended design).", {}),
    _schema(
        "measure_voltage",
        "Measure a node's DC voltage relative to ground in volts.",
        {"node": {"type": "string"}},
    ),
    _schema(
        "submit_diagnosis",
        "Submit the final diagnosis and end the run.",
        {
            "component": {"type": "string"},
            "fault_type": {"type": "string", "enum": FAULT_TYPES},
            "explanation": {"type": "string"},
        },
    ),
]


WAVEFORM_TOOL = _schema(
    "capture_waveform",
    "Record a node's voltage after the supply switches on at t = 0 (1 µs rise). "
    "Returns 21 evenly spaced samples from 0 to t_stop. Times are in seconds.",
    {"node": {"type": "string"}, "t_stop": {"type": "number"}, "t_step": {"type": "number"}},
)
CURRENT_TOOL = _schema(
    "measure_current",
    "Measure DC current through a component in amperes. Two-terminal parts: positive "
    "flows from first-listed node to second. Transistors: collector current, positive "
    "into collector. Voltage sources: positive means delivering current.",
    {"element": {"type": "string"}},
)


def tools_for(tool_set: str) -> list[dict]:
    if tool_set not in ("dc", "scope", "full"):
        raise ValueError(f"Unknown tool set: {tool_set}")
    return (
        TOOLS
        + ([WAVEFORM_TOOL] if tool_set != "dc" else [])
        + ([CURRENT_TOOL] if tool_set == "full" else [])
    )


@dataclass
class ToolOutcome:
    result: dict | str
    diagnosis: dict | None = None
    measurements: int = 0


class AgentTools:
    def __init__(self, bench: Bench, reference_netlist: str, tool_set: str = "dc") -> None:
        self.schemas = tools_for(tool_set)
        if tool_set != "dc" and bench.scope is None:
            raise ValueError(f"Tool set {tool_set} requires bench.scope")
        self.bench = bench
        self.reference_netlist = reference_netlist

    def get_netlist(self) -> str:
        return self.reference_netlist

    def measure_voltage(self, node: str) -> dict:
        return {"node": node, "volts": self.bench.meter.measure_voltage(node)}

    def execute(self, call: ToolCall) -> ToolOutcome:
        """Validate model arguments and turn tool failures into model-visible results."""
        schemas = {tool["function"]["name"]: tool["function"] for tool in self.schemas}
        if call.name not in schemas:
            return ToolOutcome({"error": f"Unknown tool: {call.name}"})
        try:
            args = json.loads(call.arguments_json)
            properties = schemas[call.name]["parameters"]["properties"]
            if not isinstance(args, dict) or set(args) != set(properties):
                raise ValueError(
                    f"Expected exactly these arguments: {', '.join(properties) or '(none)'}"
                )
            for name, value in args.items():
                if properties[name]["type"] == "string":
                    if not isinstance(value, str):
                        raise ValueError("String arguments must be strings")
                elif type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
                    raise ValueError("Waveform times must be finite positive numbers")
            if call.name == "get_netlist":
                return ToolOutcome(self.get_netlist())
            if call.name == "measure_voltage":
                return ToolOutcome(self.measure_voltage(args["node"]), measurements=1)
            if call.name == "capture_waveform":
                samples = resample(self.bench.scope.capture_waveform(**args), args["t_stop"])
                return ToolOutcome(
                    {"node": args["node"], "samples": samples, "final_volts": samples[-1][1]},
                    measurements=1,
                )
            if call.name == "measure_current":
                return ToolOutcome(
                    {
                        "element": args["element"],
                        "amperes": self.bench.meter.measure_current(args["element"]),
                    },
                    measurements=1,
                )
            if args["fault_type"] not in FAULT_TYPES:
                raise ValueError(f"fault_type must be one of: {', '.join(FAULT_TYPES)}")
            return ToolOutcome({"accepted": True}, diagnosis=args)
        except UnknownElementError as exc:
            return ToolOutcome({"error": str(exc), "valid_elements": exc.valid_elements})
        except UnknownNodeError as exc:
            return ToolOutcome({"error": str(exc), "valid_nodes": exc.valid_nodes})
        except Exception as exc:
            # Tool errors are conversation data; the model may correct its next request.
            return ToolOutcome({"error": f"{type(exc).__name__}: {exc}"})
