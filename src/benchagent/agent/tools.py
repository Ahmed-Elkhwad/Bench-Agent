"""The agent's tool contract and dispatch through the supplied instrument."""

import json
from dataclasses import dataclass

from benchagent.instruments.base import Instrument
from benchagent.instruments.sim import UnknownNodeError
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


@dataclass
class ToolOutcome:
    result: dict | str
    diagnosis: dict | None = None
    measurements: int = 0


class AgentTools:
    def __init__(self, instrument: Instrument, reference_netlist: str) -> None:
        self.instrument = instrument
        self.reference_netlist = reference_netlist

    def get_netlist(self) -> str:
        return self.reference_netlist

    def measure_voltage(self, node: str) -> dict:
        return {"node": node, "volts": self.instrument.measure_voltage(node)}

    def execute(self, call: ToolCall) -> ToolOutcome:
        """Validate model arguments and turn tool failures into model-visible results."""
        schemas = {tool["function"]["name"]: tool["function"] for tool in TOOLS}
        if call.name not in schemas:
            return ToolOutcome({"error": f"Unknown tool: {call.name}"})
        try:
            args = json.loads(call.arguments_json)
            properties = schemas[call.name]["parameters"]["properties"]
            if not isinstance(args, dict) or set(args) != set(properties):
                raise ValueError(
                    f"Expected exactly these arguments: {', '.join(properties) or '(none)'}"
                )
            if any(not isinstance(value, str) for value in args.values()):
                raise ValueError("All arguments must be strings")
            if call.name == "get_netlist":
                return ToolOutcome(self.get_netlist())
            if call.name == "measure_voltage":
                return ToolOutcome(self.measure_voltage(args["node"]), measurements=1)
            if args["fault_type"] not in FAULT_TYPES:
                raise ValueError(f"fault_type must be one of: {', '.join(FAULT_TYPES)}")
            return ToolOutcome({"accepted": True}, diagnosis=args)
        except UnknownNodeError as exc:
            return ToolOutcome({"error": str(exc), "valid_nodes": exc.valid_nodes})
        except Exception as exc:
            # Tool errors are conversation data; the model may correct its next request.
            return ToolOutcome({"error": f"{type(exc).__name__}: {exc}"})
