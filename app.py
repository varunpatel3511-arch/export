"""
Flask Web Application for GST Billing System
Complete with all export functionality
"""

from flask import Flask, render_template, request, jsonify, session, redirect, url_for, send_file
from flask_session import Session
from functools import wraps
from datetime import date, datetime, timedelta
from decimal import Decimal
import json
import os

from billing_system import (
    BillingSystem, PaymentMethod, InvoiceStatus
)
from export_manager_advanced import UniversalExportManager

# ==================== FLASK SETUP ====================

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-2024-anvith-billing'
app.config['SESSION_TYPE'] = 'filesystem'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file upload

Session(app)

# Initialize Billing System
billing_system = BillingSystem()
export_manager = UniversalExportManager(billing_system.db)

# ==================== DECORATORS ====================

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'company_id' not in session:
            return redirect(url_for('setup'))
        return f(*args, **kwargs)
    return decorated_function

# ==================== SETUP ROUTES ====================

@app.route('/')
def index():
    if 'company_id' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('setup'))

@app.route('/setup', methods=['GET', 'POST'])
def setup():
    if request.method == 'POST':
        try:
            company_id = billing_system.company.add_company(
                name=request.form.get('company_name'),
                gst_number=request.form.get('gst_number'),
                address=request.form.get('address'),
                city=request.form.get('city'),
                state=request.form.get('state'),
                pin_code=request.form.get('pin_code'),
                phone=request.form.get('phone'),
                email=request.form.get('email'),
                bank_name=request.form.get('bank_name'),
                account_number=request.form.get('account_number'),
                ifsc_code=request.form.get('ifsc_code')
            )
            
            session['company_id'] = company_id
            return redirect(url_for('dashboard'))
        except Exception as e:
            return render_template('setup.html', error=str(e))
    
    return render_template('setup.html')

# ==================== DASHBOARD ====================

@app.route('/dashboard')
@login_required
def dashboard():
    company = billing_system.company.get_company(session['company_id'])
    
    # Get statistics
    query = "SELECT COUNT(*) FROM invoices WHERE company_id = ?"
    total_invoices = billing_system.db.fetch_one(query, (session['company_id'],))[0]
    
    query = "SELECT SUM(grand_total) FROM invoices WHERE company_id = ?"
    total_sales = billing_system.db.fetch_one(query, (session['company_id'],))
    total_sales = float(total_sales[0]) if total_sales[0] else 0
    
    query = "SELECT COUNT(*) FROM invoices WHERE company_id = ? AND status IN ('Issued', 'Partial')"
    pending_invoices = billing_system.db.fetch_one(query, (session['company_id'],))[0]
    
    # Get pending payments
    pending = billing_system.report.get_pending_invoices()
    pending_amount = sum(p['outstanding'] for p in pending)
    
    # Get recent invoices
    query = """
        SELECT i.id, i.invoice_number, i.invoice_date, c.name, i.grand_total, i.status
        FROM invoices i
        JOIN customers c ON i.customer_id = c.id
        WHERE i.company_id = ?
        ORDER BY i.invoice_date DESC
        LIMIT 5
    """
    recent = billing_system.db.fetch_all(query, (session['company_id'],))
    
    return render_template('dashboard.html',
                         company=company,
                         total_invoices=total_invoices,
                         total_sales=f"{total_sales:,.2f}",
                         pending_invoices=pending_invoices,
                         pending_amount=f"{pending_amount:,.2f}",
                         recent_invoices=recent)

# ==================== CUSTOMER ROUTES ====================

@app.route('/customers')
@login_required
def customers():
    customers_list = billing_system.customer.list_customers()
    return render_template('customers.html', customers=customers_list)

@app.route('/api/customers', methods=['POST'])
@login_required
def add_customer():
    try:
        customer_id = billing_system.customer.add_customer(
            name=request.json.get('name'),
            phone=request.json.get('phone'),
            email=request.json.get('email'),
            gst_number=request.json.get('gst_number'),
            address=request.json.get('address'),
            city=request.json.get('city'),
            state=request.json.get('state'),
            pin_code=request.json.get('pin_code')
        )
        
        return jsonify({
            'success': True,
            'customer_id': customer_id,
            'message': 'Customer added successfully'
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 400

@app.route('/api/customers', methods=['GET'])
@login_required
def list_customers():
    customers_list = billing_system.customer.list_customers()
    return jsonify([{
        'id': c['id'],
        'name': c['name'],
        'phone': c['phone'],
        'email': c['email']
    } for c in customers_list])

# ==================== PRODUCT ROUTES ====================

@app.route('/products')
@login_required
def products():
    products_list = billing_system.product.list_products()
    return render_template('products.html', products=products_list)

@app.route('/api/products', methods=['POST'])
@login_required
def add_product():
    try:
        product_id = billing_system.product.add_product(
            name=request.json.get('name'),
            description=request.json.get('description'),
            gst_rate=request.json.get('gst_rate', '0%')
        )
        
        return jsonify({
            'success': True,
            'product_id': product_id,
            'message': 'Product added successfully'
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 400

@app.route('/api/products', methods=['GET'])
@login_required
def list_products():
    products_list = billing_system.product.list_products()
    return jsonify([{
        'id': p['id'],
        'name': p['name'],
        'description': p['description'],
        'gst_rate': float(p['gst_rate'])
    } for p in products_list])

# ==================== INVOICE ROUTES ====================

@app.route('/invoices')
@login_required
def invoices():
    # Get all invoices
    query = """
        SELECT i.id, i.invoice_number, i.invoice_date, c.name, i.grand_total, i.status
        FROM invoices i
        JOIN customers c ON i.customer_id = c.id
        WHERE i.company_id = ?
        ORDER BY i.invoice_date DESC
    """
    invoices_data = billing_system.db.fetch_all(query, (session['company_id'],))
    
    return render_template('invoices.html', invoices=invoices_data)

@app.route('/invoice/new', methods=['GET', 'POST'])
@login_required
def new_invoice():
    if request.method == 'POST':
        try:
            invoice_id = billing_system.invoice.create_invoice(
                customer_id=int(request.form.get('customer_id')),
                company_id=session['company_id'],
                invoice_date=datetime.strptime(
                    request.form.get('invoice_date'), '%Y-%m-%d').date(),
                due_date=datetime.strptime(
                    request.form.get('due_date'), '%Y-%m-%d').date()
                    if request.form.get('due_date') else None,
                notes=request.form.get('notes'),
                terms=request.form.get('terms')
            )
            
            return redirect(url_for('edit_invoice', invoice_id=invoice_id))
        except Exception as e:
            customers_list = billing_system.customer.list_customers()
            return render_template('new_invoice.html',
                                 customers=customers_list,
                                 error=str(e))
    
    customers_list = billing_system.customer.list_customers()
    return render_template('new_invoice.html', customers=customers_list)

@app.route('/invoice/<int:invoice_id>')
@login_required
def view_invoice(invoice_id):
    invoice = billing_system.invoice.get_invoice(invoice_id)
    summary = billing_system.report.get_invoice_summary(invoice_id)
    
    # Calculate outstanding amount
    paid_amount = sum(p['amount'] for p in invoice['payments'])
    outstanding = invoice['grand_total'] - paid_amount
    
    # Get available export formats
    export_formats = export_manager.get_available_formats()
    
    return render_template('view_invoice.html',
                         invoice=invoice,
                         summary=summary,
                         outstanding=outstanding,
                         export_formats=export_formats)

@app.route('/invoice/<int:invoice_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_invoice(invoice_id):
    if request.method == 'POST':
        try:
            billing_system.invoice.add_invoice_item(
                invoice_id=invoice_id,
                product_id=int(request.form.get('product_id')),
                quantity=Decimal(request.form.get('quantity')),
                unit_price=Decimal(request.form.get('unit_price'))
            )
            
            return redirect(url_for('edit_invoice', invoice_id=invoice_id))
        except Exception as e:
            pass
    
    invoice = billing_system.invoice.get_invoice(invoice_id)
    products_list = billing_system.product.list_products()
    
    return render_template('edit_invoice.html',
                         invoice=invoice,
                         products=products_list)

@app.route('/api/invoice/<int:invoice_id>/item/<int:item_id>', methods=['DELETE'])
@login_required
def delete_invoice_item(invoice_id, item_id):
    try:
        query = 'DELETE FROM invoice_items WHERE id = ? AND invoice_id = ?'
        billing_system.db.execute_query(query, (item_id, invoice_id))
        billing_system.invoice.update_invoice_totals(invoice_id)
        
        return jsonify({'success': True, 'message': 'Item removed'})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 400

# ==================== PAYMENT ROUTES ====================

@app.route('/api/invoice/<int:invoice_id>/payment', methods=['POST'])
@login_required
def record_payment(invoice_id):
    try:
        payment_id = billing_system.payment.add_payment(
            invoice_id=invoice_id,
            amount=Decimal(request.json.get('amount')),
            payment_method=PaymentMethod[request.json.get('method').upper()],
            payment_date=datetime.strptime(
                request.json.get('date'), '%Y-%m-%d').date(),
            reference_number=request.json.get('reference'),
            notes=request.json.get('notes')
        )
        
        invoice = billing_system.invoice.get_invoice(invoice_id)
        
        return jsonify({
            'success': True,
            'payment_id': payment_id,
            'invoice_status': invoice['status'],
            'message': 'Payment recorded successfully'
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 400

# ==================== EXPORT ROUTES ====================

@app.route('/invoice/<int:invoice_id>/export/<format>')
@login_required
def export_invoice(invoice_id, format):
    try:
        filename = export_manager.export_invoice(invoice_id, format.upper())
        return send_file(filename, as_attachment=True)
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/invoice/<int:invoice_id>/export/receipt')
@login_required
def export_receipt(invoice_id):
    try:
        filename = export_manager.export_receipt(invoice_id)
        return send_file(filename, as_attachment=True)
    except Exception as e:
        return jsonify({'error': str(e)}), 400

# ==================== REPORT ROUTES ====================

@app.route('/reports')
@login_required
def reports():
    today = date.today()
    start_date = today - timedelta(days=30)
    
    # Get daily sales
    daily_sales = billing_system.report.get_daily_sales(start_date, today)
    
    # Get GST report
    gst_report = billing_system.report.get_gst_report(start_date, today)
    
    # Get pending invoices
    pending = billing_system.report.get_pending_invoices()
    
    # Get export formats
    export_formats = export_manager.get_available_formats()
    
    return render_template('reports.html',
                         daily_sales=json.dumps(daily_sales, default=str),
                         gst_report=gst_report,
                         pending=pending,
                         export_formats=export_formats)

@app.route('/api/reports/gst-export/<format>')
@login_required
def export_gst_report(format):
    try:
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        
        if start_date:
            start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
        else:
            start_date = date.today() - timedelta(days=30)
        
        if end_date:
            end_date = datetime.strptime(end_date, '%Y-%m-%d').date()
        else:
            end_date = date.today()
        
        gst_data = billing_system.report.get_gst_report(start_date, end_date)
        
        filename = export_manager.export_gst_report(
            start_date, end_date, gst_data, format.upper()
        )
        
        return send_file(filename, as_attachment=True)
    except Exception as e:
        return jsonify({'error': str(e)}), 400

# ==================== ERROR HANDLERS ====================

@app.errorhandler(404)
def not_found(e):
    return render_template('404.html'), 404

@app.errorhandler(500)
def server_error(e):
    return render_template('500.html'), 500

# ==================== RUN APP ====================

if __name__ == '__main__':
    print("=" * 60)
    print("BILLING SYSTEM - Starting Server")
    print("=" * 60)
    print("\nOpen your browser and go to: http://localhost:5000")
    print("\nAvailable Formats for Export:")
    print(f"  {', '.join(export_manager.get_available_formats())}")
    print("\n" + "=" * 60)
    
    app.run(debug=True, port=5000, host='0.0.0.0')