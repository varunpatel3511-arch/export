"""
Advanced Export Manager for Billing System
Supports: PDF, Excel, CSV, JSON, HTML formats
Includes: Invoice, Receipt, Quotation, Purchase Order, GST Reports
"""

import os
import json
import csv
from datetime import datetime, date
from decimal import Decimal
from typing import List, Dict, Optional
from io import BytesIO, StringIO

# PDF Export
try:
    from reportlab.lib.pagesizes import letter, A4
    from reportlab.lib.units import inch, cm
    from reportlab.lib import colors
    from reportlab.platypus import (
        SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer,
        PageBreak, Image, KeepTogether
    )
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
    HAS_REPORTLAB = True
except ImportError:
    HAS_REPORTLAB = False

# Excel Export
try:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter
    HAS_OPENPYXL = True
except ImportError:
    HAS_OPENPYXL = False

# ==================== EXPORT FORMATS ====================

class ExportFormat:
    """Base class for export formats"""
    
    def __init__(self, db_manager):
        self.db = db_manager
    
    def format_currency(self, amount: Decimal) -> str:
        """Format amount as currency"""
        return f"₹{amount:,.2f}"
    
    def format_date(self, date_obj) -> str:
        """Format date"""
        if isinstance(date_obj, str):
            return date_obj
        return date_obj.strftime("%d-%m-%Y")
    
    def get_tax_label(self, rate: Decimal) -> str:
        """Get tax rate label"""
        return f"{rate:.0f}%"

# ==================== PDF EXPORT ====================

class PDFExporter(ExportFormat):
    """Export invoices and documents to PDF"""
    
    def __init__(self, db_manager):
        super().__init__(db_manager)
        if not HAS_REPORTLAB:
            raise ImportError("reportlab is required for PDF export. Install with: pip install reportlab")
    
    def export_invoice(self, invoice_id: int, filename: str = None) -> str:
        """Export invoice to PDF"""
        from billing_system import ReportManager, InvoiceManager
        
        report_mgr = ReportManager(self.db)
        invoice_mgr = InvoiceManager(self.db)
        
        summary = report_mgr.get_invoice_summary(invoice_id)
        invoice = invoice_mgr.get_invoice(invoice_id)
        
        if filename is None:
            filename = f"Invoice_{summary['invoice_number']}.pdf"
        
        doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=15, bottomMargin=15)
        elements = []
        styles = getSampleStyleSheet()
        
        # Custom styles
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=24,
            textColor=colors.HexColor('#0d47a1'),
            spaceAfter=6,
            alignment=TA_CENTER
        )
        
        heading_style = ParagraphStyle(
            'CustomHeading',
            parent=styles['Heading2'],
            fontSize=12,
            textColor=colors.HexColor('#1565c0'),
            spaceAfter=6
        )
        
        # Header
        elements.append(Paragraph(summary['company']['name'], title_style))
        elements.append(Spacer(1, 6))
        
        # Company and Invoice Details
        header_data = [
            [f"<b>Invoice No.:</b> {summary['invoice_number']}", 
             f"<b>Invoice Date:</b> {self.format_date(summary['invoice_date'])}"],
            [f"<b>GST No.:</b> {summary['company']['gst_number']}", 
             f"<b>Status:</b> {summary['status']}"]
        ]
        
        header_table = Table(header_data, colWidths=[8*cm, 8*cm])
        header_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ]))
        elements.append(header_table)
        elements.append(Spacer(1, 12))
        
        # Bill From / Bill To
        bill_data = [
            ['FROM:', 'TO:'],
            [self._format_address(summary['company']), 
             self._format_address(summary['customer'])]
        ]
        
        bill_table = Table(bill_data, colWidths=[8*cm, 8*cm])
        bill_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#f0f0f0')),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ]))
        elements.append(bill_table)
        elements.append(Spacer(1, 12))
        
        # Items Table
        items_data = [['Item', 'Qty', 'Unit Price', 'GST %', 'GST Amount', 'Total']]
        
        for item in invoice['items']:
            items_data.append([
                item['product_name'],
                f"{item['quantity']:.2f}",
                self.format_currency(Decimal(str(item['unit_price']))),
                f"{item['gst_rate']:.0f}%",
                self.format_currency(Decimal(str(item['gst_amount']))),
                self.format_currency(Decimal(str(item['line_total'])))
            ])
        
        # Add totals row
        items_data.append(['', '', '', '', '<b>TOTAL:</b>', 
                          f"<b>{self.format_currency(Decimal(str(invoice['grand_total'])))}</b>"])
        
        items_table = Table(items_data, colWidths=[4*cm, 1.5*cm, 2*cm, 1.2*cm, 2*cm, 2*cm])
        items_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0d47a1')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 10),
            ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
            ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#f0f0f0')),
            ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
            ('ALIGN', (1, 1), (-1, -1), 'RIGHT'),
            ('FONTSIZE', (0, 1), (-1, -1), 9),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('ROWBACKGROUNDS', (0, 1), (-1, -2), [colors.white, colors.HexColor('#f9f9f9')]),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ]))
        elements.append(items_table)
        elements.append(Spacer(1, 12))
        
        # Summary Box
        summary_data = [
            ['Sub Total:', self.format_currency(Decimal(str(invoice['sub_total'])))],
            ['GST:', self.format_currency(Decimal(str(invoice['total_gst'])))],
            ['<b>GRAND TOTAL:</b>', f"<b>{self.format_currency(Decimal(str(invoice['grand_total'])))}</b>"]
        ]
        
        summary_table = Table(summary_data, colWidths=[12*cm, 4*cm])
        summary_table.setStyle(TableStyle([
            ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
            ('ALIGN', (1, 0), (1, -1), 'RIGHT'),
            ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -2), 10),
            ('FONTSIZE', (0, -1), (-1, -1), 12),
            ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#e8f5e9')),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ]))
        elements.append(summary_table)
        elements.append(Spacer(1, 12))
        
        # Payments
        if invoice['payments']:
            elements.append(Paragraph('<b>Payments Received:</b>', heading_style))
            payment_data = [['Date', 'Method', 'Reference', 'Amount']]
            
            for payment in invoice['payments']:
                payment_data.append([
                    self.format_date(payment['payment_date']),
                    payment['payment_method'],
                    payment['reference_number'] or '-',
                    self.format_currency(Decimal(str(payment['amount'])))
                ])
            
            payment_table = Table(payment_data, colWidths=[3*cm, 4*cm, 4*cm, 3*cm])
            payment_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#f0f0f0')),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, -1), 9),
                ('GRID', (0, 0), (-1, -1), 1, colors.grey),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f9f9f9')]),
            ]))
            elements.append(payment_table)
            elements.append(Spacer(1, 12))
        
        # Notes and Terms
        if invoice['notes'] or invoice['terms']:
            if invoice['notes']:
                elements.append(Paragraph(f"<b>Notes:</b> {invoice['notes']}", styles['Normal']))
            if invoice['terms']:
                elements.append(Paragraph(f"<b>Terms:</b> {invoice['terms']}", styles['Normal']))
        
        # Footer
        elements.append(Spacer(1, 20))
        elements.append(Paragraph(
            "<i>This is a computer-generated invoice. No signature is required.</i>",
            styles['Normal']
        ))
        
        # Build PDF
        doc.build(elements)
        return filename
    
    def export_receipt(self, invoice_id: int, filename: str = None) -> str:
        """Export invoice as receipt (thermal printer format 80mm)"""
        from billing_system import ReportManager, InvoiceManager
        
        report_mgr = ReportManager(self.db)
        invoice_mgr = InvoiceManager(self.db)
        
        summary = report_mgr.get_invoice_summary(invoice_id)
        invoice = invoice_mgr.get_invoice(invoice_id)
        
        if filename is None:
            filename = f"Receipt_{summary['invoice_number']}.pdf"
        
        # 80mm width for thermal printer
        doc = SimpleDocTemplate(filename, pagesize=(80*10, 11*inch), 
                               topMargin=5, bottomMargin=5, 
                               leftMargin=5, rightMargin=5)
        elements = []
        styles = getSampleStyleSheet()
        
        # Center style
        center_style = ParagraphStyle(
            'Center',
            parent=styles['Normal'],
            alignment=TA_CENTER,
            fontSize=8
        )
        
        # Header
        elements.append(Paragraph(summary['company']['name'], center_style))
        elements.append(Paragraph(summary['company']['phone'], center_style))
        elements.append(Spacer(1, 3))
        elements.append(Paragraph(f"Receipt: {summary['invoice_number']}", center_style))
        elements.append(Paragraph(f"Date: {self.format_date(summary['invoice_date'])}", center_style))
        elements.append(Spacer(1, 5))
        
        # Customer
        elements.append(Paragraph(f"Bill To: {summary['customer']['name']}", center_style))
        elements.append(Spacer(1, 5))
        
        # Items
        elements.append(Paragraph("<b>Items</b>", center_style))
        elements.append(Spacer(1, 2))
        
        for item in invoice['items']:
            item_line = f"{item['product_name']} x {item['quantity']}"
            elements.append(Paragraph(item_line, center_style))
            total_line = f"{self.format_currency(Decimal(str(item['line_total'])))}"
            elements.append(Paragraph(total_line, center_style))
        
        elements.append(Spacer(1, 5))
        
        # Totals
        elements.append(Paragraph("-" * 20, center_style))
        elements.append(Paragraph(
            f"Subtotal: {self.format_currency(Decimal(str(invoice['sub_total'])))}", 
            center_style
        ))
        elements.append(Paragraph(
            f"Tax: {self.format_currency(Decimal(str(invoice['total_gst'])))}", 
            center_style
        ))
        elements.append(Paragraph(
            f"<b>Total: {self.format_currency(Decimal(str(invoice['grand_total'])))}</b>", 
            center_style
        ))
        
        doc.build(elements)
        return filename
    
    def export_gst_report(self, start_date: date, end_date: date, 
                         gst_data: Dict, filename: str = None) -> str:
        """Export GST compliance report to PDF"""
        
        if filename is None:
            filename = f"GST_Report_{start_date}_to_{end_date}.pdf"
        
        doc = SimpleDocTemplate(filename, pagesize=A4)
        elements = []
        styles = getSampleStyleSheet()
        
        title_style = ParagraphStyle(
            'Title',
            parent=styles['Heading1'],
            fontSize=16,
            textColor=colors.HexColor('#0d47a1'),
            alignment=TA_CENTER
        )
        
        # Header
        elements.append(Paragraph(
            f"GST Report ({self.format_date(start_date)} to {self.format_date(end_date)})", 
            title_style
        ))
        elements.append(Spacer(1, 12))
        
        # Tax summary
        tax_data = [['GST Rate', 'Taxable Amount', 'Tax Amount', 'Total']]
        
        rates = ['0%', '5%', '12%', '18%', '28%']
        total_taxable = Decimal('0')
        total_tax = Decimal('0')
        total_all = Decimal('0')
        
        for rate in rates:
            if rate in gst_data:
                tax_amount = Decimal(str(gst_data[rate]))
                taxable = tax_amount / (Decimal(str(rate.rstrip('%'))) / Decimal('100')) if rate != '0%' else Decimal('0')
                total = taxable + tax_amount
                
                tax_data.append([
                    rate,
                    self.format_currency(taxable),
                    self.format_currency(tax_amount),
                    self.format_currency(total)
                ])
                
                total_taxable += taxable
                total_tax += tax_amount
                total_all += total
        
        tax_data.append([
            '<b>TOTAL</b>',
            f"<b>{self.format_currency(total_taxable)}</b>",
            f"<b>{self.format_currency(total_tax)}</b>",
            f"<b>{self.format_currency(total_all)}</b>"
        ])
        
        tax_table = Table(tax_data, colWidths=[3*cm, 4*cm, 4*cm, 4*cm])
        tax_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0d47a1')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
            ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#f0f0f0')),
            ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
            ('ALIGN', (1, 0), (-1, -1), 'RIGHT'),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ]))
        
        elements.append(tax_table)
        doc.build(elements)
        return filename
    
    def _format_address(self, address_dict: Dict) -> str:
        """Format address from dictionary"""
        parts = []
        if address_dict.get('name'):
            parts.append(address_dict['name'])
        if address_dict.get('address'):
            parts.append(address_dict['address'])
        if address_dict.get('city'):
            parts.append(address_dict['city'])
        if address_dict.get('state'):
            parts.append(address_dict['state'])
        if address_dict.get('pin_code'):
            parts.append(address_dict['pin_code'])
        if address_dict.get('gst_number'):
            parts.append(f"GST: {address_dict['gst_number']}")
        
        return '<br/>'.join(parts)

# ==================== EXCEL EXPORT ====================

class ExcelExporter(ExportFormat):
    """Export invoices and reports to Excel"""
    
    def __init__(self, db_manager):
        super().__init__(db_manager)
        if not HAS_OPENPYXL:
            raise ImportError("openpyxl is required for Excel export. Install with: pip install openpyxl")
    
    def export_invoice(self, invoice_id: int, filename: str = None) -> str:
        """Export invoice to Excel"""
        from billing_system import ReportManager, InvoiceManager
        
        report_mgr = ReportManager(self.db)
        invoice_mgr = InvoiceManager(self.db)
        
        summary = report_mgr.get_invoice_summary(invoice_id)
        invoice = invoice_mgr.get_invoice(invoice_id)
        
        if filename is None:
            filename = f"Invoice_{summary['invoice_number']}.xlsx"
        
        wb = Workbook()
        ws = wb.active
        ws.title = "Invoice"
        
        # Set column widths
        ws.column_dimensions['A'].width = 25
        ws.column_dimensions['B'].width = 15
        ws.column_dimensions['C'].width = 15
        ws.column_dimensions['D'].width = 15
        ws.column_dimensions['E'].width = 15
        ws.column_dimensions['F'].width = 15
        
        # Styles
        header_fill = PatternFill(start_color="0d47a1", end_color="0d47a1", fill_type="solid")
        header_font = Font(bold=True, color="FFFFFF", size=12)
        
        company_font = Font(bold=True, size=14, color="0d47a1")
        section_fill = PatternFill(start_color="f0f0f0", end_color="f0f0f0", fill_type="solid")
        section_font = Font(bold=True)
        
        center_align = Alignment(horizontal="center", vertical="center")
        right_align = Alignment(horizontal="right", vertical="center")
        
        border = Border(
            left=Side(style='thin'),
            right=Side(style='thin'),
            top=Side(style='thin'),
            bottom=Side(style='thin')
        )
        
        # Title
        row = 1
        ws[f'A{row}'] = summary['company']['name']
        ws[f'A{row}'].font = company_font
        
        # Header Info
        row += 2
        ws[f'A{row}'] = "Invoice Number:"
        ws[f'B{row}'] = summary['invoice_number']
        ws[f'D{row}'] = "Invoice Date:"
        ws[f'E{row}'] = self.format_date(summary['invoice_date'])
        
        row += 1
        ws[f'A{row}'] = "GST Number:"
        ws[f'B{row}'] = summary['company']['gst_number']
        ws[f'D{row}'] = "Status:"
        ws[f'E{row}'] = summary['status']
        
        # Bill From / To
        row += 2
        ws[f'A{row}'] = "BILL FROM:"
        ws[f'A{row}'].font = section_font
        ws[f'D{row}'] = "BILL TO:"
        ws[f'D{row}'].font = section_font
        
        row += 1
        ws[f'A{row}'] = summary['company']['name']
        ws[f'D{row}'] = summary['customer']['name']
        
        row += 1
        ws[f'A{row}'] = summary['company']['address']
        ws[f'D{row}'] = summary['customer']['address']
        
        row += 1
        ws[f'A{row}'] = f"{summary['company']['city']}, {summary['company']['state']}"
        ws[f'D{row}'] = f"{summary['customer']['city']}, {summary['customer']['state']}"
        
        row += 1
        ws[f'A{row}'] = summary['company']['pin_code']
        ws[f'D{row}'] = summary['customer']['pin_code']
        
        # Items Table
        row += 2
        headers = ['Item', 'Quantity', 'Unit Price', 'GST %', 'GST Amount', 'Total']
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=row, column=col)
            cell.value = header
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = center_align
            cell.border = border
        
        row += 1
        for item in invoice['items']:
            ws.cell(row=row, column=1).value = item['product_name']
            ws.cell(row=row, column=2).value = item['quantity']
            ws.cell(row=row, column=3).value = float(item['unit_price'])
            ws.cell(row=row, column=4).value = item['gst_rate']
            ws.cell(row=row, column=5).value = float(item['gst_amount'])
            ws.cell(row=row, column=6).value = float(item['line_total'])
            
            for col in range(1, 7):
                ws.cell(row=row, column=col).border = border
                if col >= 2:
                    ws.cell(row=row, column=col).alignment = right_align
            
            row += 1
        
        # Totals
        totals_row = row
        ws[f'A{row}'] = "SUBTOTAL:"
        ws[f'A{row}'].font = section_font
        ws[f'F{row}'] = float(invoice['sub_total'])
        ws[f'F{row}'].alignment = right_align
        ws[f'F{row}'].border = border
        
        row += 1
        ws[f'A{row}'] = "GST:"
        ws[f'A{row}'].font = section_font
        ws[f'F{row}'] = float(invoice['total_gst'])
        ws[f'F{row}'].alignment = right_align
        ws[f'F{row}'].border = border
        
        row += 1
        ws[f'A{row}'] = "GRAND TOTAL:"
        ws[f'A{row}'].font = Font(bold=True, size=12)
        ws[f'F{row}'] = float(invoice['grand_total'])
        ws[f'F{row}'].font = Font(bold=True, size=12)
        ws[f'F{row}'].alignment = right_align
        ws[f'F{row}'].border = border
        ws[f'F{row}'].fill = PatternFill(start_color="e8f5e9", end_color="e8f5e9", fill_type="solid")
        
        # Payments
        if invoice['payments']:
            row += 3
            ws[f'A{row}'] = "PAYMENTS RECEIVED:"
            ws[f'A{row}'].font = section_font
            
            row += 1
            payment_headers = ['Date', 'Method', 'Reference', 'Amount']
            for col, header in enumerate(payment_headers, 1):
                cell = ws.cell(row=row, column=col)
                cell.value = header
                cell.font = header_font
                cell.fill = section_fill
                cell.border = border
            
            row += 1
            for payment in invoice['payments']:
                ws.cell(row=row, column=1).value = self.format_date(payment['payment_date'])
                ws.cell(row=row, column=2).value = payment['payment_method']
                ws.cell(row=row, column=3).value = payment['reference_number'] or '-'
                ws.cell(row=row, column=4).value = float(payment['amount'])
                ws.cell(row=row, column=4).alignment = right_align
                row += 1
        
        wb.save(filename)
        return filename
    
    def export_bulk_invoices(self, invoice_ids: List[int], filename: str = None) -> str:
        """Export multiple invoices to single Excel file"""
        from billing_system import ReportManager, InvoiceManager
        
        if filename is None:
            filename = f"Invoices_Bulk_{datetime.now().strftime('%Y%m%d')}.xlsx"
        
        wb = Workbook()
        wb.remove(wb.active)
        
        for invoice_id in invoice_ids:
            report_mgr = ReportManager(self.db)
            invoice_mgr = InvoiceManager(self.db)
            
            summary = report_mgr.get_invoice_summary(invoice_id)
            invoice = invoice_mgr.get_invoice(invoice_id)
            
            ws = wb.create_sheet(summary['invoice_number'][:31])  # Sheet name limit 31 chars
            
            # Add invoice data
            ws['A1'] = summary['invoice_number']
            ws['B1'] = self.format_date(summary['invoice_date'])
            ws['C1'] = summary['customer']['name']
            ws['D1'] = float(invoice['sub_total'])
            ws['E1'] = float(invoice['total_gst'])
            ws['F1'] = float(invoice['grand_total'])
            ws['G1'] = invoice['status']
        
        # Add summary sheet
        ws = wb.create_sheet("Summary", 0)
        ws['A1'] = "Invoice No"
        ws['B1'] = "Date"
        ws['C1'] = "Customer"
        ws['D1'] = "Sub Total"
        ws['E1'] = "GST"
        ws['F1'] = "Grand Total"
        ws['G1'] = "Status"
        
        row = 2
        for invoice_id in invoice_ids:
            report_mgr = ReportManager(self.db)
            invoice_mgr = InvoiceManager(self.db)
            
            summary = report_mgr.get_invoice_summary(invoice_id)
            invoice = invoice_mgr.get_invoice(invoice_id)
            
            ws[f'A{row}'] = summary['invoice_number']
            ws[f'B{row}'] = self.format_date(summary['invoice_date'])
            ws[f'C{row}'] = summary['customer']['name']
            ws[f'D{row}'] = float(invoice['sub_total'])
            ws[f'E{row}'] = float(invoice['total_gst'])
            ws[f'F{row}'] = float(invoice['grand_total'])
            ws[f'G{row}'] = invoice['status']
            row += 1
        
        wb.save(filename)
        return filename
    
    def export_gst_report(self, start_date: date, end_date: date, 
                         gst_data: Dict, filename: str = None) -> str:
        """Export GST report to Excel"""
        
        if filename is None:
            filename = f"GST_Report_{start_date.strftime('%Y%m%d')}_to_{end_date.strftime('%Y%m%d')}.xlsx"
        
        wb = Workbook()
        ws = wb.active
        ws.title = "GST Report"
        
        # Header
        ws['A1'] = f"GST Report ({self.format_date(start_date)} to {self.format_date(end_date)})"
        ws['A1'].font = Font(bold=True, size=14, color="0d47a1")
        
        # Tax Table
        ws['A3'] = "GST Rate"
        ws['B3'] = "Tax Amount"
        
        header_fill = PatternFill(start_color="f0f0f0", end_color="f0f0f0", fill_type="solid")
        header_font = Font(bold=True)
        
        for col in ['A', 'B']:
            ws[f'{col}3'].fill = header_fill
            ws[f'{col}3'].font = header_font
        
        rates = ['0%', '5%', '12%', '18%', '28%']
        row = 4
        total_tax = Decimal('0')
        
        for rate in rates:
            ws[f'A{row}'] = rate
            tax_amount = Decimal(str(gst_data.get(rate, 0)))
            ws[f'B{row}'] = float(tax_amount)
            ws[f'B{row}'].number_format = '"₹" #,##0.00'
            total_tax += tax_amount
            row += 1
        
        # Total
        ws[f'A{row}'] = "TOTAL"
        ws[f'A{row}'].font = Font(bold=True)
        ws[f'B{row}'] = float(total_tax)
        ws[f'B{row}'].font = Font(bold=True)
        ws[f'B{row}'].number_format = '"₹" #,##0.00'
        
        ws.column_dimensions['A'].width = 15
        ws.column_dimensions['B'].width = 20
        
        wb.save(filename)
        return filename

# ==================== CSV EXPORT ====================

class CSVExporter(ExportFormat):
    """Export invoices and reports to CSV"""
    
    def export_invoice(self, invoice_id: int, filename: str = None) -> str:
        """Export invoice to CSV"""
        from billing_system import ReportManager, InvoiceManager
        
        report_mgr = ReportManager(self.db)
        invoice_mgr = InvoiceManager(self.db)
        
        summary = report_mgr.get_invoice_summary(invoice_id)
        invoice = invoice_mgr.get_invoice(invoice_id)
        
        if filename is None:
            filename = f"Invoice_{summary['invoice_number']}.csv"
        
        with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.writer(csvfile)
            
            # Header
            writer.writerow([summary['company']['name']])
            writer.writerow([''])
            
            # Invoice Details
            writer.writerow(['Invoice Number', summary['invoice_number']])
            writer.writerow(['Invoice Date', self.format_date(summary['invoice_date'])])
            writer.writerow(['Status', summary['status']])
            writer.writerow([''])
            
            # Bill From/To
            writer.writerow(['BILL FROM', 'BILL TO'])
            writer.writerow([summary['company']['name'], summary['customer']['name']])
            writer.writerow([summary['company']['address'], summary['customer']['address']])
            writer.writerow([f"{summary['company']['city']}, {summary['company']['state']}", 
                           f"{summary['customer']['city']}, {summary['customer']['state']}"])
            writer.writerow([''])
            
            # Items
            writer.writerow(['Item', 'Quantity', 'Unit Price', 'GST %', 'GST Amount', 'Total'])
            for item in invoice['items']:
                writer.writerow([
                    item['product_name'],
                    item['quantity'],
                    item['unit_price'],
                    f"{item['gst_rate']:.0f}%",
                    item['gst_amount'],
                    item['line_total']
                ])
            
            # Totals
            writer.writerow([''])
            writer.writerow(['SUBTOTAL', '', '', '', '', invoice['sub_total']])
            writer.writerow(['GST', '', '', '', '', invoice['total_gst']])
            writer.writerow(['GRAND TOTAL', '', '', '', '', invoice['grand_total']])
            
            # Payments
            if invoice['payments']:
                writer.writerow([''])
                writer.writerow(['PAYMENTS RECEIVED'])
                writer.writerow(['Date', 'Method', 'Reference', 'Amount'])
                for payment in invoice['payments']:
                    writer.writerow([
                        self.format_date(payment['payment_date']),
                        payment['payment_method'],
                        payment['reference_number'] or '',
                        payment['amount']
                    ])
        
        return filename
    
    def export_bulk_invoices(self, invoice_ids: List[int], filename: str = None) -> str:
        """Export multiple invoices summary to CSV"""
        from billing_system import ReportManager, InvoiceManager
        
        if filename is None:
            filename = f"Invoices_Summary_{datetime.now().strftime('%Y%m%d')}.csv"
        
        with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.writer(csvfile)
            
            # Headers
            writer.writerow(['Invoice No', 'Date', 'Customer', 'Sub Total', 'GST', 'Grand Total', 'Status'])
            
            # Data
            for invoice_id in invoice_ids:
                report_mgr = ReportManager(self.db)
                invoice_mgr = InvoiceManager(self.db)
                
                summary = report_mgr.get_invoice_summary(invoice_id)
                invoice = invoice_mgr.get_invoice(invoice_id)
                
                writer.writerow([
                    summary['invoice_number'],
                    self.format_date(summary['invoice_date']),
                    summary['customer']['name'],
                    invoice['sub_total'],
                    invoice['total_gst'],
                    invoice['grand_total'],
                    invoice['status']
                ])
        
        return filename
    
    def export_gst_report(self, start_date: date, end_date: date, 
                         gst_data: Dict, filename: str = None) -> str:
        """Export GST report to CSV"""
        
        if filename is None:
            filename = f"GST_Report_{start_date.strftime('%Y%m%d')}_to_{end_date.strftime('%Y%m%d')}.csv"
        
        with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.writer(csvfile)
            
            writer.writerow([f"GST Report ({self.format_date(start_date)} to {self.format_date(end_date)})"])
            writer.writerow([''])
            writer.writerow(['GST Rate', 'Tax Amount'])
            
            for rate in ['0%', '5%', '12%', '18%', '28%']:
                writer.writerow([rate, gst_data.get(rate, 0)])
            
            total_tax = sum(Decimal(str(v)) for v in gst_data.values() if isinstance(v, (int, float, Decimal)))
            writer.writerow(['TOTAL', float(total_tax)])
        
        return filename

# ==================== JSON EXPORT ====================

class JSONExporter(ExportFormat):
    """Export invoices and reports to JSON"""
    
    def export_invoice(self, invoice_id: int, filename: str = None) -> str:
        """Export invoice to JSON"""
        from billing_system import ReportManager, InvoiceManager
        
        report_mgr = ReportManager(self.db)
        invoice_mgr = InvoiceManager(self.db)
        
        summary = report_mgr.get_invoice_summary(invoice_id)
        invoice = invoice_mgr.get_invoice(invoice_id)
        
        if filename is None:
            filename = f"Invoice_{summary['invoice_number']}.json"
        
        data = {
            'invoice': summary,
            'items': invoice['items'],
            'payments': invoice['payments'],
            'export_date': datetime.now().isoformat()
        }
        
        with open(filename, 'w', encoding='utf-8') as jsonfile:
            json.dump(data, jsonfile, indent=4, default=str)
        
        return filename
    
    def export_bulk_invoices(self, invoice_ids: List[int], filename: str = None) -> str:
        """Export multiple invoices to JSON"""
        from billing_system import ReportManager, InvoiceManager
        
        if filename is None:
            filename = f"Invoices_Bulk_{datetime.now().strftime('%Y%m%d')}.json"
        
        invoices_data = []
        
        for invoice_id in invoice_ids:
            report_mgr = ReportManager(self.db)
            invoice_mgr = InvoiceManager(self.db)
            
            summary = report_mgr.get_invoice_summary(invoice_id)
            invoice = invoice_mgr.get_invoice(invoice_id)
            
            invoices_data.append({
                'invoice': summary,
                'items': invoice['items'],
                'payments': invoice['payments']
            })
        
        with open(filename, 'w', encoding='utf-8') as jsonfile:
            json.dump({
                'invoices': invoices_data,
                'export_date': datetime.now().isoformat(),
                'count': len(invoices_data)
            }, jsonfile, indent=4, default=str)
        
        return filename
    
    def export_gst_report(self, start_date: date, end_date: date, 
                         gst_data: Dict, filename: str = None) -> str:
        """Export GST report to JSON"""
        
        if filename is None:
            filename = f"GST_Report_{start_date.strftime('%Y%m%d')}_to_{end_date.strftime('%Y%m%d')}.json"
        
        data = {
            'report_type': 'GST Report',
            'start_date': start_date.isoformat(),
            'end_date': end_date.isoformat(),
            'gst_breakdown': gst_data,
            'export_date': datetime.now().isoformat()
        }
        
        with open(filename, 'w', encoding='utf-8') as jsonfile:
            json.dump(data, jsonfile, indent=4, default=str)
        
        return filename

# ==================== HTML EXPORT ====================

class HTMLExporter(ExportFormat):
    """Export invoices and reports to HTML"""
    
    def export_invoice(self, invoice_id: int, filename: str = None) -> str:
        """Export invoice to HTML"""
        from billing_system import ReportManager, InvoiceManager
        
        report_mgr = ReportManager(self.db)
        invoice_mgr = InvoiceManager(self.db)
        
        summary = report_mgr.get_invoice_summary(invoice_id)
        invoice = invoice_mgr.get_invoice(invoice_id)
        
        if filename is None:
            filename = f"Invoice_{summary['invoice_number']}.html"
        
        html = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>Invoice {summary['invoice_number']}</title>
            <style>
                * {{
                    margin: 0;
                    padding: 0;
                    box-sizing: border-box;
                }}
                body {{
                    font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
                    background-color: #f5f5f5;
                    padding: 20px;
                }}
                .container {{
                    max-width: 900px;
                    margin: 0 auto;
                    background: white;
                    padding: 30px;
                    border-radius: 8px;
                    box-shadow: 0 2px 8px rgba(0,0,0,0.1);
                }}
                .header {{
                    text-align: center;
                    border-bottom: 3px solid #0d47a1;
                    padding-bottom: 20px;
                    margin-bottom: 30px;
                }}
                .header h1 {{
                    color: #0d47a1;
                    font-size: 28px;
                    margin-bottom: 10px;
                }}
                .invoice-details {{
                    display: grid;
                    grid-template-columns: 1fr 1fr;
                    gap: 20px;
                    margin-bottom: 30px;
                }}
                .detail-box {{
                    padding: 15px;
                    background: #f9f9f9;
                    border-radius: 5px;
                }}
                .detail-box h3 {{
                    color: #0d47a1;
                    font-size: 12px;
                    margin-bottom: 8px;
                    text-transform: uppercase;
                }}
                .detail-box p {{
                    font-size: 13px;
                    line-height: 1.6;
                    color: #333;
                }}
                table {{
                    width: 100%;
                    border-collapse: collapse;
                    margin-bottom: 20px;
                }}
                thead {{
                    background: #0d47a1;
                    color: white;
                }}
                th {{
                    padding: 12px;
                    text-align: left;
                    font-weight: 600;
                    font-size: 13px;
                }}
                td {{
                    padding: 12px;
                    border-bottom: 1px solid #e0e0e0;
                    font-size: 13px;
                }}
                tbody tr:nth-child(even) {{
                    background: #f9f9f9;
                }}
                .amount {{
                    text-align: right;
                    font-family: monospace;
                }}
                .summary {{
                    display: flex;
                    justify-content: flex-end;
                    margin-bottom: 30px;
                }}
                .summary-box {{
                    width: 300px;
                }}
                .summary-row {{
                    display: flex;
                    justify-content: space-between;
                    padding: 10px 0;
                    border-bottom: 1px solid #e0e0e0;
                }}
                .summary-row.total {{
                    border-top: 2px solid #0d47a1;
                    border-bottom: 2px solid #0d47a1;
                    font-weight: bold;
                    background: #e8f5e9;
                    padding: 15px 0;
                    margin-top: 10px;
                    font-size: 16px;
                }}
                .payments {{
                    margin-top: 30px;
                    padding-top: 20px;
                    border-top: 1px solid #e0e0e0;
                }}
                .payments h3 {{
                    color: #0d47a1;
                    margin-bottom: 15px;
                    font-size: 14px;
                }}
                .footer {{
                    text-align: center;
                    margin-top: 30px;
                    padding-top: 20px;
                    border-top: 1px solid #e0e0e0;
                    color: #999;
                    font-size: 12px;
                }}
                .print-button {{
                    text-align: center;
                    margin: 20px 0;
                }}
                @media print {{
                    body {{
                        background: white;
                        padding: 0;
                    }}
                    .print-button {{
                        display: none;
                    }}
                }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="print-button">
                    <button onclick="window.print()" style="padding: 10px 20px; font-size: 14px; cursor: pointer;">
                        Print / Save as PDF
                    </button>
                </div>
                
                <div class="header">
                    <h1>{summary['company']['name']}</h1>
                    <p style="color: #666;">Invoice #{summary['invoice_number']}</p>
                </div>
                
                <div class="invoice-details">
                    <div class="detail-box">
                        <h3>From</h3>
                        <p>
                            <strong>{summary['company']['name']}</strong><br/>
                            {summary['company']['address']}<br/>
                            {summary['company']['city']}, {summary['company']['state']} {summary['company']['pin_code']}<br/>
                            <br/>
                            <strong>GST:</strong> {summary['company']['gst_number']}<br/>
                            <strong>Phone:</strong> {summary['company'].get('phone', 'N/A')}
                        </p>
                    </div>
                    
                    <div class="detail-box">
                        <h3>Bill To</h3>
                        <p>
                            <strong>{summary['customer']['name']}</strong><br/>
                            {summary['customer']['address']}<br/>
                            {summary['customer']['city']}, {summary['customer']['state']} {summary['customer']['pin_code']}<br/>
                            <br/>
                            <strong>GST:</strong> {summary['customer']['gst_number']}<br/>
                        </p>
                    </div>
                    
                    <div class="detail-box">
                        <h3>Invoice Details</h3>
                        <p>
                            <strong>Invoice Date:</strong> {self.format_date(summary['invoice_date'])}<br/>
                            <strong>Status:</strong> <span style="background: #e8f5e9; padding: 4px 8px; border-radius: 3px;">{summary['status']}</span>
                        </p>
                    </div>
                </div>
                
                <table>
                    <thead>
                        <tr>
                            <th>Item</th>
                            <th style="width: 100px;" class="amount">Qty</th>
                            <th style="width: 100px;" class="amount">Unit Price</th>
                            <th style="width: 80px;" class="amount">GST %</th>
                            <th style="width: 120px;" class="amount">GST Amount</th>
                            <th style="width: 120px;" class="amount">Total</th>
                        </tr>
                    </thead>
                    <tbody>
        """
        
        for item in invoice['items']:
            html += f"""
                        <tr>
                            <td>{item['product_name']}</td>
                            <td class="amount">{item['quantity']:.2f}</td>
                            <td class="amount">{self.format_currency(Decimal(str(item['unit_price'])))}</td>
                            <td class="amount">{item['gst_rate']:.0f}%</td>
                            <td class="amount">{self.format_currency(Decimal(str(item['gst_amount'])))}</td>
                            <td class="amount">{self.format_currency(Decimal(str(item['line_total'])))}</td>
                        </tr>
            """
        
        html += f"""
                    </tbody>
                </table>
                
                <div class="summary">
                    <div class="summary-box">
                        <div class="summary-row">
                            <span>Subtotal:</span>
                            <span>{self.format_currency(Decimal(str(invoice['sub_total'])))}</span>
                        </div>
                        <div class="summary-row">
                            <span>GST:</span>
                            <span>{self.format_currency(Decimal(str(invoice['total_gst'])))}</span>
                        </div>
                        <div class="summary-row total">
                            <span>Grand Total:</span>
                            <span>{self.format_currency(Decimal(str(invoice['grand_total'])))}</span>
                        </div>
                    </div>
                </div>
        """
        
        if invoice['payments']:
            html += """
                <div class="payments">
                    <h3>Payments Received</h3>
                    <table>
                        <thead>
                            <tr>
                                <th>Date</th>
                                <th>Method</th>
                                <th>Reference</th>
                                <th class="amount">Amount</th>
                            </tr>
                        </thead>
                        <tbody>
            """
            
            for payment in invoice['payments']:
                html += f"""
                            <tr>
                                <td>{self.format_date(payment['payment_date'])}</td>
                                <td>{payment['payment_method']}</td>
                                <td>{payment['reference_number'] or '-'}</td>
                                <td class="amount">{self.format_currency(Decimal(str(payment['amount'])))}</td>
                            </tr>
                """
            
            html += """
                        </tbody>
                    </table>
                </div>
            """
        
        html += """
                <div class="footer">
                    <p>This is a computer-generated invoice. No signature is required.</p>
                    <p>Generated on """ + datetime.now().strftime("%Y-%m-%d %H:%M:%S") + """</p>
                </div>
            </div>
        </body>
        </html>
        """
        
        with open(filename, 'w', encoding='utf-8') as htmlfile:
            htmlfile.write(html)
        
        return filename
    
    def export_gst_report(self, start_date: date, end_date: date, 
                         gst_data: Dict, filename: str = None) -> str:
        """Export GST report to HTML"""
        
        if filename is None:
            filename = f"GST_Report_{start_date.strftime('%Y%m%d')}_to_{end_date.strftime('%Y%m%d')}.html"
        
        html = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>GST Report</title>
            <style>
                body {{
                    font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
                    background-color: #f5f5f5;
                    padding: 20px;
                }}
                .container {{
                    max-width: 800px;
                    margin: 0 auto;
                    background: white;
                    padding: 30px;
                    border-radius: 8px;
                    box-shadow: 0 2px 8px rgba(0,0,0,0.1);
                }}
                h1 {{
                    color: #0d47a1;
                    text-align: center;
                    margin-bottom: 30px;
                }}
                table {{
                    width: 100%;
                    border-collapse: collapse;
                    margin-bottom: 20px;
                }}
                thead {{
                    background: #0d47a1;
                    color: white;
                }}
                th {{
                    padding: 12px;
                    text-align: left;
                    font-weight: 600;
                }}
                td {{
                    padding: 12px;
                    border-bottom: 1px solid #e0e0e0;
                }}
                tbody tr:nth-child(even) {{
                    background: #f9f9f9;
                }}
                tbody tr.total {{
                    background: #e8f5e9;
                    font-weight: bold;
                    border-top: 2px solid #0d47a1;
                }}
                .amount {{
                    text-align: right;
                    font-family: monospace;
                }}
                @media print {{
                    body {{
                        background: white;
                        padding: 0;
                    }}
                }}
            </style>
        </head>
        <body>
            <div class="container">
                <h1>GST Report</h1>
                <p style="text-align: center; color: #666;">
                    {self.format_date(start_date)} to {self.format_date(end_date)}
                </p>
                
                <table>
                    <thead>
                        <tr>
                            <th>GST Rate</th>
                            <th class="amount">Tax Amount</th>
                        </tr>
                    </thead>
                    <tbody>
        """
        
        total_tax = Decimal('0')
        for rate in ['0%', '5%', '12%', '18%', '28%']:
            tax_amount = Decimal(str(gst_data.get(rate, 0)))
            total_tax += tax_amount
            html += f"""
                        <tr>
                            <td>{rate}</td>
                            <td class="amount">{self.format_currency(tax_amount)}</td>
                        </tr>
            """
        
        html += f"""
                        <tr class="total">
                            <td>TOTAL</td>
                            <td class="amount">{self.format_currency(total_tax)}</td>
                        </tr>
                    </tbody>
                </table>
                
                <p style="text-align: center; color: #999; margin-top: 30px;">
                    Generated on {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
                </p>
            </div>
        </body>
        </html>
        """
        
        with open(filename, 'w', encoding='utf-8') as htmlfile:
            htmlfile.write(html)
        
        return filename

# ==================== UNIVERSAL EXPORT MANAGER ====================

class UniversalExportManager:
    """Main export manager supporting all formats"""
    
    def __init__(self, db_manager):
        self.db = db_manager
        self.pdf = None
        self.excel = None
        self.csv = None
        self.json = JSONExporter(db_manager)
        self.html = HTMLExporter(db_manager)
        
        if HAS_REPORTLAB:
            self.pdf = PDFExporter(db_manager)
        
        if HAS_OPENPYXL:
            self.excel = ExcelExporter(db_manager)
        
        self.csv = CSVExporter(db_manager)
    
    def get_available_formats(self) -> List[str]:
        """Get list of available export formats"""
        formats = ['CSV', 'JSON', 'HTML']
        if self.pdf:
            formats.append('PDF')
        if self.excel:
            formats.append('EXCEL')
        return formats
    
    def export_invoice(self, invoice_id: int, format: str, filename: str = None) -> str:
        """Export invoice in specified format"""
        format = format.upper()
        
        if format == 'PDF':
            if not self.pdf:
                raise ImportError("PDF export requires reportlab. Install with: pip install reportlab")
            return self.pdf.export_invoice(invoice_id, filename)
        elif format == 'EXCEL':
            if not self.excel:
                raise ImportError("Excel export requires openpyxl. Install with: pip install openpyxl")
            return self.excel.export_invoice(invoice_id, filename)
        elif format == 'CSV':
            return self.csv.export_invoice(invoice_id, filename)
        elif format == 'JSON':
            return self.json.export_invoice(invoice_id, filename)
        elif format == 'HTML':
            return self.html.export_invoice(invoice_id, filename)
        else:
            raise ValueError(f"Unsupported format: {format}")
    
    def export_receipt(self, invoice_id: int, filename: str = None) -> str:
        """Export invoice as thermal receipt"""
        if not self.pdf:
            raise ImportError("Receipt export requires reportlab. Install with: pip install reportlab")
        return self.pdf.export_receipt(invoice_id, filename)
    
    def export_bulk_invoices(self, invoice_ids: List[int], format: str, filename: str = None) -> str:
        """Export multiple invoices in specified format"""
        format = format.upper()
        
        if format == 'EXCEL':
            if not self.excel:
                raise ImportError("Excel export requires openpyxl. Install with: pip install openpyxl")
            return self.excel.export_bulk_invoices(invoice_ids, filename)
        elif format == 'CSV':
            return self.csv.export_bulk_invoices(invoice_ids, filename)
        elif format == 'JSON':
            return self.json.export_bulk_invoices(invoice_ids, filename)
        else:
            raise ValueError(f"Bulk export not supported for format: {format}")
    
    def export_gst_report(self, start_date: date, end_date: date, gst_data: Dict, 
                         format: str, filename: str = None) -> str:
        """Export GST report in specified format"""
        format = format.upper()
        
        if format == 'PDF':
            if not self.pdf:
                raise ImportError("PDF export requires reportlab. Install with: pip install reportlab")
            return self.pdf.export_gst_report(start_date, end_date, gst_data, filename)
        elif format == 'EXCEL':
            if not self.excel:
                raise ImportError("Excel export requires openpyxl. Install with: pip install openpyxl")
            return self.excel.export_gst_report(start_date, end_date, gst_data, filename)
        elif format == 'CSV':
            return self.csv.export_gst_report(start_date, end_date, gst_data, filename)
        elif format == 'JSON':
            return self.json.export_gst_report(start_date, end_date, gst_data, filename)
        elif format == 'HTML':
            return self.html.export_gst_report(start_date, end_date, gst_data, filename)
        else:
            raise ValueError(f"Unsupported format: {format}")

# ==================== USAGE EXAMPLE ====================

if __name__ == "__main__":
    from billing_system import BillingSystem
    
    # Initialize
    system = BillingSystem()
    exporter = UniversalExportManager(system.db)
    
    print("Available Export Formats:")
    print(exporter.get_available_formats())
    
    # Example: Export invoice in all formats
    invoice_id = 1  # Replace with actual invoice ID
    
    print("\nEx