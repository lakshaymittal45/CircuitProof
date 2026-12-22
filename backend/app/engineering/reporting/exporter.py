"""Engineering Report & Verification Evidence Package Exporter (PDF, JSON, CSV)."""

from __future__ import annotations

import csv
import hashlib
import io
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from docx import Document
from openpyxl import Workbook

from app.engineering.canonical_model.model import ElectricalNetwork
from app.engineering.load_flow.solver import LoadFlowOutput
from app.engineering.requirements.spec import EngineeringSpecification
from app.engineering.short_circuit.calculator import ShortCircuitOutput
from app.engineering.verification.proofcheck import ProofCheckReport


def build_json_evidence_package(
    project_name: str,
    model_version: int,
    spec: EngineeringSpecification,
    network: ElectricalNetwork,
    load_flow: Optional[LoadFlowOutput],
    short_circuit: Optional[ShortCircuitOutput],
    proofcheck: ProofCheckReport,
    repairs: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Assemble reproducible JSON verification evidence package."""
    pkg = {
        "schema_version": "1.0.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "project_name": project_name,
        "model_version": model_version,
        "model_hash": network.compute_model_hash(),
        "disclaimer": proofcheck.certificate_disclaimer,
        "specification": spec.model_dump(mode="json"),
        "canonical_network": network.export_json(),
        "load_flow": load_flow.model_dump(mode="json") if load_flow else None,
        "short_circuit": short_circuit.model_dump(mode="json") if short_circuit else None,
        "proofcheck": proofcheck.model_dump(mode="json"),
        "repair_history": repairs or [],
    }
    pkg_hash = hashlib.sha256(
        json.dumps(pkg, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    pkg["package_hash"] = pkg_hash
    return pkg


def export_verification_csv(proofcheck: ProofCheckReport) -> str:
    """Export ProofCheck verification matrix as CSV string."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "Rule Code", "Category", "Title", "Status", "Calculated Value", "Units",
        "Acceptance Threshold", "Numerical Margin", "Engine", "Engine Version",
        "Model Hash", "Evidence Hash", "Explanation",
    ])
    for rec in proofcheck.records:
        writer.writerow([
            rec.rule_code,
            rec.category,
            rec.title,
            rec.status.value,
            rec.calculated_value or "",
            rec.units or "",
            rec.acceptance_threshold or "",
            rec.numerical_margin if rec.numerical_margin is not None else "",
            rec.calculation_engine,
            rec.engine_version,
            rec.input_model_hash,
            rec.evidence_hash,
            rec.explanation,
        ])
    return buf.getvalue()


def generate_docx_report(
    output_path: Path,
    project_name: str,
    model_version: int,
    spec: EngineeringSpecification,
    proofcheck: ProofCheckReport,
) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    document = Document()
    document.add_heading("CIRCUITPROOF — Engineering Design Report", 0)
    document.add_paragraph(
        f"Project: {project_name}\n"
        f"Model version: {model_version}\n"
        f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}"
    )
    document.add_heading("Engineering Requirements", 1)
    document.add_paragraph(f"Maximum demand: {spec.max_demand_kw:.3f} kW")
    document.add_paragraph(f"Supply/LV voltage: {spec.mv_voltage_kv or 'N/A'} kV / {spec.lv_voltage_kv * 1000:.0f} V")
    document.add_heading("ProofCheck Evidence", 1)
    table = document.add_table(rows=1, cols=5)
    for index, heading in enumerate(("Rule", "Status", "Value", "Threshold", "Explanation")):
        table.rows[0].cells[index].text = heading
    for record in proofcheck.records:
        row = table.add_row().cells
        row[0].text = record.rule_code
        row[1].text = record.status.value
        row[2].text = record.calculated_value or ""
        row[3].text = record.acceptance_threshold or ""
        row[4].text = record.explanation
    document.add_heading("Limitations", 1)
    document.add_paragraph(proofcheck.certificate_disclaimer)
    document.save(output_path)
    return output_path


def generate_xlsx_evidence(
    output_path: Path,
    network: ElectricalNetwork,
    proofcheck: ProofCheckReport,
    load_flow: Optional[LoadFlowOutput],
) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    workbook = Workbook()
    evidence = workbook.active
    evidence.title = "ProofCheck"
    evidence.append([
        "Rule Code", "Category", "Title", "Status", "Calculated Value", "Units",
        "Acceptance Threshold", "Engine", "Evidence Hash",
    ])
    for record in proofcheck.records:
        evidence.append([
            record.rule_code,
            record.category,
            record.title,
            record.status.value,
            record.calculated_value or "",
            record.units or "",
            record.acceptance_threshold or "",
            record.calculation_engine,
            record.evidence_hash,
        ])

    inventory = workbook.create_sheet("Equipment")
    inventory.append(["ID", "Type", "Name", "Voltage kV", "Parameters"])
    for component in network.all_components():
        inventory.append([
            component.id,
            component.component_type.value,
            component.name,
            component.voltage_level_kv,
            json.dumps(component.engineering_dict(), sort_keys=True),
        ])

    if load_flow:
        voltages = workbook.create_sheet("Voltages")
        voltages.append(["Bus ID", "Name", "Vn kV", "Vm pu", "Angle deg", "Within Limits"])
        for bus in load_flow.bus_voltages:
            voltages.append([
                bus.bus_id,
                bus.name,
                bus.vn_kv,
                bus.vm_pu,
                bus.va_degree,
                bus.within_limits,
            ])
    workbook.save(output_path)
    return output_path


def generate_matlab_adapter(
    output_path: Path,
    network: ElectricalNetwork,
    proofcheck: ProofCheckReport,
) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "%% CircuitProof MATLAB data adapter",
        "%% Reproduces the canonical network inventory and ProofCheck evidence.",
        "cp_project.model_hash = '" + network.compute_model_hash() + "';",
        "cp_project.schema_version = '" + network.schema_version + "';",
        "cp_project.architecture_type = '" + network.architecture_type + "';",
        "cp_evidence = struct();",
    ]
    for index, record in enumerate(proofcheck.records, start=1):
        lines.append(
            f"cp_evidence({index}).rule_code = '{record.rule_code}'; "
            f"cp_evidence({index}).status = '{record.status.value}'; "
            f"cp_evidence({index}).evidence_hash = '{record.evidence_hash}';"
        )
    lines.append(
        "cp_inventory = jsondecode('" +
        json.dumps(network.export_json(), separators=(",", ":")).replace("'", "''") +
        "');"
    )
    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return output_path


def generate_pdf_report(
    output_path: Path,
    project_name: str,
    model_version: int,
    spec: EngineeringSpecification,
    network: ElectricalNetwork,
    load_flow: Optional[LoadFlowOutput],
    short_circuit: Optional[ShortCircuitOutput],
    proofcheck: ProofCheckReport,
    repairs: Optional[List[Dict[str, Any]]] = None,
) -> Path:
    """Generate a professionally formatted PDF Engineering & Verification Report."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("CPTitle", parent=styles["Heading1"], fontSize=17, textColor=colors.HexColor("#0f172a"), spaceAfter=6)
    h2_style = ParagraphStyle("CPH2", parent=styles["Heading2"], fontSize=12, textColor=colors.HexColor("#1e293b"), spaceBefore=10, spaceAfter=4)
    body_style = ParagraphStyle("CPBody", parent=styles["Normal"], fontSize=9, leading=12)
    small_style = ParagraphStyle("CPSmall", parent=styles["Normal"], fontSize=8, leading=10, textColor=colors.HexColor("#475569"))

    story = []
    story.append(Paragraph(f"CIRCUITPROOF — ENGINEERING DESIGN & VERIFICATION REPORT", title_style))
    story.append(Paragraph(
        f"<b>Project:</b> {project_name} &nbsp;|&nbsp; <b>Model Version:</b> v{model_version} &nbsp;|&nbsp; "
        f"<b>Architecture:</b> {network.architecture_type} &nbsp;|&nbsp; "
        f"<b>Generated:</b> {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        body_style,
    ))
    story.append(Paragraph(f"<b>Canonical Model SHA-256:</b> {network.compute_model_hash()}", small_style))
    story.append(Spacer(1, 6))
    story.append(Paragraph(f"<i>{proofcheck.certificate_disclaimer}</i>", small_style))
    story.append(Spacer(1, 8))

    # 1. Requirements & Assumptions
    story.append(Paragraph("1. Engineering Requirements & Explicit Assumptions", h2_style))
    req_data = [
        ["Parameter", "Value", "Parameter", "Value"],
        ["Max Demand", f"{spec.max_demand_kw} kW", "Frequency", f"{spec.frequency_hz} Hz"],
        ["MV / LV Voltage", f"{spec.mv_voltage_kv or 'N/A'} kV / {spec.lv_voltage_kv*1000:.0f} V", "Load PF", f"{spec.load_power_factor}"],
        ["Critical Load %", f"{spec.critical_load_percent}%", "N-1 Required", str(spec.reliability.n_minus_1_required)],
        ["Voltage Limits", f"[{spec.constraints.v_min_pu}, {spec.constraints.v_max_pu}] pu", "Max TX Loading", f"{spec.constraints.max_transformer_loading_percent}%"],
    ]
    t = Table(req_data, colWidths=[38 * mm, 48 * mm, 38 * mm, 48 * mm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
        ("PADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(t)

    if spec.explicit_assumptions:
        story.append(Spacer(1, 4))
        for a in spec.explicit_assumptions[:8]:
            story.append(Paragraph(f"• {a}", small_style))

    # 2. Equipment Inventory
    story.append(Paragraph("2. Equipment Inventory & Network Summary", h2_style))
    inv_rows = [["ID", "Type", "Name", "Voltage (kV)", "Cost (USD)"]]
    for comp in network.all_components():
        if comp.component_type.value in ("transformer", "cable", "generator", "circuit_breaker", "shunt_capacitor", "static_generator", "battery_storage"):
            inv_rows.append([
                comp.id,
                comp.component_type.value,
                comp.name[:36],
                f"{comp.voltage_level_kv}",
                f"${comp.unit_cost_usd:,.0f}" if comp.unit_cost_usd is not None else "—",
            ])
    inv_t = Table(inv_rows, colWidths=[28 * mm, 30 * mm, 64 * mm, 24 * mm, 26 * mm])
    inv_t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTSIZE", (0, 0), (-1, -1), 7.5),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
        ("PADDING", (0, 0), (-1, -1), 3),
    ]))
    story.append(inv_t)

    # 3. Load Flow Summary
    if load_flow:
        story.append(Paragraph(f"3. AC Load Flow Results ({load_flow.engine_name} v{load_flow.engine_version})", h2_style))
        pb = load_flow.power_balance
        if load_flow.converged and pb:
            story.append(Paragraph(
                f"<b>Status:</b> CONVERGED ({load_flow.execution_time_ms:.1f} ms) &nbsp;|&nbsp; "
                f"<b>Grid Import:</b> {pb.total_grid_import_mw:.4f} MW, {pb.total_grid_import_mvar:.4f} MVAr &nbsp;|&nbsp; "
                f"<b>Losses:</b> {pb.total_losses_mw*1000:.2f} kW &nbsp;|&nbsp; "
                f"<b>PCC PF:</b> {pb.facility_power_factor}",
                body_style,
            ))
            bus_rows = [["Bus ID", "Vn (kV)", "Vm (pu)", "Angle (deg)", "Limits", "Status"]]
            for bv in load_flow.bus_voltages:
                bus_rows.append([
                    bv.bus_id, f"{bv.vn_kv}", f"{bv.vm_pu:.4f}", f"{bv.va_degree:.2f}",
                    f"[{bv.v_min_pu}, {bv.v_max_pu}]", "OK" if bv.within_limits else (bv.violation_type or "VIOLATION"),
                ])
            bt = Table(bus_rows, colWidths=[36 * mm, 22 * mm, 24 * mm, 24 * mm, 34 * mm, 32 * mm])
            bt.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
                ("PADDING", (0, 0), (-1, -1), 3),
            ]))
            story.append(Spacer(1, 4))
            story.append(bt)
        else:
            story.append(Paragraph(f"<b>Load Flow Failed:</b> {load_flow.error_message}", body_style))

    # 4. Short-Circuit Summary
    if short_circuit and short_circuit.status == "completed":
        story.append(Paragraph("4. Short-Circuit Analysis (IEC 60909 3-Phase)", h2_style))
        sc_rows = [["Bus ID", "Vn (kV)", "Ik'' max (kA)", "Ip max (kA)", "Sk'' (MVA)"]]
        for bf in short_circuit.bus_faults:
            sc_rows.append([
                bf.bus_id, f"{bf.vn_kv}", f"{bf.ikss_max_ka or 0:.3f}",
                f"{bf.ip_max_ka or 0:.3f}", f"{bf.skss_max_mva or 0:.2f}",
            ])
        st = Table(sc_rows, colWidths=[44 * mm, 28 * mm, 34 * mm, 34 * mm, 32 * mm])
        st.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTSIZE", (0, 0), (-1, -1), 7.5),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
            ("PADDING", (0, 0), (-1, -1), 3),
        ]))
        story.append(st)

    # 5. ProofCheck Verification Matrix
    story.append(Paragraph("5. ProofCheck Verification Matrix", h2_style))
    story.append(Paragraph(
        f"<b>Summary Counts:</b> PASS={proofcheck.counts.get('PASS', 0)}, "
        f"FAIL={proofcheck.counts.get('FAIL', 0)}, UNKNOWN={proofcheck.counts.get('UNKNOWN', 0)}, "
        f"NOT_APPLICABLE={proofcheck.counts.get('NOT_APPLICABLE', 0)}",
        body_style,
    ))
    pc_rows = [["Rule", "Title", "Status", "Value", "Threshold", "Engine"]]
    for r in proofcheck.records:
        pc_rows.append([
            r.rule_code, r.title[:32], r.status.value,
            f"{r.calculated_value or '—'} {r.units or ''}".strip(),
            r.acceptance_threshold or "—", r.calculation_engine[:20],
        ])
    pt = Table(pc_rows, colWidths=[18 * mm, 48 * mm, 22 * mm, 28 * mm, 30 * mm, 26 * mm])
    pt.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTSIZE", (0, 0), (-1, -1), 7),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
        ("PADDING", (0, 0), (-1, -1), 3),
    ]))
    story.append(Spacer(1, 4))
    story.append(pt)

    if repairs:
        story.append(Paragraph("6. Design Repair History", h2_style))
        for rep in repairs[:10]:
            story.append(Paragraph(f"• [{rep.get('status', '')}] {rep.get('description', '')}", small_style))

    story.append(Paragraph("Engineering Limitations", h2_style))
    story.append(Paragraph(
        "• Balanced positive-sequence AC load flow and 3-phase symmetrical fault assumptions apply. "
        "• Catalog equipment prices and ratings are illustrative unless replaced by project-specific vendor datasheets.",
        small_style,
    ))

    doc.build(story)
    return output_path
