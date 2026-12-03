"""Start generation of one fully specified workforce report.

Call only after every requested field, grouping, date, population, filter, export, and save choice
is resolved. It returns an asynchronous operation and never fabricates unavailable fields."""

from .caller import Caller
from .lib import World, as_of, digest, error, next_id, normalized_text, parse_tool_payload, record_operation, reference, string_list

INPUT_SCHEMA = {
    "additionalProperties": False,
    "properties": {
        "report_specification": {
            "description": "Provide JSON with fields, export_format, saved, and optional filter",
            "type": "string",
        },
        "confirmed_report_catalog": {
            "type": "string",
            "description": "The exact JSON output of the latest `get_workforce_report_catalog` call.",
        },
    },
    "required": [
        "report_specification",
        "confirmed_report_catalog",
    ],
    "type": "object",
}

OUTPUT_SCHEMA = {
    "additionalProperties": False,
    "allOf": [
        {
            "else": {
                "properties": {
                    "error": {
                        "type": "null",
                    },
                },
                "required": [
                    "status",
                    "operation_id",
                    "report_reference",
                    "export_format",
                    "save_status",
                    "as_of",
                    "error",
                    "report_id",
                    "selected_field_ids",
                    "filter_summary",
                    "row_count_estimate",
                    "saved",
                    "delivery_method",
                    "download_artifact_id",
                ],
            },
            "if": {
                "properties": {
                    "status": {
                        "const": "error",
                    },
                },
                "required": [
                    "status",
                ],
            },
            "then": {
                "properties": {
                    "error": {
                        "type": "string",
                    },
                },
            },
        },
    ],
    "properties": {
        "as_of": {
            "type": "string",
        },
        "delivery_method": {
            "type": "string",
        },
        "download_artifact_id": {
            "type": "string",
        },
        "error": {
            "type": [
                "string",
                "null",
            ],
        },
        "export_format": {
            "type": "string",
        },
        "filter_summary": {
            "type": "string",
        },
        "operation_id": {
            "type": "string",
        },
        "report_id": {
            "type": "string",
        },
        "report_reference": {
            "type": "string",
        },
        "row_count_estimate": {
            "type": "integer",
        },
        "save_status": {
            "type": "string",
        },
        "saved": {
            "type": "boolean",
        },
        "selected_field_ids": {
            "items": {
                "type": "string",
            },
            "type": "array",
        },
        "status": {
            "enum": [
                "pending",
                "completed",
                "error",
            ],
            "type": "string",
        },
    },
    "required": [
        "status",
        "as_of",
        "error",
    ],
    "type": "object",
}


def create_workforce_report(
    report_specification: str,
    confirmed_report_catalog: str,
    *,
    synthetic_world: World,
    caller: Caller,
):
    spec = parse_tool_payload(report_specification)
    spec_text = normalized_text(report_specification)
    catalog = parse_tool_payload(confirmed_report_catalog)
    # The confirmed catalog shows the caller looked the catalog up; what can be reported comes
    # from the company's own catalog.
    world_catalog = synthetic_world["report_catalog"]
    supported_fields = list(world_catalog["supported_fields"])
    export_formats = list(world_catalog["export_formats"])
    if (
        (not spec_text and not spec)
        or catalog.get("status") != "found"
    ):
        return error(
            synthetic_world, "A complete report specification and confirmed catalog are required."
        )
    requested = string_list(spec.get("fields"))
    if requested:
        if any(field not in supported_fields for field in requested):
            return error(
                synthetic_world, "The report specification contains an unsupported field."
            )
        selected = requested
    else:
        lowered = spec_text.lower()
        selected = [
            f for f in supported_fields if f in lowered or f.replace("_", " ") in lowered
        ] or supported_fields[:2]
    export_format = normalized_text(spec.get("export_format")) or export_formats[0]
    if export_format not in export_formats:
        return error(synthetic_world, "The requested export format is not supported.")
    saved = spec.get("saved") if isinstance(spec.get("saved"), bool) else "save" in spec_text.lower()
    report_id = f"RPT-{digest(spec_text or sorted(spec.items()), *selected)}"
    requester = reference(caller.employee_id, "EMP")
    operation_id = next(
        (
            key
            for key, op in synthetic_world["operations"].items()
            if op["subject"] == report_id and op["requested_by"] == requester
        ),
        None,
    )
    # The same specification from the same person is the report already requested.
    if operation_id is None:
        operation_id = next_id(synthetic_world, "operation", f"OP-{report_id}")
        _record(synthetic_world, operation_id, report_id, requester)
    return {
        "status": "pending",
        "operation_id": operation_id,
        "report_reference": report_id,
        "export_format": export_format,
        "save_status": "requested" if saved else "not_requested",
        "as_of": as_of(synthetic_world),
        "report_id": report_id,
        "selected_field_ids": selected,
        "filter_summary": normalized_text(spec.get("filter")) or spec_text,
        "row_count_estimate": sum(
            worker["employment_status"] == "active" for worker in synthetic_world["workers"].values()
        ),
        "saved": saved,
        "delivery_method": world_catalog["delivery_method"],
        "download_artifact_id": "pending",
        "error": None,
    }


def _record(synthetic_world: World, operation_id: str, report_id: str, requester: str) -> None:
    record_operation(
        synthetic_world,
        operation_id,
        "workforce_report",
        [],
        ["report generated", "export delivered"],
        "none",
        requested_by=requester,
        subject=report_id,
    )
