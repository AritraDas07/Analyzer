import os
import pandas as pd
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment

def generate_pdf_report(df, filepath, dataset_name, stats):
    """Generates a PDF report summarizing the dataset and risk predictions."""
    doc = SimpleDocTemplate(filepath, pagesize=letter)
    styles = getSampleStyleSheet()
    
    # Custom styles
    title_style = ParagraphStyle(
        'CustomTitle', parent=styles['Heading1'], fontSize=24, spaceAfter=20, textColor=colors.HexColor('#0F172A')
    )
    heading_style = ParagraphStyle(
        'CustomHeading', parent=styles['Heading2'], fontSize=16, spaceAfter=10, spaceBefore=20, textColor=colors.HexColor('#1E293B')
    )
    body_style = styles['Normal']

    story = []

    # Title Page
    story.append(Paragraph("Student Performance Analyzer", title_style))
    story.append(Paragraph("Executive Summary Report", heading_style))
    story.append(Spacer(1, 12))
    
    story.append(Paragraph(f"Dataset: {dataset_name}", body_style))
    story.append(Paragraph(f"Total Students: {stats['total']}", body_style))
    story.append(Paragraph(f"At-Risk Students: {stats['at_risk']} ({(stats['at_risk']/stats['total'])*100:.1f}%)", body_style))
    story.append(Spacer(1, 24))

    # Top At-Risk Students
    story.append(Paragraph("Critical At-Risk Students Action List", heading_style))
    
    # Prepare Table Data
    table_data = [['ID', 'Predicted', 'Risk Score', 'Absences', 'Failures']]
    
    # Filter and sort
    risk_df = df[df['risk_badge'] == 'Critical'].sort_values('risk_score', ascending=False).head(20)
    
    for idx, row in risk_df.iterrows():
        table_data.append([
            str(row['id']),
            str(row['prediction']),
            f"{row['risk_score']:.1f}",
            str(row.get('absences', 0)),
            str(row.get('failures', 0))
        ])

    t = Table(table_data, colWidths=[50, 100, 80, 80, 80])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#6366F1')),
        ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('BOTTOMPADDING', (0,0), (-1,0), 12),
        ('BACKGROUND', (0,1), (-1,-1), colors.HexColor('#F8FAFC')),
        ('GRID', (0,0), (-1,-1), 1, colors.HexColor('#E2E8F0')),
    ]))
    
    story.append(t)
    story.append(PageBreak())

    # Recommendations Section
    story.append(Paragraph("Targeted Interventions", heading_style))
    
    for idx, row in risk_df.head(10).iterrows():
        story.append(Paragraph(f"Student ID: {row['id']} (Score: {row['risk_score']:.1f})", styles['Heading3']))
        story.append(Paragraph(f"Recommendation: {row.get('recommendation', 'N/A')}", body_style))
        story.append(Spacer(1, 10))

    doc.build(story)
    return filepath

def generate_excel_report(df, filepath):
    """Generates a multi-sheet Excel report using openpyxl."""
    wb = Workbook()
    
    # Sheet 1: Executive Summary
    ws_summary = wb.active
    ws_summary.title = "Executive Summary"
    
    ws_summary['A1'] = "Student Performance Analyzer - Export"
    ws_summary['A1'].font = Font(size=16, bold=True)
    
    ws_summary['A3'] = "Total Students"
    ws_summary['B3'] = len(df)
    
    at_risk = len(df[df['risk_badge'] == 'Critical']) if 'risk_badge' in df.columns else 0
    ws_summary['A4'] = "Critical At-Risk"
    ws_summary['B4'] = at_risk
    
    # Sheet 2: Predictions (if available)
    if 'prediction' in df.columns:
        ws_pred = wb.create_sheet("Predictions & Risk")
        
        headers = ['id', 'g1', 'g2', 'g3', 'prediction', 'risk_score', 'risk_badge', 'recommendation']
        # include only available columns
        headers = [h for h in headers if h in df.columns]
        
        for col_num, header in enumerate(headers, 1):
            cell = ws_pred.cell(row=1, column=col_num)
            cell.value = header.upper()
            cell.font = Font(bold=True, color='FFFFFF')
            cell.fill = PatternFill(start_color="6366F1", end_color="6366F1", fill_type="solid")
            
        for row_num, (_, row_data) in enumerate(df.iterrows(), 2):
            for col_num, header in enumerate(headers, 1):
                ws_pred.cell(row=row_num, column=col_num).value = row_data[header]
                
    # Sheet 3: Raw Data
    ws_raw = wb.create_sheet("Raw Data")
    for col_num, header in enumerate(df.columns, 1):
        cell = ws_raw.cell(row=1, column=col_num)
        cell.value = header
        cell.font = Font(bold=True)
        
    for row_num, (_, row_data) in enumerate(df.iterrows(), 2):
        for col_num, header in enumerate(df.columns, 1):
            ws_raw.cell(row=row_num, column=col_num).value = row_data[header]
            
    wb.save(filepath)
    return filepath
